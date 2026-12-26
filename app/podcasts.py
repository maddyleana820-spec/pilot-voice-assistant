"""Podcasts, and free audiobooks read by volunteers. Pilot plays them itself and remembers the place."""
import html
import json
import logging
import re
import threading
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request

import calm
import everyday
import outside
import prefs
import radio

ONLINE = {"podcast","audiobook","episode","listen_on"}
LARGEST = 2_500_000  # Enough for the newest hundred episodes of a long podcast.
_items, _at = [], 0  # [(title, link)] of what plays: a podcast from new to old, a book from its first chapter.
_what = ("","")  # ("podcast" or "book", its name)


def _read(link, most=4_000_000):
    if not radio._public(link):
        raise ValueError("not a public address")
    with outside.urlopen(Request(link,headers=radio._AGENT),timeout=12) as page:
        return page.read(most)


def _clean(text, most=90):
    return " ".join(re.sub(r"<[^>]*>|[*_`{}\[\]\\]"," ",html.unescape(re.sub(r"<!\[CDATA\[(.*?)\]\]>",r"\1",text,flags=re.S))).split())[:most]


def episodes(feed):
    """[(title, link)] from a podcast's list, the newest first."""
    # Read by pattern, not as XML, so that a hostile or broken list can do no harm.
    found = []
    for item in re.findall(r"<item\b.*?(?=<item\b|</channel>|\Z)",feed,re.S)[:300]:
        title, sound = re.search(r"<title[^>]*>(.*?)</title>",item,re.S), re.search(r"<enclosure\b[^>]*?\burl=[\"']([^\"']+)[\"']",item)
        if sound:
            found.append((_clean(title[1]) if title else "An episode",html.unescape(sound[1])))
    return found


def find_podcast(name):
    """(its name, its episodes), or None."""
    shows = json.loads(_read(f"https://itunes.apple.com/search?media=podcast&limit=5&term={quote(name,safe='')}"))["results"]
    for show in [s for s in shows if s.get("feedUrl")][:3]:
        try:
            found = episodes(_read(show["feedUrl"],LARGEST).decode("utf-8","replace"))
        except (OSError,ValueError) as error:
            logging.warning("A podcast's list failed (%s)",type(error).__name__)
            continue
        if found:
            return _clean(str(show.get("collectionName","")),60) or name, found
    return None


def find_book(name):
    """(its title, its chapters) from the free LibriVox recordings, or None."""
    asked = re.findall(r"\w+",re.sub(r"\b(?:the|a|an|by|and|of|or|not)\b"," ",name.lower()))
    words = " AND ".join(asked)
    if not words:
        return None
    where = quote(f"collection:librivoxaudio AND (title:({words}) OR (title:({words.replace(' AND ',' OR ')}) AND creator:({words.replace(' AND ',' OR ')})))",safe="")
    books = json.loads(_read(f"https://archive.org/advancedsearch.php?q={where}&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=creator&sort%5B%5D=downloads+desc&rows=8&output=json"))["response"]["docs"]
    for book in books:
        key = str(book.get("identifier",""))
        about = re.findall(r"\w+",f"{book.get('title')} {book.get('creator')}".lower())
        if not re.fullmatch(r"[\w.-]+",key) or not set(asked)<=set(about):  # "Harry Potter" isn't Beatrix Potter.
            continue
        files = json.loads(_read(f"https://archive.org/metadata/{key}/files",20_000_000)).get("result",[])
        for kind in ("64Kbps MP3","128Kbps MP3","VBR MP3"):  # The small ones start sooner.
            parts = sorted((f for f in files if f.get("format")==kind and f.get("name")),key=lambda f:f["name"])
            if parts:
                return _clean(str(book.get("title") or name),60), [(_clean(str(f.get("title") or f"Part {n}")),f"https://archive.org/download/{key}/{quote(f['name'])}") for n,f in enumerate(parts,1)]
    return None


class Episode(radio.Radio):
    """One recording, from a place in it."""
    def __init__(self, title, link, start=0):
        super().__init__(title,link)
        self.patience, self.kept = 2, start
        self.kind, self.place = "episode: "+title, start

    def pieces(self):
        import av
        with av.open(self.link,timeout=(12,12),options={**radio.OPTIONS,"probesize":"262144"}) as recording:
            if self.place>1:
                recording.seek(int(self.place*av.time_base))
            change = av.AudioResampler(format="flt",layout="stereo",rate=radio.RATE)
            for frame in recording.decode(audio=0):
                for part in change.resample(frame):
                    yield part.to_ndarray().reshape(-1,2)
                if frame.time is not None:
                    self.place = frame.time
                    if self is _player and abs(self.place-self.kept)>20:  # In case the computer goes off.
                        self.kept = self.place
                        _save(self.place)
                if self.done.is_set() and self.level<=.001:
                    return
        if not self.done.is_set():
            self.done.set()
            threading.Thread(target=_ended,args=(self,),daemon=True).start()


_player = None


def _ended(one):
    """A finished chapter leads to the next one. A finished podcast episode doesn't start another."""
    if one is not _player:
        return
    if _what[0]=="book" and _at+1<len(_items):
        _start(_at+1)
    else:
        _save(0)


def playing():
    return bool(_player and not _player.done.is_set() and calm.playing()==_player.kind)


def _save(place):
    if _items:
        prefs.put("listening",{"kind":_what[0],"name":_what[1],"items":[list(i) for i in _items[max(0,_at-1):_at+40]],"at":min(_at,1),"place":round(place)})


def _start(at, place=0):
    global _at, _player
    if not radio._public(_items[at][1]):
        return False
    one = Episode(*_items[at],place)
    _at, _player = at, one
    calm.start(one)
    one.ready.wait(30)
    if one.heard:
        _save(place)
    else:
        calm.stop()
    return one.heard


def _open(kind, name, find):
    global _items, _what
    try:
        found = find(name)
    except HTTPError:
        return "The list isn't available right now. Try again later."
    except (OSError,ValueError,KeyError,TypeError) as error:
        logging.warning("Nothing to listen to (%s)",type(error).__name__)
        return f"I couldn't reach the list of {kind}s. Check your internet connection."
    if not found:
        return None
    if playing():
        do_listen_pause()
    _what, _items = (kind,found[0]), found[1]
    return "" if _start(0) else "I found it, but the recording won't play right now."


def do_podcast(name):
    said = _open("podcast",name,find_podcast)
    if said is None:
        return f"I couldn't find a podcast called {name}."
    return said or f"Here's the newest episode of {_what[1]}: {_items[0][0]}."


def do_audiobook(name):
    said = _open("book",name,find_book)
    if said is None:
        return f"I couldn't find a free recording of {name}. I only have older books that are free for everyone, such as Pride and Prejudice."
    return said or f"Here's {_what[1]}, read by volunteers."


def do_episode(way):
    if not _items and not _remember():
        return "Nothing is playing. Say, play the podcast, and its name."
    step = way if _what[0]=="book" else -way  # "Next" is the next chapter, but podcasts are kept from new to old.
    if _what[0]=="podcast" and way==1 and _at==0:
        return f"That's the newest episode of {_what[1]}. Say, previous episode, for the one before."
    if not 0<=_at+step<len(_items):
        return "There are no more."
    return f"Here's {_items[_at][0]}." if _start(_at+step) else "That one won't play right now."


def do_listen_pause():
    if not playing():
        return "Nothing is playing."
    place = _player.place
    calm.stop()
    _save(place)
    return "Okay. Say, continue my "+("book" if _what[0]=="book" else "podcast")+", to go on from here."


def _remember():
    """Bring back what was heard last."""
    global _items, _what, _at
    kept = prefs.get("listening")
    try:
        items = [(str(title),str(link)) for title,link in kept["items"]]
        _what, _items, _at = (str(kept["kind"]),str(kept["name"])), items, min(int(kept["at"]),len(items)-1)
        return max(1,int(kept["place"])) if items else 0
    except (KeyError,TypeError,ValueError):
        return 0


def do_listen_on():
    place = _remember()
    if not place:
        return "There's nothing to continue yet. Say, play the podcast, and its name."
    return f"Going on with {_what[1]}." if _start(_at,max(0,place-5)) else "It won't play right now."


def do_listen_jump(seconds):
    if not playing():
        return "Nothing is playing."
    place = max(0,_player.place+seconds)
    return "" if _start(_at,place) else "I couldn't move there."


def do_listen_name():
    if not playing():
        return "Nothing is playing."
    return f"This is {_items[_at][0]}, from {_what[1]}. You're {everyday.duration(max(1,round(_player.place)))} in."


# Requests ------------------------------------------------------------------------------

_NONE = re.compile(r"(?:the|this|that|my|an?|it|one|last|last played|album|app|player|please|now|again|aloud|out loud|to me|for me|episodes?|(?:next )?episode .*|.*\b(?:season|tv|netflix|show|songs?|music)\b.*)")


def _name(kind, name):
    """The request for a podcast or book by its name, unless no name was said."""
    name = re.sub(r"(?: and (?:play|read) it)?(?: (?:to|for) me)?(?: (?:from (?:the )?(?:first|start|beginning)|please|now))*$","",name)
    name = re.sub(r"^(?:for me |(?:the )?(?:latest|newest|next|last|most recent) episode (?:of|from|in) |version of |the )+","",name)
    return None if _NONE.fullmatch(name) or len(name)<2 else (kind,(name,))

_PLAY = r"(?:play|start|put on|listen to|i want to (?:listen to|hear)|find|open|read)(?: me)?"
_ELSE = re.compile(r"\b(?:spotify|youtube|audible|apple|google|kindle|browser|app)\b")


def request(key):
    """(name, details) for one of these requests, or None."""
    if playing():
        if re.fullmatch(r"(?:stop|pause|quiet|silence|enough|(?:stop|pause) (?:it|that|playing|reading|(?:the |my |this )?(?:podcast|book|audiobook|audio book|episode)))",key):
            return "listen_pause",()
        m = re.fullmatch(r"(?:(?:skip|go|jump|fast|move) ?)(forward|forwards|ahead|back|backward|backwards)(?: (?:by )?(.+))?|(rewind)(?: (?:by )?(.+))?",key)
        if m:
            seconds = everyday.take_duration(m[2] or m[4])[0] if m[2] or m[4] else 30
            if seconds:
                return "listen_jump",(-seconds if m[3] or m[1].startswith("back") else seconds,)
        if re.fullmatch(r"what(?:'s| is) (?:this|playing|on)(?: (?:episode|podcast|book|chapter))?|(?:what|which) (?:episode|podcast|book|chapter) is (?:this|it|playing)|what am i listening to|where am i in (?:the|this|my) (?:book|podcast|episode)",key):
            return "listen_name",()
        if re.fullmatch(r"(?:next|skip|skip this)(?: one)?",key):
            return "episode",(1,)
    m = re.fullmatch(r"(?:play |start |go to |skip to )?(?:the )?(next|previous|last) (?:podcast )?(?:episode|chapter)(?: of (?:the|my) (?:podcast|book))?(?: please)?",key)
    if m and (playing() or prefs.get("listening")):
        return "episode",(1 if m[1]=="next" else -1,)
    if re.fullmatch(r"(?:continue|resume|go on with|keep playing|carry on with|continue (?:playing|reading)|resume playing|play)(?: with)? (?:my|the|that|this) (?:last )?(?:podcast|audio ?book|book|episode)(?: where (?:i|we) (?:left off|stopped))?(?: please)?",key) and (prefs.get("listening") or re.match(r"(?!play).*(?:podcast|audio ?book)",key)):
        return "listen_on",()
    if prefs.get("listening") and re.fullmatch(_PLAY+r"(?: (?:my|the|that|this))?(?: last(?: played)?)? (?:podcast|audio ?book|book)(?: (?:that )?i (?:was )?listen(?:ed|ing) to| (?:from )?where (?:i|we) (?:left off|stopped))?",key):
        return "listen_on",()
    if _ELSE.search(key):
        return None
    m = re.fullmatch(_PLAY+r" (?:the |an? |some )?(?:(?:latest|newest|most recent|last|new) (?:episode )?(?:of |from )?)?(?:the )?podcasts? (?:called |named |about |on |of )?(.{2,60})",key) or \
        re.fullmatch(_PLAY+r" (?:the |a )?(?:(?:latest|newest|most recent|last) (?:episode )?(?:of |from )?)?(?:the )?((?!latest|newest|my\b|next|this|that|an?\b|some\b|any\b|new\b|podcast\b).{2,50}?) podcast",key) or \
        re.fullmatch(_PLAY+r" the (?:latest|newest|most recent|last) episode (?:of|from) (?:the )?(.{2,50})",key)
    if m and not re.search(r"\bi (?:was )?listen|left off",m[1]) and _name("podcast",m[1]):
        return _name("podcast",m[1])
    m = re.fullmatch(_PLAY+r" (?:the |an? |my )?(?:audio ?book|book)(?: (?:called|named|of|by|titled))? (.{2,60})",key) or re.fullmatch(_PLAY+r" (?:the )?((?!my\b|an?\b|some\b|this\b|that\b).{2,60}?) (?:as an )?audio ?book",key)
    if m and (re.search(r"audio ?book",key) or re.match(r"(?:play|listen to|read)",key)) and not re.search(r"\bi (?:was )?listen|left off",m[1]):
        return _name("audiobook",m[1])
    return None
