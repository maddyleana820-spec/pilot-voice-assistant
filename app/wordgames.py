"""More games to play by talking: capitals, sums, true or false, riddles, a spelling bee, hangman and word chain."""
import random
import re

from organizer import number
from wordplay import ALPHABET

CAPITALS = dict(pair.split(":") for pair in ("France:Paris,Germany:Berlin,Italy:Rome,Spain:Madrid,Portugal:Lisbon,Greece:Athens,Sweden:Stockholm,Norway:Oslo,Denmark:Copenhagen,Finland:Helsinki,Poland:Warsaw,Austria:Vienna,Hungary:Budapest,"
            "Ireland:Dublin,Belgium:Brussels,Russia:Moscow,Turkey:Ankara,Egypt:Cairo,Kenya:Nairobi,Morocco:Rabat,Nigeria:Abuja,India:New Delhi,Nepal:Kathmandu,Pakistan:Islamabad,Bangladesh:Dhaka,China:Beijing,Japan:Tokyo,South Korea:Seoul,"
            "Thailand:Bangkok,Vietnam:Hanoi,Indonesia:Jakarta,Malaysia:Kuala Lumpur,Iran:Tehran,Iraq:Baghdad,Saudi Arabia:Riyadh,Canada:Ottawa,Mexico:Mexico City,Cuba:Havana,Brazil:Brasília,Argentina:Buenos Aires,Chile:Santiago,Peru:Lima,"
            "Colombia:Bogotá,New Zealand:Wellington,Australia:Canberra").split(","))
SOUNDS = {"Brasília":"bras[ií]lia","Bogotá":"bogot[aá]","New Delhi":"(?:new )?delhi","Kathmandu":"[ck]h?ath?mandh?u","Dhaka":"dh?ac?ka"}
FACTS = [("Bananas are berries.",True,"Botanically they are, and strawberries are not."),("The Great Wall of China is easy to see from the moon.",False,"No single building is visible from there."),("Octopuses have three hearts.",True,"Two for the gills and one for the body."),
         ("Lightning never strikes the same place twice.",False,"Tall buildings are hit many times a year."),("Honey can stay good for thousands of years.",True,"Edible honey was found in ancient tombs."),("Goldfish forget everything after three seconds.",False,"They remember things for months."),
         ("Venus is hotter than Mercury.",True,"Its thick air traps the heat."),("Humans use only ten percent of their brain.",False,"We use all of it."),("A day on Venus is longer than its year.",True,"It turns very slowly."),("Bats are blind.",False,"All of them can see."),
         ("Sharks are older than trees.",True,"By about fifty million years."),("The Sahara is the largest desert on Earth.",False,"Antarctica is a desert, and larger."),("Water boils at a lower temperature on a mountain.",True,"The air pressure is lower there."),("Bulls get angry because of the color red.",False,"It's the movement of the cloth."),
         ("Penguins live at the North Pole.",False,"In the wild they live in the south."),("Your nose and ears look bigger as you age.",True,"The tissue sags over time."),("Sound travels faster in water than in air.",True,"More than four times as fast."),("Diamonds are made of carbon.",True,"Just like the graphite in pencils."),
         ("The Eiffel Tower is taller in summer.",True,"Warm metal expands by some centimeters."),("Spiders are insects.",False,"They have eight legs and are arachnids."),("An ostrich's eye is bigger than its brain.",True,"The eye is about five centimeters wide."),("Mount Everest is the closest point to space.",False,"It's Chimborazo, because of the bulge of the Earth.")]
RIDDLES = [("What has hands but can't clap?","a clock","clock|watch"),("What gets wetter the more it dries?","a towel","towel"),("What has keys but can't open locks?","a piano","piano|keyboard"),("What goes up but never comes down?","your age","age"),
           ("What has a neck but no head?","a bottle","bottle"),("What can you catch but not throw?","a cold","cold|flu"),("What has many teeth but can't bite?","a comb","comb|zip|zipper"),("What gets bigger the more you take away?","a hole","hole"),
           ("What has cities but no houses, and rivers but no water?","a map","map"),("What belongs to you, but others use it more?","your name","name"),("What has one eye but can't see?","a needle","needle|storm|hurricane"),("What can travel around the world while staying in a corner?","a stamp","stamp"),
           ("What breaks when you say its name?","silence","silence"),("I follow you all day, but leave you in the dark. What am I?","your shadow","shadow"),("What has to be broken before you can use it?","an egg","eggs?"),("What has legs but doesn't walk?","a table","table|chair|bed"),
           ("What runs but never walks, and has a mouth but never talks?","a river","river|stream"),("What is full of holes but still holds water?","a sponge","sponge")]
SPELLING = ("necessary","beautiful","definitely","separate","rhythm","embarrass","occasion","believe","weird","conscience","government","restaurant","tomorrow","surprise","immediately","knowledge","calendar","vacuum","neighbor","library","February","government","privilege","recommend","bicycle","chocolate","elephant","favorite",
            "island","scissors","squirrel","mountain","language","medicine","orchestra","parallel","question","receipt","sandwich","umbrella")
SECRET = ("elephant","computer","rainbow","chocolate","mountain","penguin","guitar","football","library","dragon","pirate","rocket","blanket","kitchen","diamond","volcano","butterfly","astronaut","keyboard","sunflower","umbrella","treasure","crocodile","breakfast","adventure")
CHAIN = {letter:words.split() for letter,words in zip("abcdefghijklmnopqrstuvwyz",(
    "apple animal ankle arrow autumn actor airport answer","bread bridge bottle button bicycle banana butter bird","candle castle camera carpet cloud coffee circle cousin","dream dinner doctor dragon desert dolphin door","eagle engine evening elephant energy earth egg","flower forest finger feather family friend frog",
    "garden guitar glass ghost grape giraffe gold","hammer honey house horse hotel heart hill","island insect ice iron idea ink igloo","jungle jacket juice jewel journey jam","kitchen kitten king kite knife kettle","ladder lemon light lion library lake leaf","mirror mountain music monkey market moon milk",
    "needle night nose nest number notebook north","ocean orange onion owl oven office orchestra","pencil piano pepper planet pirate paper pillow","queen question quilt quiet quarter","rabbit river rocket ring rain rose road","silver spoon summer star snake school stone","table tiger train tree teacher tomato tower",
    "umbrella uncle unicorn universe uniform","village violin volcano valley vegetable","window winter water whale wolf wheel","yellow yogurt yard year yacht","zebra zipper zoo zero"))}
CHAIN["x"] = ["xylophone"]
GIVE_UP = re.compile(r"(?:i )?(?:don't|do not) know|no idea|dunno|skip(?: (?:it|this(?: one)?))?|pass|next(?: (?:question|one))?|tell me|i give up|(?:give me )?(?:the )?(?:answer|solution)",re.I)
GOOD, BAD = ("Yes! ","Correct. ","That's it. ","Right. "), ("Not quite. ","Sorry, no. ")


class Round:
    """Five questions. Each is (question, answer to say, pattern of right answers)."""
    name = "round"

    def __init__(self, questions):
        self.left, self.score, self.length = questions, 0, len(questions)

    def start(self):
        return f"{self.length} {self.name}. {self.left[0][0]}"

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key) or re.search(rf"\b(?:{self.left[0][2]})\b",key,re.I))

    def stop(self):
        return f"Okay. You had {self.score} right."

    def answer(self, key):
        """(what to say, whether the game goes on)"""
        _, right, pattern = self.left.pop(0)
        won = bool(re.search(rf"\b(?:{pattern})\b",key,re.I))
        self.score += won
        said = random.choice(GOOD) if won else ("" if GIVE_UP.fullmatch(key) else random.choice(BAD))+f"It's {right}. "
        if self.left:
            return said+self.left[0][0], True
        return said+f"You got {self.score} out of {self.length}."+(" Impressive!" if self.score>=self.length-1 else ""), False


class Capitals(Round):
    name = "capitals"

    def __init__(self):
        super().__init__([(f"What's the capital of {land}?",city,SOUNDS.get(city,re.escape(city))) for land,city in random.sample(sorted(CAPITALS.items()),5)])


class Sums(Round):
    name = "sums"

    def __init__(self):
        made = []
        for hard in range(5):
            kind = random.choice(("plus","minus","times"))
            a, b = (random.randint(2,6+hard),random.randint(3,9+hard)) if kind=="times" else sorted((random.randint(3,20+hard*12),random.randint(3,20+hard*12)),reverse=True)
            made.append((f"What's {a} {kind} {b}?",str({"plus":a+b,"minus":a-b,"times":a*b}[kind]),""))
        super().__init__(made)

    @staticmethod
    def _number(key):
        found = re.search(r"-?\d+",key.replace(",",""))
        if found:
            return int(found[0])
        words = re.findall(r"[a-z]+(?:[- ][a-z]+)?",re.sub(r"^(?:(?:it's|is it|that's|um|uh|i think|maybe) )+","",key))
        return 0 if key in ("zero","nothing") else number(words[0]) or None if words else None

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key)) or self._number(key) is not None and len(key.split())<=6

    def answer(self, key):
        question, right, _ = self.left[0]
        self.left[0] = (question,right,"right")
        return super().answer("right" if self._number(key)==int(right) else key if GIVE_UP.fullmatch(key) else "wrong")


class TrueFalse(Round):
    name = "statements, true or false"

    def __init__(self):
        super().__init__([(text,("true" if real else "false")+". "+why.rstrip("."),real) for text,real,why in random.sample(FACTS,5)])

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key) or re.search(r"\b(?:true|false|right|wrong|yes|no|correct|lie|myth)\b",key))

    def answer(self, key):
        question, right, real = self.left[0]
        said = bool(re.search(r"\b(?:true|right|yes|correct)\b",key)) and not re.search(r"\bnot\b",key)
        self.left[0] = (question,right,"right")
        won = not GIVE_UP.fullmatch(key) and said==real
        why = next(why for text,_,why in FACTS if text==question)
        self.left.pop(0)
        self.score += won
        text = (random.choice(GOOD) if won else f"No, it's {'true' if real else 'false'}. ")+why+" "
        return (text+self.left[0][0],True) if self.left else (text+f"You got {self.score} out of {self.length}.",False)


class Riddles(Round):
    name = "riddles"

    def __init__(self):
        super().__init__(random.sample(RIDDLES,3))


def letters(key):
    """Spelled letters as one word: "N E C", "n-e-c", "november echo charlie" and "b as in bravo" all work."""
    key = re.sub(r"\b([a-z]) (?:as in|like|for) \w+",r"\1",key.lower())
    signs = {name.lower():letter for letter,name in ALPHABET.items()}|{"alpha":"a","juliet":"j","xray":"x"}
    names = {"bee":"b","see":"c","sea":"c","dee":"d","gee":"g","aitch":"h","jay":"j","kay":"k","el":"l","em":"m","en":"n","oh":"o","pea":"p","queue":"q","cue":"q","are":"r","ess":"s","tea":"t","tee":"t","you":"u","vee":"v","why":"y","zee":"z","zed":"z"}
    out = []
    for word in re.findall(r"[a-z]+(?:-ray)?",key):
        double = 1
        if word=="double":
            out.append("*")
            continue
        found = signs.get(word) or names.get(word) or (word if len(word)==1 else "")
        if out and out[-1]=="*":
            out.pop()
            double = 2
        out.append((found or word)*double)
    return "".join(out).replace("*","")


class Bee(Round):
    name = "words to spell, letter by letter"

    def __init__(self):
        super().__init__([(f"Spell {word}.",", ".join(word.upper()),word.lower()) for word in random.sample(sorted(set(SPELLING)),5)])

    def fits(self, key):
        spelled = re.findall(r"\b[a-z]\b",key)
        return bool(GIVE_UP.fullmatch(key)) or len(spelled)>=3 or letters(key)==self.left[0][2]

    def answer(self, key):
        return super().answer(key if GIVE_UP.fullmatch(key) else letters(key))


class Hangman:
    def __init__(self, word=""):
        self.word, self.tried, self.lives = word or random.choice(SECRET), set(), 7

    def shown(self):
        return ", ".join(c.upper() if c in self.tried else "blank" for c in self.word)

    def start(self):
        return f"I'm thinking of a word with {len(self.word)} letters. Guess a letter, or the whole word. B as in bravo works too."

    def _letter(self, key):
        found = letters(re.sub(r"^(?:(?:is there|is it|the letter|letter|an?(?= [a-z]\b)|maybe|i guess|how about|what about|um|uh) )+","",key))
        return found if len(found)==1 else ""

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key) or self._letter(key) or re.fullmatch(rf"(?:is it |it's |the word is |i think it's )?(?:an? )?(?:{self.word}|[a-z]{{{len(self.word)}}})",key))

    def stop(self):
        return f"Okay. The word was {self.word}."

    def answer(self, key):
        if GIVE_UP.fullmatch(key):
            return f"The word was {self.word}.", False
        letter = self._letter(key)
        if self.word in re.findall("[a-z]+",key):
            return f"Yes, it's {self.word}! You had {self.lives} lives left.", False
        if letter and letter in self.tried:
            return f"You already tried {letter.upper()}. {self.shown()}.", True
        if letter and letter in self.word:
            self.tried.add(letter)
            if set(self.word)<=self.tried:
                return f"That's the last one. The word is {self.word}. Well done!", False
            return f"Yes. {self.shown()}.", True
        if letter:
            self.tried.add(letter)
        self.lives -= 1
        if not self.lives:
            return f"No, and that was your last life. The word was {self.word}.", False
        return (f"No {letter.upper()}. " if letter else "That's not it. ")+f"{self.lives} {'lives' if self.lives>1 else 'life'} left. {self.shown()}.", True


class Chain:
    def __init__(self):
        self.last = random.choice([w for words in CHAIN.values() for w in words if w[-1] not in "xyz"])
        self.used, self.count = {self.last}, 0

    def start(self):
        return f"Word chain. Each word starts with the last letter of the one before. I say {self.last}, so yours starts with {self.last[-1].upper()}."

    @staticmethod
    def _word(key):
        found = re.fullmatch(r"(?:(?:um|uh|okay|then|i say|how about|maybe|the|an?) )*([a-z]{2,20})",key)
        return found[1] if found else ""

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key) or self._word(key))

    def stop(self):
        return f"Okay. We made {self.count} link{'s' if self.count!=1 else ''}."

    def answer(self, key):
        word = self._word(key)
        if GIVE_UP.fullmatch(key):
            return f"Then I win. For example, {next((w for w in CHAIN[self.last[-1]] if w not in self.used),self.last[-1].upper())}. You found {self.count}.", False
        if not word:
            return None
        if word[0]!=self.last[-1]:
            return f"{word.capitalize()} starts with {word[0].upper()}. I need a word with {self.last[-1].upper()}.", True
        if word in self.used:
            return f"We already had {word}. Another one with {self.last[-1].upper()}?", True
        self.used.add(word)
        self.count += 1
        mine = [w for w in CHAIN.get(word[-1],[]) if w not in self.used]
        if not mine:
            return f"{word.capitalize()}. Hm, I can't think of anything with {word[-1].upper()}. You win, with {self.count} words!", False
        self.last = random.choice(mine)
        self.used.add(self.last)
        return f"{self.last.capitalize()}. Now one with {self.last[-1].upper()}.", True


_PLAY = r"(?:let's |can we |i want to |i'd like to )?(?:play |do |start |give me |have )?(?:a |an |the |some |another )?"
_NAMES = ((Capitals,r"capitals?(?: (?:quiz|game|cities))?|capital city quiz|(?:quiz|test) me (?:on|about) (?:the )?capitals?(?: cities)?|geography quiz"),
          (Sums,r"(?:math|maths|mental math|arithmetic|number|sums)(?: (?:quiz|game|practice|sprint|test))|(?:quiz|test) me (?:on|in|with) (?:math|maths|sums)|practice (?:my )?(?:math|maths|sums)"),
          (TrueFalse,r"true (?:or|and) false(?: (?:quiz|game))?"),(Riddles,r"riddles?|(?:tell|ask|give) me (?:a |another |some )?riddles?"),
          (Bee,r"spelling (?:bee|quiz|game|test|practice)|(?:quiz|test) me on (?:my )?spelling"),(Hangman,r"hang ?man|guess the word|word guessing(?: game)?"),(Chain,r"word chain|word ?chain game|chain of words|last letter game"))


def request(key):
    return next((game() for game,pattern in _NAMES if re.fullmatch(_PLAY+"(?:"+pattern+")(?: with me)?",key)),None)