"""One cancellable Ollama request per turn, with independent speech playback."""
import atexit
import http.client
import json
import logging
import queue
import re
import shutil
import socket
import subprocess
import threading
import time

from commands import chat_payload, model, named, validate, routine
import background
from feelings import CUE, fits
import learning
import prefs
import understand

# Only speak incremental text once the model has explicitly ruled out actions.
# Unknown field order falls back to complete JSON validation.
KIND = r'^\s*\{\s*(?:"kind"\s*:\s*"(?P<kind>\w+)"\s*,\s*"topic"\s*:\s*"(?P<topic>(?:[^"\\]|\\.)*)"\s*,\s*)'
FACT = re.compile(KIND)
HEADER = re.compile(KIND+r'?"actions"\s*:\s*\[\s*\]\s*,\s*"affect"\s*:\s*'
                    r'"(?P<affect>warm|gentle|calm|neutral|excited|curious|angry)"\s*,\s*"answer"\s*:\s*')
WAITING = "One moment."
LOOKUP = 6  # Seconds to look something up before answering from memory.
# Call-center phrases a small model adds however often it is told not to.
CANNED = re.compile(r"(?:so,? |and )?(?:how (?:can|may) i (?:assist|help)\b[^.!?]*|(?:is there )?anything (?:else|specific)\b[^.!?]*|what (?:else )?can i (?:do|help)\b[^.!?]*|"
                    r"(?:do you )?want (?:me )?to\b[^.!?]*|would you like\b[^.!?]*|shall we\b[^.!?]*|which one (?:calls|appeals|speaks) to you\b[^.!?]*|(?:please )?(?:let me know|feel free|don't hesitate)\b[^.!?]*|i'm (?:always )?here (?:to help|for you|if)\b[^.!?]*|if you (?:need|have) (?:any|more|further|anything)\b[^.!?]*|"
                    r"(?:sure(?: thing)?|certainly|of course|absolutely|great|great question|great choice|no problem))[.!?]*",re.I)
# Politeness that nobody needs to hear. It is left out even when nothing else was said.
POLITE = re.compile(r"(?:(?:aw+|oh|okay|sure|yes|no problem)[,!.]? )?(?:you're (?:very |most |always )?welcome|(?:it's |it was )?my pleasure|(?:any|anytime|any time)|(?:i'm )?(?:always )?(?:happy|glad) to help|don't mention it|"
                    r"(?:thanks|thank you)(?: (?:so much|very much|again))?(?: for (?:asking|saying|letting|telling|sharing|the)\b[^.!?]*)?)(?:,? (?:pilot|friend|anytime|as always))?[.!?]*",re.I)
# Claims of having done something. Conversation never does anything, so these are always untrue.
CLAIM = re.compile(r"(?:(?:sure|okay|ok|got it|alright|done|yes)[,.!]? )?(?:i'll|i will|i've|i have|i just|i'm|let me|i can|we can|we'll)(?: (?:just|now|already|also|going to))* "
                   r"(?:set(?:ting)?(?! the mood)|add(?:ed|ing)?|turn(?:ed|ing)? (?:it|that|the|down|up|off|on)|adjust(?:ed|ing)?|remind(?:ed)?|schedul\w+|not(?:e|ed) (?:that|it|down)|sav(?:e|ed|ing)|sen[dt]|open(?:ed|ing)?|clos(?:e|ed|ing)|"
                   r"paus(?:e|ed|ing)|play(?:ed|ing)?|put(?:ting)? (?:on|it)|mov(?:e|ed|ing) (?:it|that|the)|cancel\w*|remov(?:e|ed|ing)|delet(?:e|ed|ing)|slow(?:ed)? down|speak (?:more )?(?:slow|quiet|loud|soft)\w*|dim(?:med)?|mute[d]?)\b.*|"
                   r".*\bi(?:'ll| will) (?:remind you|let you know|keep an eye|wake you|tell you when)\b.*|(?:your |the )?(?:timer|alarm|reminder|note)(?: is| has been|'s)? (?:set|saved|added|cancelled|canceled)\b.*",re.I|re.S)
UNDONE = "I couldn't work out what to do there. Could you say it another way?"
TAG = re.compile(r"<[^>]*>")
_job = None
_server = None  # The Ollama process, when Pilot had to start it.


def partial_answer(raw):
    header = HEADER.match(raw)
    if not header:
        return None
    field = raw[header.end():]
    if not field.startswith('"'):
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(field)
    except ValueError:
        try:
            value = json.loads(field+'"')
        except ValueError:  # split escape or Unicode sequence
            return None
    if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        return None
    return header["affect"], value[:1500]


JOINS = re.compile(r"\s*(?:because|but|so|and|while|which|although|unless|especially)\b",re.I)


def boundary(text, first):
    """Use a short lead-in, then longer phrases for natural prosody."""
    for i, match in enumerate(re.finditer(r'\S+(?=\s)',text),1):
        word = match[0].rstrip('"”’')
        if word.endswith(("!","?")) or (word.endswith(".") and
                word.lower() not in ("mr.","mrs.","ms.","dr.","e.g.","i.e.","vs.")):
            return match.end()
        if i >= (4 if first else 9) and word.endswith((",",":",";","—")):
            return match.end()
        if first and i>=6 and JOINS.match(text,match.end()):
            return match.end()  # A natural breath, so the first words come sooner.
        # Whole sentences sound far more natural than fragments, so cut only very long ones.
        if i >= (16 if first else 28) or match.end() >= (110 if first else 180):
            return match.end()
    return 0


def unique_fields(pairs):
    result = dict(pairs)
    if len(result)!=len(pairs):
        raise ValueError("Duplicate JSON fields")
    return result


class Reply:
    timeout = 60
    patience = 2.5
    status = None

    def __init__(self, text, history, context, style, notes=None, online=False):
        """Passing notes turns on classification, so gaps can be looked up or taught."""
        self.question = text
        self.classify = self.guard = notes is not None
        self.notes = notes or ""
        self.online = online
        self.history, self.context = list(history), context
        self.topic = None
        self.headlines = None
        self.unknown = False
        self.skill = None
        self.last = ""  # What the app did just before.
        self.steps = []  # What was asked, rewritten as requests Pilot knows.
        self.claimed = False
        self.approved = False
        self.again = False
        self.payload = chat_payload(text, self.history, context, streaming=True, classify=self.classify)
        self.style = style
        self.queue = queue.Queue()
        self.cancelled = threading.Event()
        self.sock = None
        self.sent = ""
        self.said = False
        self.canned = None
        self.actions = []
        self.played = []
        self.failed = False
        self.first_phrase = None
        self.first_audio = None

    def timings(self, end, recognized):
        return (f"Estimated pause and recognition: {1000*(recognized-end):.0f} ms\n"
                f"Context and first phrase: {1000*(self.first_phrase-recognized):.0f} ms\n"
                f"Speech synthesis and first audio write: {1000*(self.first_audio-self.first_phrase):.0f} ms\n"
                f"Estimated speech end to first non-silent output: {1000*(self.first_audio-end):.0f} ms\n")

    def cancel(self):
        self.cancelled.set()
        sock = self.sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.queue.put(None)

    def emit(self, tone, answer, final=False):
        if not answer.startswith(self.sent):
            raise ValueError("Changed streaming prefix")
        mood = tone if self.style=="auto" else self.style
        while not self.cancelled.is_set():
            rest = answer[len(self.sent):]
            end = boundary(rest,not self.sent)
            if not end:
                if not final:
                    return
                end = len(rest)
            if not end:
                break
            phrase = rest[:end].strip()
            if not final and phrase.rfind("<")>phrase.rfind(">"):
                return
            clean = TAG.sub("",phrase).strip()
            cue = CUE.match(phrase)
            if not self.sent and cue and clean and fits(cue[1],mood):
                clean = cue[0]+" "+clean
            self.sent += rest[:end]
            if clean and self.guard and CLAIM.fullmatch(clean.replace("’","'")):
                self.claimed = True
            elif clean and POLITE.fullmatch(clean.replace("’","'")):
                pass
            elif clean and CANNED.fullmatch(clean):
                self.canned = clean
            elif clean:
                self.canned = None
                self.said = True
                self.queue.put((clean,mood))
        if final and not self.said and (self.canned or self.claimed):
            self.queue.put((UNDONE if self.claimed else self.canned,mood))

    def missing_fact(self, kind, topic):
        if not (self.classify and self.online):
            return False
        wanted = kind=="fact" and topic.strip() or learning.factual(self.question)
        return bool(wanted) and not learning.private(self.question,topic.strip() or self.question,self.notes)

    def read(self, response):
        raw = ""
        hold = self.classify and learning.demand(self.question)
        for line in response:
            if self.cancelled.is_set():
                return
            if not line.strip():
                continue
            packet = json.loads(line)
            if "error" in packet:
                raise RuntimeError("Ollama stream error")
            raw += packet.get("message",{}).get("content","")
            if len(raw)>20000:
                raise ValueError("Oversized model response")
            if packet.get("done"):
                if packet.get("done_reason")=="length":
                    raise ValueError("Response truncated")
                result = json.loads(raw,object_pairs_hook=unique_fields)
                actions, answer = validate(result)
                if self.classify:
                    kind = result["kind"]
                    if actions and not learning.grounded(self.question,actions):
                        kind, actions = "unsupported", []
                    self.approved = bool(actions) and not any(map(learning.uninstaller,actions))  # The user's own words asked for each of these.
                    if not actions and kind=="unsupported" and learning.is_question(self.question) and not self.sent:
                        if self.online and learning.factual(self.question) and not learning.private(self.question,result["topic"] or self.question,self.notes):
                            self.topic = result["topic"].strip() or self.question
                        else:
                            self.again = True
                        return
                    if not actions and (kind=="unsupported" or hold) and not self.sent:
                        self.unknown = True
                        return
                    if not actions and self.missing_fact(kind,result["topic"]) and not self.sent:
                        self.topic = result["topic"].strip() or self.question
                        return
                tone = result["affect"]
                if tone not in self.payload["format"]["properties"]["affect"]["enum"]:
                    raise ValueError("Unknown tone")
                if not isinstance(result["answer"],str):
                    raise ValueError("Invalid answer")
                if actions:
                    if self.sent:
                        raise ValueError("Conflicting action plan")
                    self.actions = actions
                    if routine(actions) or self.approved:
                        return
                    prompt = "Just to be safe, should I "+", then ".join(map(named,actions))+"?"
                    self.queue.put((prompt,"neutral"))
                else:
                    self.emit(tone,answer if answer.strip() else "Could you say that another way?",True)
                return
            if self.classify and self.topic is None and not hold:
                early = FACT.match(raw)
                if early and self.missing_fact(early["kind"],early["topic"]):
                    self.topic = json.loads('"'+early["topic"]+'"').strip() or self.question
                    return  # Closing the request stops the model from guessing an answer.
                if early and early["kind"]=="unsupported":
                    continue
            prefix = None if hold else partial_answer(raw)
            if prefix:
                self.emit(*prefix)
        raise EOFError("Stream closed early")

    def apology(self):
        return "I couldn't get a reply. Please check Ollama."

    def request(self):
        conn = http.client.HTTPConnection("127.0.0.1",11434,timeout=self.timeout)
        try:
            if self.cancelled.is_set():
                return
            background.BUSY.set()  # Work in the background waits while someone is talking.
            conn.request("POST","/api/chat",json.dumps(self.payload),{"Content-Type":"application/json"})
            self.sock = conn.sock
            if self.cancelled.is_set():
                return
            with conn.getresponse() as response:
                self.status = response.status
                if response.status!=200:
                    raise RuntimeError("Ollama unavailable")
                self.read(response)
        finally:
            background.BUSY.clear()
            self.sock = None
            conn.close()

    def understand(self):
        """Loose wording for something Pilot can do. Leaves the steps for finish()."""
        def connect():
            conn = http.client.HTTPConnection("127.0.0.1",11434,timeout=15)
            conn.connect()
            self.sock = conn.sock
            return conn
        background.BUSY.set()
        try:
            self.steps = understand.steps(self.question,self.last,connect)
        finally:
            background.BUSY.clear()
            self.sock = None
        return bool(self.steps)

    def seek(self, goal):
        """Look for a skill on official help pages. Nothing is saved before a spoken confirmation."""
        import skills
        found = skills.find(goal)
        if self.cancelled.is_set():
            return
        if found and not learning.problem(self.question):
            steps, source = found
            self.skill, self.unknown = (self.question,steps), False
            self.queue.put((f"Found it. {source} I'll remember that for next time.","warm"))
        else:
            self.unknown = True
            self.queue.put((learning.CANT if not self.online else "I couldn't find a way. If you tell me the steps, I'll remember them. Or say never mind.","warm"))

    def tell_news(self):
        import skills
        self.queue.put(("Let me check.","warm"))
        headlines = skills.news(self.headlines)
        if not headlines:
            self.queue.put(("I couldn't find any news about that.","warm"))
            return
        self.payload = chat_payload(self.question,self.history,"News headlines, newest first:\n"+headlines,streaming=True,article=True)
        self.payload["messages"][0]["content"] += " Summarize the three main stories in short spoken sentences, without web addresses."
        self.classify = False
        self.request()
        if self.actions:
            raise ValueError("Unexpected action")

    def look_up(self):
        """An article about the question. A slow connection counts as none, because nobody wants to wait a minute."""
        found = queue.Queue()
        def work():
            try:
                found.put((learning.research(self.topic,self.question),None))
            except Exception as error:
                found.put((None,error))
        threading.Thread(target=work,daemon=True).start()  # A late article is still saved for the next time.
        try:
            article, error = found.get(timeout=LOOKUP)
        except queue.Empty:
            raise learning.Unreachable from None
        if error:
            raise error
        return article

    def run(self):
        try:
            if self.headlines is not None:
                self.tell_news()
                return
            if self.classify and self.understand() or self.cancelled.is_set():
                return
            self.request()
            if self.again and not self.cancelled.is_set():
                # A question isn't a request to do something, so just answer it.
                self.payload = chat_payload(self.question,self.history,self.context,streaming=True,article=True)
                self.payload["messages"][0]["content"] = self.payload["messages"][0]["content"].split(" The reference data includes")[0]
                self.classify = False
                self.request()
                return
            if self.unknown and not self.cancelled.is_set():
                if self.online:
                    self.queue.put(("I haven't done that before. Let me find out how.","warm"))
                    self.seek(self.question)
                else:
                    self.queue.put((learning.CANT,"warm"))
                return
            if self.topic and not self.cancelled.is_set():
                self.queue.put(("Let me look that up.","warm"))
                try:
                    article = self.look_up()
                except learning.Unreachable:
                    self.queue.put(("The internet isn't answering, so this is from memory.","calm"))
                    self.payload = chat_payload(self.question,self.history,self.context,streaming=True,article=True)
                    self.payload["messages"][0]["content"] = self.payload["messages"][0]["content"].split(" The reference data includes")[0]
                    self.classify = False
                    self.request()
                    return
                if not article:
                    self.queue.put(("I don't know that one, and I couldn't find it online. Say, search the web for it, or teach me the answer with, remember that.","warm"))
                    return
                self.payload = chat_payload(self.question,self.history,self.context+"\nEncyclopedia article: "+article,streaming=True,article=True)
                self.classify = False
                self.request()
                if self.actions:  # Text from a web page must never lead to an action.
                    raise ValueError("Unexpected action")
        except Exception as exc:
            if not self.cancelled.is_set():
                self.failed = True
                self.actions = []
                logging.warning("Reply stream failed (%s)",type(exc).__name__)
                self.queue.put(("I lost my train of thought." if self.sent else self.apology(),"calm"))
        finally:
            self.queue.put(None)

    def phrases(self):
        threading.Thread(target=self.run,daemon=True).start()
        waited = False
        while not self.cancelled.is_set():
            try:
                value = self.queue.get(timeout=None if waited else self.patience)
            except queue.Empty:
                waited = True
                yield WAITING,"warm"  # Never leave the user wondering whether they were heard.
                continue
            waited = True
            if value is None or self.cancelled.is_set():
                break
            yield value

    def finish(self, dialogue, cut):
        steps, question = self.steps, self.question
        found = self.settle(dialogue,cut)
        if steps and found and found[0]=="routine" and dialogue.learn:
            learning.hear(question,steps,self.last)  # Its wording helps with similar requests later.
        return found

    def settle(self, dialogue, cut):
        # Only the playback consumer commits state. A cancelled worker cannot
        # leave an approvable command or add unheard text to the next turn.
        if self.failed:
            return
        if self.steps:
            return None if cut else dialogue.run_taught(self.steps)
        if self.skill:
            if cut:
                return
            learning.teach(*self.skill)
            return "routine",self.skill[1]
        if self.unknown:
            if not cut:
                dialogue.start_lesson(self.question)
            return
        if self.actions:
            if not cut:
                if routine(self.actions) or self.approved:
                    return self.actions
                dialogue.offer(self.actions)
            return
        answer = TAG.sub("", " ".join(p for p in self.played if p!=WAITING)).strip()
        if cut:
            answer = answer[:450]+" [User interrupted this reply.]"
        if answer:
            dialogue.history.extend([dict(role="user",content=self.question[:450]),
                                     dict(role="assistant",content=answer[:500])])
            dialogue.history = dialogue.history[-16:]


def close_with_pilot(process):
    """Tie a process and its children to Pilot, so none keep using graphics memory after it ends."""
    global _job
    import ctypes as c
    from ctypes import wintypes as w
    class Limits(c.Structure):
        _fields_ = [("process_time",c.c_int64),("job_time",c.c_int64),("flags",w.DWORD),("min_set",c.c_size_t),
                    ("max_set",c.c_size_t),("active",w.DWORD),("affinity",c.c_size_t),("priority",w.DWORD),("scheduling",w.DWORD),
                    ("io",c.c_uint64*6),("process_memory",c.c_size_t),("job_memory",c.c_size_t),
                    ("peak_process",c.c_size_t),("peak_job",c.c_size_t)]
    kernel = c.WinDLL("kernel32",use_last_error=True)
    kernel.CreateJobObjectW.restype = c.c_void_p
    kernel.CreateJobObjectW.argtypes = [c.c_void_p,w.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [c.c_void_p,c.c_int,c.c_void_p,w.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [c.c_void_p,c.c_void_p]
    _job = kernel.CreateJobObjectW(None,None)
    limits = Limits(flags=0x2000)  # Kill everything in the job when Pilot's handle closes.
    if not (_job and kernel.SetInformationJobObject(_job,9,c.byref(limits),c.sizeof(limits))
            and kernel.AssignProcessToJobObject(_job,int(process._handle))):
        logging.warning("Ollama may keep running after Pilot closes")


def start_ollama():
    """Start the local model server once if it isn't running. It stops again with Pilot."""
    global _server
    program = shutil.which("ollama")
    if _server or not program:
        return False
    _server = subprocess.Popen([program,"serve"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    atexit.register(_server.terminate)
    close_with_pilot(_server)
    for _ in range(40):
        time.sleep(.5)
        try:
            socket.create_connection(("127.0.0.1",11434),1).close()
            return True
        except OSError:
            if _server.poll() is not None:
                return False
    return False


def prime():
    """Let the model read the rules for understanding requests again while nobody is waiting. That makes the next answer start sooner."""
    if background.BUSY.is_set():
        return
    conn = http.client.HTTPConnection("127.0.0.1",11434,timeout=20)
    try:
        data = understand.payload("hello there")
        data["options"] = {**data["options"],"num_predict":1}
        conn.request("POST","/api/chat",json.dumps(data),{"Content-Type":"application/json"})
        conn.getresponse().read()
    except (OSError,http.client.HTTPException):
        pass  # Only a head start.
    finally:
        conn.close()


def warmup():
    """Load the language model and let it read the rules for understanding."""
    load()
    prime()


def load():
    conn = http.client.HTTPConnection("127.0.0.1",11434,timeout=60)
    try:
        data = {"model":model(),"messages":[],"stream":False,
                "keep_alive":prefs.keep(),"options":{"num_ctx":8192}}
        conn.request("POST","/api/chat",json.dumps(data),{"Content-Type":"application/json"})
        conn.getresponse().read()
    except ConnectionRefusedError:
        if start_ollama():
            load()
    except (OSError,http.client.HTTPException):
        pass  # Direct commands remain usable when Ollama is offline.
    finally:
        conn.close()
