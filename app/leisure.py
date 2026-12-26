"""Everyday extras: time spent on activities, facts, party questions and pages of Windows."""
from datetime import date, timedelta
import os
import random
import re
from urllib.parse import quote

import everyday
import talents
import tracker

_ACT = {"read":"reading","reading":"reading","study":"studying","studied":"studying","studying":"studying","work":"working","worked":"working","working":"working","practice":"practice","practiced":"practice","practicing":"practice",
        "walk":"walking","walked":"walking","walking":"walking","run":"running","ran":"running","running":"running","exercise":"exercise","exercised":"exercise","exercising":"exercise","meditate":"meditation","meditated":"meditation","meditating":"meditation","meditation":"meditation",
        "draw":"drawing","drew":"drawing","drawing":"drawing","write":"writing","wrote":"writing","writing":"writing","coded":"coding","code":"coding","coding":"coding","gaming":"gaming","cycled":"cycling","cycling":"cycling","swam":"swimming","swimming":"swimming","cooking":"cooking","yoga":"yoga","piano":"piano","guitar":"guitar"}

# Each of these is well documented; nothing here changes with the news.
FACTS = ("Honey found in ancient Egyptian tombs was still edible.","Octopuses have three hearts and blue blood.","A day on Venus is longer than its year.","Bananas are berries, but strawberries aren't.",
         "Wombat droppings are shaped like cubes.","The Eiffel Tower grows about fifteen centimeters taller in the summer heat.","Sharks are older than trees.","A bolt of lightning is about five times hotter than the surface of the sun.",
         "Sea otters hold hands while they sleep, so that they don't drift apart.","Scotland's national animal is the unicorn.","Your nose and ears keep changing shape as you age, but your eyes stay nearly the same size from childhood.",
         "There are more ways to shuffle a deck of cards than there are atoms on Earth.","Oxford University is older than the Aztec Empire.","A teaspoon of a neutron star would weigh billions of tons.","Cows have best friends and get stressed when they are apart.",
         "The shortest war in history, between Britain and Zanzibar, was over in under an hour.","Hummingbirds can fly backwards.","The dot over a small i is called a tittle.","Butterflies taste with their feet.","Water can boil and freeze at the same time, at what is called its triple point.",
         "Crows remember human faces for years.","The moon moves almost four centimeters farther from Earth every year.","Koala fingerprints look so much like ours that they are hard to tell apart.","About nine in ten people are right-handed.")
JOKES = ("Why did the computer go to the doctor? It had a virus.","I told my laptop a joke. It didn't laugh, but it did crash.","Why don't skeletons fight each other? They don't have the guts.","What do you call a fish without eyes? A fsh.",
         "Why did the scarecrow win a prize? He was outstanding in his field.","I'm reading a book about anti-gravity. I can't put it down.","What do you call a sleeping dinosaur? A dino-snore.","Why was the maths book sad? It had too many problems.",
         "What do you get when you cross a snowman and a vampire? Frostbite.","Why can't a bicycle stand up on its own? It's two tired.","What did the zero say to the eight? Nice belt.","Why did the coffee call the police? It got mugged.",
         "How does the moon cut its hair? Eclipse it.","What do you call cheese that isn't yours? Nacho cheese.","Why did the golfer bring two pairs of trousers? In case he got a hole in one.","What's orange and sounds like a parrot? A carrot.",
         "Why do bees have sticky hair? They use honeycombs.","What do clouds wear under their shorts? Thunderpants.","I would tell you a joke about pizza, but it's a bit cheesy.","Why did the tomato blush? It saw the salad dressing.",
         "What do you call a bear with no teeth? A gummy bear.","Why was six afraid of seven? Because seven, eight, nine.","How do you organise a space party? You planet.","What did one wall say to the other? I'll meet you at the corner.",
         "Why did the robot go on holiday? To recharge its batteries.","What's a cat's favourite colour? Purr-ple.","Why don't eggs tell jokes? They'd crack each other up.","What do you call a factory that makes okay products? A satisfactory.",
         "I used to be afraid of hurdles, but I got over it.","Why did the picture go to jail? It was framed.","What did the ocean say to the beach? Nothing, it just waved.","Why are ghosts bad liars? You can see right through them.",
         "What do you call a dog that does magic? A Labracadabrador.","Why did the keyboard break up with the mouse? It just didn't click.","My wifi and I have a strong connection. We're just not on speaking terms today.","What's a computer's favourite snack? Microchips.",
         "Why did the bicycle fall asleep? It had a long ride.","How do trees get online? They log in.","What did the buffalo say when his son left? Bison.","Why did the banana see a doctor? It wasn't peeling well.")
SONGS = ("Okay, here goes. La la la, the kettle sings, the morning shines on little things. A cup of tea, a sky of blue, and one small robot humming, just for you.","Ahem. Oh, I float upon your screen all day, I chase the boring clouds away. I've got no legs, I've got no shoes, but I can sing the battery blues.",
         "Here's a tiny one. Slow down, slow down, the day is long, the rain is playing you a song. Put down the work, put up your feet, and listen to its gentle beat.","Beep, bop, a doo wop. I've got a circuit in my heart, and you were kind right from the start. Beep, bop, that's all I know. Now clap your hands, and end the show.")
TRUTHS = ("What's the silliest thing you were ever afraid of?","What's a song you secretly love?","What was your most awkward moment this year?","Which habit would you like to lose?","What's the last thing you searched for online?","Who do you admire most, and why?",
          "What's a small lie you told recently?","What would you do with one free week and no phone?","What's the best compliment you ever got?","What did you want to be as a child?")
DARES = ("Talk like a pirate until your next turn.","Do your best robot dance for ten seconds.","Say the alphabet backwards as far as you can.","Balance on one leg for thirty seconds.","Sing the last thing you said.","Make up a poem about the nearest object.",
         "Let someone draw a tiny star on your hand.","Do ten jumping jacks.","Speak without the letter E for one minute.","Give everyone in the room a compliment.")
PROMPTS = ("What made you smile today?","What would you tell yourself from a year ago?","Which small thing went better than expected?","What is taking up too much of your energy right now?","Describe today in three words, then say why.","What are you looking forward to?",
           "Who helped you lately, and did you thank them?","What did you learn this week?","What would make tomorrow a good day?","Which decision are you putting off?")
PAGES = {"uninstall":("ms-settings:appsfeatures","Here are your apps. Pick {what} there to uninstall it."),"sound":("ms-settings:sound","Here are the sound settings. Pick the device at the top."),"camera":("microsoft.windows.camera:","Opening the camera."),
         "wifi password":("ms-settings:network-wifi","Open the properties of your network there, and choose to view the password. I don't read passwords out loud."),"text size":("ms-settings:easeofaccess-display","Move the slider for the text size there."),
         "airplane":("ms-settings:network-airplanemode","Here's the switch for airplane mode."),"bluetooth":("ms-settings:bluetooth","Pick your device there to connect it."),"eject":("ms-settings:connecteddevices","Pick the drive there and choose to remove it. Then you can unplug it."),
         "updates":("ms-settings:windowsupdate","Here's Windows Update."),"voice memo":("ms-voicerecorder:","Opening the recorder.")}
_told = {}


def _fresh(kind, choices):
    """One of these that wasn't said lately."""
    told = _told.setdefault(kind,[])
    if len(told)>=len(choices)*2//3:
        del told[:len(told)//2]
    one = random.choice([c for c in choices if c not in told])
    told.append(one)
    return one


def do_joke():
    return _fresh("joke",JOKES)


def do_sing():
    return _fresh("song",SONGS)


def do_fact():
    return _fresh("fact",FACTS)


def do_backup():
    import backup
    return backup.do_backup()


def do_party(what):
    what = what or random.choice(("truth","dare"))
    return ("Truth. " if what=="truth" else "Dare. ")+_fresh(what,TRUTHS if what=="truth" else DARES)


def do_journal_prompt():
    return _fresh("prompt",PROMPTS)+" You can answer with, dear diary."


_SEARCH = {"google":"https://www.google.com/search?q=","wikipedia":"https://en.wikipedia.org/w/index.php?search=","amazon":"https://www.amazon.com/s?k=","reddit":"https://www.reddit.com/search/?q=","ebay":"https://www.ebay.com/sch/i.html?_nkw=","bing":"https://www.bing.com/search?q=",
           "google images":"https://www.google.com/search?udm=2&q=","github":"https://github.com/search?q=","pinterest":"https://www.pinterest.com/search/pins/?q=","netflix":"https://www.netflix.com/search?q=","spotify":"https://open.spotify.com/search/","google scholar":"https://scholar.google.com/scholar?q=","etsy":"https://www.etsy.com/search?q=","imdb":"https://www.imdb.com/find/?q=","twitch":"https://www.twitch.tv/search?term=","steam":"https://store.steampowered.com/search/?term="}


def do_site_search(site, words):
    os.startfile(_SEARCH[site]+quote(words))
    return f"Here's {words} on {site.title()}."


def do_settings_page(name, what=""):
    address, said = PAGES[name]
    try:
        os.startfile(address)
    except OSError:
        return "Windows didn't open that page."
    return said.format(what=what)


# Activities ----------------------------------------------------------------------------

def do_activity(name, minutes):
    today = date.today().isoformat()
    tracker._change("INSERT INTO counted(what,day,amount) VALUES (?,?,?)","did:"+name,today,minutes)
    total = tracker._rows("SELECT SUM(amount) FROM counted WHERE what=? AND day=?","did:"+name,today)[0][0]
    return f"Noted, {everyday.duration(minutes*60)} of {name}."+(f" That makes {everyday.duration(int(total)*60)} today." if total>minutes else "")


def activities(days=7):
    """[(name, minutes, days)] of the last days, the longest first."""
    since = (date.today()-timedelta(days=days)).isoformat()
    return [(what[4:],int(total),count) for what,total,count in tracker._rows("SELECT what,SUM(amount),COUNT(DISTINCT day) FROM counted WHERE what LIKE 'did:%' AND day>? GROUP BY what ORDER BY SUM(amount) DESC",since)]


def do_activity_read(name=""):
    rows = [r for r in activities() if not name or r[0]==name]
    if not rows:
        return f"Nothing {'about '+name+' ' if name else ''}in the last seven days. Say, I read for 30 minutes."
    return "In the last seven days: "+", ".join(f"{everyday.duration(total*60)} of {what}" for what,total,_ in rows[:5])+"."


# Requests ------------------------------------------------------------------------------

_DOING = "|".join(sorted(_ACT,key=len,reverse=True))


def request(t, key):
    """(name, details) for one of these requests, or None."""
    m = re.fullmatch(r"(?:log|add|note|record|track) (.{3,40}?) (?:of|for) ("+_DOING+r")|i (?:just |did )?("+_DOING+r") for (.{3,40}?)(?: today| just now)?|i did (.{3,40}?) of ("+_DOING+r")(?: today)?",key)
    if m:
        seconds, left = everyday.take_duration(m[1] or m[4] or m[5])
        if 60<=seconds<=57600 and not left:
            return "activity",(_ACT[m[2] or m[3] or m[6]],seconds//60)
    m = re.fullmatch(r"how (?:much|long) (?:did|have) i (?:been )?("+_DOING+r")(?: this week| lately)?",key)
    if m:
        return "activity_read",(_ACT[m[1]],)
    if re.fullmatch(r"(?:how did i spend my time|what have i logged|show my activities|what did i spend my time on)(?: this week)?",key):
        return "activity_read",()
    if re.fullmatch(r"(?:tell me |give me |do you know |say )?(?:a |an(?:other)? |one more |some )?(?:random |fun |interesting |cool |weird )+facts?|(?:tell me )?something (?:interesting|cool|i don't know)|surprise me with a fact|another fact",key):
        return "fact",()
    if re.fullmatch(r"(?:tell me |give me |say |do you know |got )?(?:a(?:nother)? |any |one more |some )?(?:good |funny |new )?jokes?|make me laugh",key):
        return "joke",()
    if re.fullmatch(r"sing(?: (?:me|us))?(?: (?:a|another|your) (?:song|tune|lullaby))?(?: (?:to|for) me)?|can you sing",key):
        return "sing",()
    if re.fullmatch(r"(?:back ?up|make a (?:backup|copy) of|save a (?:backup|copy) of) (?:everything|all)?(?: ?(?:you know|my pilot data|your data|yourself|your memory|my data in pilot))(?: about me)?",key):
        return "backup",()
    m = re.fullmatch(r"(?:let's play |play )?truth or dare|(?:i (?:pick|choose|take) |give me a )?(truth|dare)",key)
    if m and (m[1] is None or key!=m[1] or "truth" in _told or "dare" in _told):
        return "party",(m[1] or "",)
    if re.fullmatch(r"(?:give me |i need )?(?:a |another )?(?:journal|journaling|diary|writing) prompt|what should i write (?:about )?in my (?:diary|journal)",key):
        return "journal_prompt",()
    sites = "|".join(sorted(_SEARCH,key=len,reverse=True))
    m = re.fullmatch(r"(?:search|look(?: up)?|check)(?: on| in)? (?P<a>"+sites+r") (?:for )?(?P<b>.{2,100})|(?:search|look|find)(?: for| up)? (?P<d>.{2,100}?) (?:on|in|at) (?P<c>"+sites+r")|(?P<e>google) (?P<f>(?!docs|sheets|maps|drive|calendar|images|(?:is|was|were|has|had|can|does|did|and|or|will|made|just)\b)[a-z0-9].{2,100})",key)
    if m:
        return "site_search",(m["a"] or m["c"] or m["e"],m["b"] or m["d"] or m["f"])
    m = re.fullmatch(r"uninstall (?:the |my )?(.{2,40})",key)
    if m:
        return "settings_page",("uninstall",m[1].title())
    for name, pattern in (("sound",r"(?:change|switch|set|choose|pick) (?:the |my )?(?:sound |audio )?(?:output|speakers?|sound device|audio device)(?: device)?(?: to .{2,30})?|(?:play|put) the sound (?:through|on) (?:the |my )?(?:headphones|headset|earbuds|speakers?|tv|monitor|other .{3,20})"),
                          ("camera",r"(?:take|make) a (?:photo|picture|selfie)(?: (?:of me|with (?:the |my )?(?:webcam|camera)))?|open (?:the |my )?(?:webcam|camera)(?: app)?"),
                          ("wifi password",r"(?:what's|what is|show(?: me)?|tell me) (?:the |my )?(?:wi-?fi|wi fi|network|internet) password"),
                          ("text size",r"(?:make|set) (?:the |my )?(?:text|letters|font)(?: size)? (?:in|of|on) windows (?:bigger|larger|smaller)|change the text size"),
                          ("airplane",r"(?:turn (?:on|off) |switch (?:on|off) |go into )?(?:airplane|flight|aeroplane) mode"),
                          ("bluetooth",r"(?:connect|pair)(?: to)? (?:my |the )?(?:headphones|earbuds|airpods|headset|bluetooth .{3,20}|speaker|controller)|(?:connect|pair) (?:a )?(?:bluetooth|new) device"),
                          ("eject",r"(?:eject|safely remove|remove) (?:the |my )?(?:usb(?: (?:stick|drive|key))?|flash drive|thumb drive|external drive|sd card|memory stick)"),
                          ("updates",r"(?:check for|install|are there|any|look for|show)(?: any| the| my)? (?:windows )?updates|update windows|is windows up to date"),
                          ("voice memo",r"(?:record|make|take) a (?:voice (?:memo|note|recording)|sound recording)|open (?:the )?(?:voice|sound) recorder")):
        if re.fullmatch(pattern,key):
            return "settings_page",(name,)
    m = re.fullmatch(r"when(?:'s| is) (easter|christmas(?: eve)?|halloween|thanksgiving|new year(?:'s(?: (?:day|eve))?)?|valentine's day|mother's day|father's day)(?: this year| next)?",key)
    if m and talents.the_day(m[1]):
        return "countdown",(m[1],)