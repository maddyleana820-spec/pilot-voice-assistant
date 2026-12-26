"""A record of the websites Pilot itself contacted, so that anyone can check what leaves the computer.

Only the site, the reason, the time and a count are kept, for a week. Never what was asked.
"""
import json
import logging
import re
import socket
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
from http.client import HTTPSConnection
from urllib.request import HTTPSHandler, build_opener

FILE = Path(__file__).resolve().parent/"online.json"
DAYS = 7
LOCAL = {"127.0.0.1","localhost","::1",""}
WHY = (("open-meteo.com","the weather"),("frankfurter.dev","exchange rates"),("news.google.com","news headlines"),("youtube.com","finding a video"),("wikipedia.org","facts"),("wiktionary.org","facts"),("datamuse.com","word meanings"),("themealdb.com","recipes"),("speed.cloudflare.com","a speed test"),("coinbase.com","a price"),("itunes.apple.com","finding a podcast"),("archive.org","free audiobooks"),("radio-browser.info","the list of radio stations"),
       ("stackexchange.com","research"),("imap.gmail.com","reading your email"),("smtp.gmail.com","sending your email"),("googleapis.com","your Google account"),("graph.microsoft.com","your Microsoft account"),
       ("support.google.com","learning a skill"),("support.","learning a skill"),("videolan.org","learning a skill"),("huggingface.co","downloading a voice or model"),("github.com","downloading a voice or model"))
ASKED = re.compile(r"(?:(?:can you |please )?(?:tell me |show me )?)?(?:what (?:did|have) you (?:send|sent|share|shared|do|done|been doing|upload|uploaded) (?:online|on the internet|to the internet)|"
                   r"(?:which|what) (?:websites?|sites|servers) (?:did|have) you (?:contact|contacted|visit|visited|use|used|talk to|talked to|go to|connect to|connected to)|"
                   r"(?:did|have) you (?:go|gone|been|connect|connected)(?: to)? (?:online|the internet)|who (?:did|have) you (?:talk|talked|connect|connected) to(?: online| on the internet)?|"
                   r"(?:what|which) data (?:leaves|left|has left) (?:my|this|the) (?:computer|pc|laptop))(?: today)?")
LOCK = threading.Lock()


def reason(host):
    return next((why for part,why in WHY if part in host),"looking something up")


def days():
    """{day: {site: [count, reason, last time]}} for the last week."""
    try:
        saved = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return {}
    if not isinstance(saved,dict):
        return {}
    oldest = time.strftime("%Y-%m-%d",time.localtime(time.time()-(DAYS-1)*86400))
    return {day:sites for day,sites in saved.items() if day>=oldest and isinstance(sites,dict)}


def today():
    return days().get(time.strftime("%Y-%m-%d"),{})


def note(address, why=""):
    """Count one contact. A failure here must never stop the request itself."""
    host = (urlsplit(address).hostname if "://" in address else address) or ""
    if host in LOCAL:
        return
    try:
        with LOCK:
            saved = days()
            sites = saved.setdefault(time.strftime("%Y-%m-%d"),{})
            count = sites.get(host,[0])[0]
            sites[host] = [count+1,why or reason(host),time.strftime("%H:%M")]
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(saved,indent=1),encoding="utf-8")
            tmp.replace(FILE)
    except (OSError,TypeError,IndexError) as error:
        logging.warning("The online record couldn't be written (%s)",type(error).__name__)


def connect(address, timeout=None, source_address=None):
    """Like socket.create_connection, but IPv4 first. On some networks IPv6 takes seconds to answer, or never does."""
    host, port = address
    problem = OSError("No address found")
    for family, kind, protocol, _, where in sorted(socket.getaddrinfo(host,port,0,socket.SOCK_STREAM),key=lambda a:a[0]!=socket.AF_INET):
        link = socket.socket(family,kind,protocol)
        try:
            if isinstance(timeout,(int,float)):
                link.settimeout(timeout)
            if source_address:
                link.bind(source_address)
            link.connect(where)
            return link
        except OSError as error:
            link.close()
            problem = error
    raise problem


class Quick(HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args,**kwargs)
        self._create_connection = connect


class QuickHandler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(Quick,request,context=self._context)


_opener = build_opener(QuickHandler)


def _urlopen(request, data=None, timeout=20):
    return _opener.open(request,data,timeout)


def urlopen(request, *args, **kwargs):
    note(request if isinstance(request,str) else request.full_url)
    return _urlopen(request,*args,**kwargs)


def clear():
    with LOCK:
        FILE.unlink(missing_ok=True)


def report():
    sites = today()
    if not sites:
        return "I haven't been online today. Your voice is always handled on this computer."
    reasons = {}
    for count, why, _ in sites.values():
        reasons[why] = reasons.get(why,0)+count
    parts = [why+(f", {count} times" if count>1 else "") for why,count in sorted(reasons.items(),key=lambda r:-r[1])[:4]]
    return (f"Today I contacted {len(sites)} {'site' if len(sites)==1 else 'sites'}: "+"; ".join(parts)+
            ". Your voice is always handled on this computer. The full list is in my privacy settings.")


def request(key):
    return report() if ASKED.fullmatch(key) else None
