"""Reading sentences aloud, to measure how well Pilot hears its user and to collect recordings for training.

The recordings stay in voices/practice on this PC and are never sent anywhere.
"""
import json
import re
import shutil
import wave

import numpy as np

import fixes
import learning

SENTENCES = """Open Spotify and play some music.
Close Google Chrome.
What's the weather like tomorrow?
Set a timer for 15 minutes.
Remind me at 5 PM to call Emma.
Add milk, eggs and bread to my shopping list.
Turn the volume down a little.
Search YouTube for cooking videos.
Play Believer by Imagine Dragons.
What time is it in Tokyo?
Switch to Discord.
Take a screenshot.
Put Notepad on the left side of the screen.
Wake me up at 7 tomorrow morning.
How much battery do I have left?
Tell me a story about a brave little robot.
Do I have any new emails?
Write an email to Sarah saying I'll be late.
Open my downloads folder.
Lock the computer.
Skip this song.
Pause the video.
What's on my calendar today?
Minimize all the windows.
Make the screen a bit brighter.
How do you say thank you in French?
Cancel the alarm.
What's the capital of Australia?
Turn off the screen in 20 minutes.
Remove bread from my shopping list.
Read me the latest news headlines.
Can you explain how a rainbow is made?
Start a focus session.
Who wrote Romeo and Juliet?
I had a really long day at school.
Give me an idea for dinner tonight.
Open Microsoft Word and start a new document.
Restart the computer at 10 PM.
Play the next episode.
Go back to the previous track.
Feed the cat.
Let's play a quiz.
How many days until Christmas?
Take a note that the door code has changed.
Summarize this page for me.
Close all the tabs in the browser.
What did you just say?
Stop listening for now.
Mute the microphone.
Thanks, that was very helpful.""".split("\n")


def folder():
    return learning.BASE/"voices"/"practice"


def results():
    """What was heard for each sentence that was read: {sentence: text}."""
    try:
        saved = json.loads((folder()/"heard.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return {}
    return {s:saved[s] for s in SENTENCES if isinstance(saved,dict) and isinstance(saved.get(s),str) and _file(s).is_file()}


def _file(sentence):
    return folder()/f"{SENTENCES.index(sentence)+1:02d}.wav"


def words(text):
    text = re.sub(r"\b([ap])\.? ?m\b\.?",r"\1m",text.lower().replace("’","'"))
    text = re.sub(r"(\d)([a-z])",r"\1 \2",text.replace("'",""))
    return re.sub(r"[^a-z0-9 ]"," ",text).split()


def mistakes(sentence, heard):
    """How many words were wrong, missing or too many. "You Tube" for "YouTube" is no mistake."""
    a, b = words(sentence), words(heard)
    if "".join(a)=="".join(b):
        return 0
    row = list(range(len(b)+1))
    for i,x in enumerate(a,1):
        corner, row[0] = row[0], i
        for j,y in enumerate(b,1):
            corner, row[j] = row[j], min(row[j]+1,row[j-1]+1,corner+(x!=y))
    return row[-1]


def summary():
    found = results()
    if not found:
        return ""
    wrong = {s:mistakes(s,h) for s,h in found.items()}
    right = sum(not n for n in wrong.values())
    share = 100*(1-min(1,sum(wrong.values())/sum(len(words(s)) for s in found)))
    return f"{len(found)} of {len(SENTENCES)} sentences read. Pilot heard {right} of them completely right, and {share:.0f}% of the words."


def forget():
    shutil.rmtree(folder(),ignore_errors=True)


class Practice:
    """One round. The settings window shows it, and Live hands over every sentence it hears."""
    def __init__(self):
        done = results()
        self.todo = [s for s in SENTENCES if s not in done] or list(SENTENCES)
        self.message = "Read the sentence aloud, the way you normally talk."
        self.tries = 0

    @property
    def sentence(self):
        return self.todo[0] if self.todo else ""

    def skip(self):
        if self.todo:
            self.todo.pop(0)
        self.tries = 0
        self.message = "Skipped. Here is the next one."

    def take(self, sound, heard):
        """Keep a recording if it was this sentence. After a second try it counts either way, because then Pilot is the one who is wrong."""
        sentence = self.sentence
        if not sentence:
            return
        wrong = mistakes(sentence,heard)
        self.tries += 1
        if not words(heard) or wrong>.5*len(words(sentence)) and self.tries<2:
            self.message = f"I heard “{heard.strip()}”. Please read it once more." if words(heard) else "I didn't catch that. A bit louder, please."
            return
        self.save(sentence,sound,heard)
        if wrong<=2:
            fixes.learn(heard,sentence)
        self.message = "Heard every word." if not wrong else f"I heard “{heard.strip()}”. That helps me learn."
        self.tries = 0
        if self.sentence==sentence:  # Not skipped in the meantime.
            self.todo.pop(0)

    @staticmethod
    def save(sentence, sound, heard):
        folder().mkdir(parents=True,exist_ok=True)
        raw = getattr(sound,"raw",None)
        sound = np.asarray(sound if raw is None else raw,dtype=np.float32)
        with wave.open(str(_file(sentence)),"wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(16000)
            file.writeframes((np.clip(sound,-1,1)*32767).astype("<i2").tobytes())
        found = {**results(),sentence:heard.strip()}
        tmp = folder()/"heard.tmp"
        tmp.write_text(json.dumps(found,indent=1,ensure_ascii=False),encoding="utf-8")
        tmp.replace(folder()/"heard.json")