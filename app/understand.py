"""Turn loose wording such as "it's way too loud" into requests Pilot can carry out.

One small question to the local language model, before the conversation itself. What comes back is
only a suggestion: learning.interpret checks every step against the user's own words.
"""
import http.client
import json
import re

import learning
import prefs
import reflex
from commands import model

RULES = """You turn what a user says to a voice assistant into commands. Return JSON {"do": [commands]}. Copy these forms exactly and fill in the user's own words:
volume up | volume down | set volume to 30 | mute | play pause | next track | previous track | play Believer by Imagine Dragons | search youtube for cat videos | what song is this
dim the screen | turn up the brightness | set brightness to 60 | turn off the screen | lock computer | shut down computer | restart computer | list games | take screenshot
open spotify | close spotify | minimize chrome | switch to discord | put discord on the left | open the file called budget | what's in my downloads | summarize the file called budget | summarize my latest download | write a document about volcanoes
set a pasta timer for 10 minutes | cancel the timer | how much time is left | set an alarm for 7 AM | cancel the alarm | focus for 25 minutes
remind me in 20 minutes to call Emma | remind me at 5 PM to call Emma | remind me tomorrow at 9 AM to call Emma | list my reminders | add task buy paint
add milk and eggs to my shopping list | remove milk from my shopping list | what's on my shopping list | take a note the code is 12 | read my notes
what's the weather today | what's the weather tomorrow | what's the weather on Saturday | what's the weather in Paris | brief me
speak slower | speak faster | speak louder | speak quieter
in 30 minutes pause the music | in 5 minutes turn off the screen | at 10 PM shut down computer | at 11 PM turn off the screen | every weekday at 8 AM brief me | what's planned | cancel all my plans
check my email | any important emails | read the email from Tom | find emails about the invoice | write an email to Tom saying I'm running late | reply to the email saying yes | delete the email from Tom
how many days until Christmas | dear diary I went swimming | read my diary | be more playful
i drank a glass of water | how much water did i drink today | track reading as a habit | mark the reading habit as done | how are my habits | i spent 12 euros on lunch | how much did i spend on food this month | Emma's birthday is on March 3 | whose birthday is next | make a flashcard capital of Peru, answer Lima
play rain sounds | play ocean sounds for 30 minutes | stop the sound | start a breathing exercise | tidy up my downloads | what's taking up my space | find duplicate files | when is sunset | how is the air quality | what's the moon phase | make me a password | what wi-fi am i on | what does ubiquitous mean
give me a recipe for pancakes | what can i cook with chicken | what should i cook tonight | next step | what are the ingredients | put the ingredients on my shopping list | start a 10 minute workout | start a stretching break | stop the workout | how much did i focus today | what's my screen time | what did i copy before | make a qr code for what i copied | how far is Paris from London | what's sos in morse code | start a metronome at 100 | give me a quote | word of the day | what should we talk about
play snake | open your games | feed the cat | show the cat | hide the cat
Rules: Use a command when the user asks for it or clearly hints that they want it now. For opinions, stories, feelings, jokes, advice and general questions return an empty list. If something isn't in the forms, or a needed time is missing, return an empty list. Speaking about "you" being loud or fast means the assistant's voice. Several requests become several commands in order. If the user corrects or extends the last thing that was done, return the full new command."""

# (last request and answer, what the user says, commands)
EXAMPLES = [
    ("","It's way too loud.",["volume down"]),
    ("","I like loud music.",[]),
    ("","My eyes hurt from this screen.",["dim the screen"]),
    ("","We're out of milk.",["add milk to my shopping list"]),
    ("","Give me a shout in a quarter of an hour about the oven.",["remind me in 15 minutes to check the oven"]),
    ("","I don't need Spotify anymore, and put on some Queen.",["close spotify","play Queen"]),
    ("","How do timers work?",[]),
    ("","The concert last night was so loud.",[]),
    ("","Get rid of Chrome for me.",["close chrome"]),
    ("","I'm going to bed, switch the screen off in two minutes.",["in 2 minutes turn off the screen"]),
    ("","Let me know when 20 minutes are up.",["set a timer for 20 minutes"]),
    ("","I already got the eggs.",["remove eggs from my shopping list"]),
    ("","I want to play a game.",["list games"]),
    ("","Skip this one, it's boring.",["next track"]),
    ("","Kill the music.",["play pause"]),
    ("","You can continue the song now.",["play pause"]),
    ("","Who's this artist?",["what song is this"]),
    ("","No interruptions for two hours, please.",["focus for 120 minutes"]),
    ("","Wake me up tomorrow at half seven, buddy.",["set an alarm for 7:30 AM"]),
    ("","You talk too fast.",["speak slower"]),
    ("","Send an email to Tom.",["write an email to Tom"]),
    ("","Let Sarah know by mail that the meeting is off.",["write an email to Sarah saying the meeting is off"]),
    ("","Did anybody write to me?",["check my email"]),
    ("","Has Sarah got back to me?",["read the email from Sarah"]),
    ("","Lunch was 12 euros, write that down.",["i spent 12 euros on lunch"]),
    ("","I can't sleep, put on some waves for half an hour.",["play ocean sounds for 30 minutes"]),
    ("","I should drink more water.",[]),
    ("","My cat is ill.",[]),
    ("","Remind me about the dentist.",[]),
    ("","What color should I paint my room?",[]),
    ("","I feel like exercising for five minutes.",["start a 5 minute workout"]),
    ("","Find me something with paneer for tonight.",["what can i cook with paneer"]),
    ("","I cooked with my sister yesterday.",[]),
    ("","Every morning at 7 tell me about my day.",["every day at 7 AM brief me"]),
    ('"set a pasta timer for 10 minutes", done: Pasta timer set for 10 minutes.',"Make it 15.",["set a pasta timer for 15 minutes"]),
    ('"remind me at 6 PM to water the plants", done: Reminder set.',"No, tomorrow.",["remind me tomorrow at 6 PM to water the plants"]),
    ('"set a timer for 5 minutes", done: Timer set for 5 minutes.',"Thanks. Tell me a story.",[]),
    ('"remind me about the meeting", asked: When should I remind you?',"Tomorrow at ten.",["remind me tomorrow at 10 AM to go to the meeting"]),
    ('"send an email to Tom", asked: What should it say?',"That I'll be ten minutes late.",["write an email to Tom saying I'll be ten minutes late"]),
    ('"set an alarm", asked: For what time?',"Seven in the evening.",["set an alarm for 7 PM"]),
    ('"what\'s the weather today", done: Oslo. 3 degrees.',"And in Rome?",["what's the weather in Rome"]),
]
# Plain questions about the world and small talk never need this step.
CHAT = re.compile(r"(?:tell me (?:a|about)|why|who(?! (?:sings|sang|is singing|made|plays|is) (?:this|that|it)\b)|how (?:do|does|did|old|tall|far|many(?! (?:minutes|hours|seconds)\b.*\bleft\b))|what (?:is|are|was|were) (?:a|an|the (?:capital|meaning|difference))|explain|what (?:do you think|makes)|give me (?:an idea|ideas|tips|advice)|i (?:feel|think|love|hate)|do you|are you|should i)\b",re.I)


def _turn(last, text):
    return ("Last done: "+last+"\n" if last else "")+"User: "+text


def payload(text, last=""):
    messages = [{"role":"system","content":RULES}]
    for before, said, steps in [*EXAMPLES,*(("",said,steps) for said,steps in [*reflex.alike(text,3),*learning.similar(text)])]:
        messages += [{"role":"user","content":_turn(before,said)},{"role":"assistant","content":json.dumps({"do":steps})}]
    return {"model":model(),"stream":False,"think":False,"keep_alive":prefs.keep(),
            "format":{"type":"object","properties":{"do":{"type":"array","items":{"type":"string","maxLength":160},"maxItems":4}},"required":["do"]},
            "options":{"temperature":0,"num_ctx":8192,"num_predict":160},
            "messages":[*messages,{"role":"user","content":_turn(last,text)}]}


def worth_asking(text, last=""):
    return (1 if last else 2)<=len(text.split())<=40 and (bool(last) or not CHAT.match(text.strip()))


# These need the user's own words for it, however sure a model is.
CAREFUL = {"lock computer","turn off the screen","cancel the timer","cancel the alarm"}


def _known(text, request, last):
    """The steps of a request without details. There is nothing in it that a model could have made up."""
    return learning.interpret(text,request,last) if request in CAREFUL else learning.split_steps(request)[0]


def _agreed(text, step, wanted, last):
    """Two models that came to the same request separately are trusted: an umbrella means today's weather."""
    name, chance = reflex.guess(text)
    return _known(text,name,last) if len(wanted)==1 and name==step.lower() and chance>.6 and name not in ("chat","other") else []


def steps(text, last, connect):
    """Checked steps, or [] when this is conversation. connect() gives a connection that can be cancelled."""
    reflex.follow()
    known = reflex.sure(text) if not last or len(text.split())>2 else ""
    if known=="chat" and not last:
        reflex.COUNTS["chat"] += 1
        return []
    if known not in ("","chat"):
        found = _known(text,known,last)
        if found:
            reflex.COUNTS["act"] += 1
            return found
    if not worth_asking(text,last):
        return []
    conn = connect()
    try:
        conn.request("POST","/api/chat",json.dumps(payload(text,last)),{"Content-Type":"application/json"})
        with conn.getresponse() as response:
            if response.status!=200:
                return []
            wanted = json.loads(json.loads(response.read(200_000))["message"]["content"])["do"]
    except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):
        return []  # The conversation that follows reports any real problem.
    finally:
        conn.close()
    found = []
    for step in wanted if isinstance(wanted,list) else []:
        checked = (learning.interpret(text,step,last) or _agreed(text,step,wanted,last)) if isinstance(step,str) else []
        if not checked:
            return []  # Half of a request is worse than asking again.
        found += checked
    return found[:6]
