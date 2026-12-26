"""Pilot rings the user's own phone and talks there, through the user's own Twilio account.

Twilio turns speech into text and back. Its connection comes in through a Cloudflare tunnel that exists only during a call.
Three things keep strangers out: an address nobody can guess, the number of the one call that Pilot just placed,
and a code that has to be typed on the phone before Pilot listens to anything.
"""
import atexit
import base64
from collections import deque
import http.client
import json
import logging
import os
from pathlib import Path
import queue
import re
import secrets
import socket
import ssl
import subprocess
import threading
import time
from urllib.parse import urlencode
from xml.sax.saxutils import quoteattr

import accounts
import addons
import handy

SETUP = "I can call your phone through Twilio, but that isn't set up yet. Open my settings, then Phone."
LONGEST = 900  # Seconds a call can last. Twilio charges for every minute.
A_DAY = 20  # Calls, so that a forgotten repeating plan can't get expensive.
QUIET = 90  # Seconds without a word before Pilot hangs up.
NUMBER = re.compile(r"\+[1-9]\d{7,14}")
_BYE = re.compile(r"(?:(?:okay|ok|alright|all right|great|thanks|thank you|no)[,. !]+)*(?:(?:good ?)?bye(?:[- ]?bye)?|hang up|end (?:the |this )?call|that's all|that is all|that's it)(?:[,. !]+(?:pilot|for now|thanks|thank you|now|please))*")
_ENDED = {"busy":"Your phone was busy.","no-answer":"You didn't pick up.","failed":"Twilio couldn't reach your phone. Check the number in my settings, under Phone.","canceled":"The call was canceled."}
_cache = {}
_calls = deque()
_line = None
LOCK = threading.Lock()
heard = lambda text: None  # noqa: E731  Replaced by the running assistant: does what was said.


class Trouble(Exception):
    """Something to tell the user as it is."""


# The account ------------------------------------------------------------------------------

def _saved():
    try:
        return json.loads(accounts.store("phone") or "null")
    except Exception as error:
        logging.warning("Phone sign-in unreadable (%s)",type(error).__name__)
        return None


def connected():
    if "connected" not in _cache:
        _cache["connected"] = _saved() is not None
    return _cache["connected"]


def twilio(method, path, account, **fields):
    """One request to Twilio. It never follows a redirect, so the token can't end up anywhere else."""
    link = http.client.HTTPSConnection("api.twilio.com",timeout=15)
    try:
        link.request(method,f"/2010-04-01/Accounts/{account['sid']}{path}.json",urlencode(fields) if fields else None,
                     {"Authorization":"Basic "+base64.b64encode(f"{account['sid']}:{account['token']}".encode()).decode(),"Content-Type":"application/x-www-form-urlencoded"})
        with link.getresponse() as response:
            data, status = response.read(1_000_000), response.status
    except (OSError,http.client.HTTPException) as error:
        logging.warning("Twilio unreachable (%s)",type(error).__name__)
        raise Trouble("I can't reach Twilio. Check your internet connection.") from None
    finally:
        link.close()
    try:
        answer = json.loads(data)
    except ValueError:
        answer = {}
    if status==401:
        raise Trouble("Twilio doesn't accept that account and token. Copy both again from its console.")
    if status not in (200,201):
        raise Trouble("Twilio refused that. It says: "+(str(answer.get("message") or "no reason given"))[:200])
    return answer


def connect(sid, token, number, mine, code):
    """Check the account and keep it. Nothing is called."""
    sid, token = sid.strip(), token.strip()
    number, mine = (re.sub(r"[\s().-]","",n) for n in (number,mine))
    if not re.fullmatch(r"AC[0-9a-fA-F]{32}",sid) or not re.fullmatch(r"[0-9a-zA-Z]{32,64}",token):
        return "Please copy the whole Account SID, which starts with AC, and the whole Auth Token."
    if not NUMBER.fullmatch(number) or not NUMBER.fullmatch(mine):
        return "Write both phone numbers with a plus and the country code, such as +44 or +1."
    if number==mine:
        return "The first number is the one you got from Twilio. The second is your own phone."
    if not re.fullmatch(r"\d{4,8}",code) or len(set(code))==1 or code in "0123456789876543210":
        return "Choose a code of 4 to 8 digits that isn't easy to guess."
    account = {"sid":sid,"token":token,"from":number,"to":mine,"code":code}
    try:
        found = twilio("GET","",account)
    except Trouble as trouble:
        return str(trouble)
    if found.get("status")!="active":
        return "That Twilio account isn't active."
    accounts.store("phone",json.dumps(account))
    _cache.clear()
    return "Connected. Say, call me."


def disconnect():
    (Path(os.environ["LOCALAPPDATA"])/"NovaPilot"/"phone.bin").unlink(missing_ok=True)
    _cache.clear()


# One call ---------------------------------------------------------------------------------

def line():
    """The call that is going on, once the right code was typed."""
    return _line if _line and _line.open and not _line.over.is_set() else None


def _tell(text):
    handy.SAY.append(text)


class Line:
    def __init__(self, account, first=""):
        self.account, self.first = account, first
        self.path = "/"+secrets.token_urlsafe(32)
        self.sid = None
        self.known = threading.Event()  # The number of the call is there.
        self.over = threading.Event()
        self.cut = threading.Event()  # The user talked over Pilot.
        self.more = threading.Event()  # The user said something new.
        self.taken = self.open = self.joined = False
        self.digits, self.wrong = "", 0
        self.active = time.monotonic()
        self.socket = self.tunnel = None
        self.guard = threading.Lock()

    def run(self):
        global _line
        from websockets.sync.server import serve
        try:
            with serve(self.talk,"127.0.0.1",0,process_request=self.admit,max_size=65536,compression=None,logger=_quiet()) as server:
                threading.Thread(target=server.serve_forever,daemon=True).start()
                try:
                    host = self.reach(server.socket.getsockname()[1])
                    self.dial(host)
                    self.follow()
                finally:
                    self.over.set()
                    server.shutdown()
        except Trouble as trouble:
            _tell(str(trouble))
        except Exception as error:
            logging.warning("Call failed (%s)",type(error).__name__)
            _tell("The call didn't work.")
        finally:
            self.over.set()
            self.hang_up()
            self.close_tunnel()
            _line = None

    # Getting through

    def reach(self, port):
        """Open the tunnel and wait until it can be reached. Returns its address."""
        from streaming import close_with_pilot
        self.tunnel = subprocess.Popen([str(addons.ROOT/"phone"/"cloudflared.exe"),"tunnel","--no-autoupdate","--url",f"http://127.0.0.1:{port}"],stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT,cwd=str(addons.ROOT/"phone"),creationflags=subprocess.CREATE_NO_WINDOW)
        close_with_pilot(self.tunnel)
        lines = queue.Queue()
        threading.Thread(target=addons.Helper._read,args=(self.tunnel,lines),daemon=True).start()
        host, up, until = None, False, time.monotonic()+40
        while not (host and up):
            try:
                text = lines.get(timeout=max(.1,until-time.monotonic()))
            except queue.Empty:
                text = None
            if text is None or time.monotonic()>until:
                raise Trouble("I couldn't open the connection for the call. Try again in a minute.")
            text = text.decode("utf-8","replace")
            found = re.search(r"https://([a-z0-9-]+\.trycloudflare\.com)",text)
            host = host or found and found[1]
            up = up or "Registered tunnel connection" in text
        time.sleep(4)  # A new name takes a moment to exist.
        while time.monotonic()<until:
            if self.answers(host):
                return host
            time.sleep(1.5)
        raise Trouble("The connection for the call didn't come up. Try again in a minute.")

    @staticmethod
    def answers(host):
        """Whether the call could get through. Cloudflare is asked for the address, because Windows remembers for a while that a new name didn't exist."""
        names, link = http.client.HTTPSConnection("cloudflare-dns.com",timeout=6), http.client.HTTPSConnection(host,timeout=6)
        try:
            names.request("GET",f"/dns-query?name={host}&type=A",headers={"Accept":"application/dns-json"})
            found = [a["data"] for a in json.loads(names.getresponse().read(20000)).get("Answer",()) if a.get("type")==1]
            if not found:
                return False
            link.sock = ssl.create_default_context().wrap_socket(socket.create_connection((found[0],443),timeout=6),server_hostname=host)
            link.request("GET","/")
            return link.getresponse().read(100)==b"Nothing here\n"
        except (OSError,ValueError,http.client.HTTPException):
            return False
        finally:
            names.close()
            link.close()

    def dial(self, host):
        words = ("<Response><Connect><ConversationRelay url="+quoteattr("wss://"+host+self.path)+' welcomeGreeting="Hi, it\'s Pilot. Please type your code."'
                 ' language="en-US" interruptible="any" dtmfDetection="true"/></Connect></Response>')
        made = twilio("POST","/Calls",self.account,To=self.account["to"],From=self.account["from"],Twiml=words,Timeout=30,TimeLimit=LONGEST)
        self.sid = made.get("sid")
        self.known.set()
        if not self.sid:
            raise Trouble("Twilio didn't place the call.")

    def follow(self):
        """Wait until the call has ended."""
        until = time.monotonic()+LONGEST+60
        while not self.over.wait(3) and time.monotonic()<until:
            try:
                status = twilio("GET",f"/Calls/{self.sid}",self.account).get("status")
            except Trouble:
                continue
            if status in _ENDED:
                raise Trouble(_ENDED[status])
            if status=="completed":
                break
        if not self.joined:
            raise Trouble("Your phone was answered, but Twilio didn't connect the call to me. In Twilio's console, open the Voice settings, then Privacy and Security, and check that its AI features are turned on.")

    def hang_up(self):
        """Make sure that nothing keeps costing money."""
        if self.sid:
            try:
                twilio("POST",f"/Calls/{self.sid}",self.account,Status="completed")
            except Trouble:
                pass  # It has ended already, or its time limit ends it.

    def close_tunnel(self):
        if self.tunnel and self.tunnel.poll() is None:
            self.tunnel.kill()
            self.tunnel.wait(5)

    # Talking

    def admit(self, connection, request):
        """Only the one address, and only once."""
        with self.guard:
            if secrets.compare_digest(request.path.encode(),self.path.encode()) and not self.taken:
                self.taken = True
                return None
        return connection.respond(404,"Nothing here\n")

    def talk(self, link):
        from websockets.exceptions import ConnectionClosed
        try:
            hello = json.loads(link.recv(timeout=10))
            if hello.get("type")!="setup" or not self.known.wait(15) or not self.sid or hello.get("callSid")!=self.sid:
                logging.warning("A stranger tried to join the call")
                return
            self.socket, self.joined, self.active = link, True, time.monotonic()
            while not self.over.is_set():
                try:
                    message = json.loads(link.recv(timeout=1))
                except TimeoutError:
                    if time.monotonic()-self.active>(QUIET if self.open else 40):
                        self.goodbye("I'll hang up now. Bye!" if self.open else "Bye!")
                    continue
                if isinstance(message,dict):
                    self.take(message)
        except (ConnectionClosed,TimeoutError,ValueError):
            pass
        finally:
            self.over.set()

    def take(self, message):
        """One message from Twilio."""
        kind = message.get("type")
        if kind=="interrupt":
            self.cut.set()
        elif kind=="dtmf" and not self.open:
            self.active = time.monotonic()
            self.typed(str(message.get("digit","")))
        elif kind=="prompt" and message.get("last",True) and self.open:
            text = str(message.get("voicePrompt","")).strip()[:600]
            self.active = time.monotonic()
            if _BYE.fullmatch(text.lower().replace("’","'").rstrip(".!? ")):
                self.goodbye("Bye!")
            elif text:
                self.more.set()
                heard(text)
        elif kind=="error":
            logging.warning("Twilio reported a problem during the call")

    def typed(self, digit):
        if digit in ("*","#"):
            self.digits = ""
            return
        self.digits += digit
        if len(self.digits)<len(self.account["code"]):
            return
        right, self.digits = secrets.compare_digest(self.digits.encode(),self.account["code"].encode()), ""
        if right:
            self.open = True
            if self.first:
                self.send("Thanks. One moment.",True)
                heard(self.first)
            else:
                self.send("Thanks. What can I do for you?",True)
            return
        self.wrong += 1
        if self.wrong>=3:
            self.goodbye("That's not the code. Bye!")
        else:
            self.send("That's not it. Try again.",True)

    def send(self, text, last=False):
        """Have Twilio say something. Returns whether it got through."""
        try:
            self.socket.send(json.dumps({"type":"text","token":text,"last":last}))
            return True
        except Exception as error:  # Hung up.
            logging.warning("The phone is gone (%s)",type(error).__name__)
            self.over.set()
            return False

    def goodbye(self, words):
        if self.send(words,True):
            time.sleep(2)
            try:
                self.socket.send('{"type":"end"}')
            except Exception as error:
                logging.warning("Already hung up (%s)",type(error).__name__)
        self.over.set()

    def say(self, phrases, said=lambda phrase: None):
        """Say phrases as they come and wait until they were heard. Returns whether the user cut in or hung up."""
        self.cut.clear()
        self.more.clear()
        done = time.monotonic()
        for phrase in phrases:
            words = re.sub(r"<[^>]*>","",phrase).strip()
            if self.cut.is_set() or self.over.is_set() or words and not self.send(words+" "):
                return True
            said(phrase)
            done = max(done,time.monotonic())+len(words)/14+.2  # About how long that takes to say.
        if not self.send(" ",True):
            return True
        while time.monotonic()<done and not self.more.is_set():
            self.active = time.monotonic()
            if self.cut.wait(.1) or self.over.is_set():
                return True
        return self.cut.is_set() or self.over.is_set()


def _quiet():
    """The websocket library would write addresses into the log."""
    log = logging.getLogger("pilot.phone")
    log.setLevel(logging.CRITICAL)
    return log


@atexit.register
def _close():
    if _line:
        _line.close_tunnel()


# What can be said -------------------------------------------------------------------------

def request(t, key):
    if re.fullmatch(r"(?:(?:call|ring|phone)(?: me)?(?: on)?(?: my)?(?: cell| mobile)? ?phone|(?:call|ring|phone) me(?: up| back| now| please| right now| on my (?:cell|mobile))*|give me a (?:call|ring))",key):
        return "phone",("",)
    m = re.fullmatch(r"(?:(?:call|ring|phone) me(?: up| on my phone)?|call my phone|give me a (?:call|ring)) and (?:then )?((?:tell|read|brief|give|show|remind|say|ask|play) .{2,150})",t,re.I)
    if m:
        return "phone",(m[1],)
    if re.fullmatch(r"(?:hang up|end (?:the |this |my )?(?:phone )?call)",key) and _line:
        return "phone_end",()


def do_phone(first=""):
    global _line
    account = _saved()
    if not account:
        return SETUP
    if not addons.installed("phone"):
        return addons.missing("phone")
    with LOCK:
        if _line:
            return "I'm already on the phone with you." if line() else "I'm already calling you."
        while _calls and time.monotonic()-_calls[0]>86400:
            _calls.popleft()
        if len(_calls)>=A_DAY:
            return f"I've called you {A_DAY} times today already, so I'll stop there. Each call costs money."
        _calls.append(time.monotonic())
        _line = Line(account,first)
        threading.Thread(target=_line.run,daemon=True).start()
    return "Okay, I'm calling you. Give me about twenty seconds, then pick up and type your code."


def do_phone_end():
    if _line:
        threading.Thread(target=_line.goodbye,args=("Bye!",),daemon=True).start() if _line.socket else _line.over.set()
    return "Okay."
