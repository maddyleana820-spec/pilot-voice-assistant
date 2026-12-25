"""Stories told with feeling, and translations in a native voice. Both come from the local language model."""
import json
import re

import mail
import prefs
from commands import model
from feelings import CUE, MOODS, fits, plain
from streaming import Reply

TELL = """You tell short stories out loud, like a gifted storyteller. Write 12 to 18 lines. Every line is one or two short spoken sentences and starts with the mood it is told in:
[calm] [curious] [excited] [gentle] [warm] [angry]
Change the mood as the story moves. At most three times, start a line with a sound after the mood: <laugh>, <gasp> or <sigh>, only where the teller would really make it.
Give the hero a name, a small problem, a surprise and a good ending. Use dialogue. Suitable for all ages, unless the user asks for scary, then gently spooky. No title, no markdown, no questions to the listener, no moral.
Example lines:
[calm] Far out at sea, on a rock no bigger than a kitchen, lived a lighthouse keeper called Odd.
[excited] <gasp> The light had gone out!"""
LINE = re.compile(r"\s*\[?(\w+)\]?\s*(.*)",re.S)

# Pilot's voice model speaks these itself. Others are shown, and said the way they sound.
SPOKEN = {"Spanish":("es","ef_dora","em_alex"),"French":("fr-fr","ff_siwis","ff_siwis"),"Italian":("it","if_sara","im_nicola"),"Portuguese":("pt-br","pf_dora","pm_alex"),"Hindi":("hi","hf_alpha","hm_omega")}


class Story(Reply):
    def __init__(self, text, history=(), style="auto"):
        super().__init__(text,[],"",style)
        past = [h for h in list(history)[-2:]] if re.search(r"\b(?:another|more|same)\b",text,re.I) else []
        self.payload = {"model":model(),"stream":True,"think":False,"keep_alive":prefs.keep(),"options":{"temperature":.9,"num_ctx":8192,"num_predict":900},
                        "messages":[{"role":"system","content":TELL},*past,{"role":"user","content":text}]}

    def line(self, text):
        text = re.sub(r"[*`#_]","",text).strip()
        if not text:
            return
        m = re.match(r"\[(\w+)\]\s*(.*)",text,re.S)
        mood, text = (m[1].lower(),m[2]) if m else ("warm",text)
        mood = mood if mood in MOODS else "warm"
        cue, words = CUE.match(text), re.sub(r"\[\w+\]","",plain(text)).strip()
        if words:
            mood = mood if self.style=="auto" else self.style
            self.said = True
            self.queue.put(((cue[0]+" " if cue and fits(cue[1],mood) else "")+words,mood))

    def read(self, response):
        waiting, total = "", 0
        for packet in response:
            if self.cancelled.is_set():
                return
            if not packet.strip():
                continue
            packet = json.loads(packet)
            if "error" in packet:
                raise RuntimeError("Ollama stream error")
            piece = packet.get("message",{}).get("content","")
            waiting, total = waiting+piece, total+len(piece)
            *lines, waiting = waiting.split("\n")
            for text in lines:
                self.line(text)
            if packet.get("done") or total>8000:
                if packet.get("done_reason")!="length":
                    self.line(waiting)
                return
        raise EOFError("Stream closed early")


def translate(words, language):
    """(what to show and say, whether Pilot can say it in that language)."""
    field = language.lower()
    task = (f"Translate the words between the tags from English into {language}. In {field}, write natural, everyday {language} in {'Devanagari letters' if language=='Hindi' else 'its own script'}, as a native speaker would say it. "
            f"In sounds, spell how that {language} sentence is pronounced, in Latin letters with hyphens between syllables, leaving out no word.")
    for _attempt in range(2):
        answer = mail._model(task,f"<words>{words}</words>",{field:{"type":"string"},"sounds":{"type":"string"}})
        text = " ".join(re.sub(r"</?words>","",str(answer[field])).split()).strip("\"“”")[:600]
        if text and not (language=="Hindi" and text.isascii()) and (text.lower().strip(" .!?")!=words.lower().strip(" .!?") or len(words.split())<3):
            break
    else:
        raise mail.Trouble("I couldn't translate that. Please try again.")
    return (text,"",True) if language in SPOKEN else (text," ".join(str(answer["sounds"]).split())[:600],False)
