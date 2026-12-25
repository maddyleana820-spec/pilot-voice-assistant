"""Twenty questions by voice: the user thinks of an animal and Pilot finds out which."""
import math
import random
import re

ASK = {"pet":"Do people keep it as a pet at home?","farm":"Would you find it on a farm?","fly":"Can it fly?","water":"Does it spend most of its life in water?",
       "big":"Is it bigger than a person?","tiny":"Would it fit in your hand?","meat":"Does it hunt other animals?","fur":"Does it have fur or hair?",
       "feathers":"Does it have feathers?","pattern":"Is it known for its stripes or spots?","horns":"Does it have horns, antlers or tusks?",
       "africa":"Does it live in the wild in Africa?","eggs":"Does it lay eggs?","legs":"Does it have exactly four legs?","venom":"Can it be venomous, or sting?",
       "jump":"Is it known for jumping?","night":"Is it mostly awake at night?","shell":"Does it have a shell or armor?","cold":"Does it live in very cold places?",
       "neck":"Does it have a very long neck, nose or tail?","climb":"Is it good at climbing trees?","insect":"Is it an insect?","group":"Does it usually live in big groups?"}

ANIMALS = {name:set(facts.split()) for name, facts in {
    "dog":"pet farm meat fur legs","cat":"pet meat fur legs night climb jump","rabbit":"pet farm fur legs jump","hamster":"pet tiny fur legs night","goldfish":"pet water tiny eggs",
    "parrot":"pet fly feathers eggs climb","horse":"farm big fur legs group","cow":"farm big fur legs horns pattern group","pig":"farm legs","sheep":"farm fur legs group",
    "goat":"farm fur legs horns jump climb","chicken":"farm feathers eggs group","duck":"farm fly water feathers eggs group","turkey":"farm feathers eggs","donkey":"farm fur legs",
    "lion":"big meat fur africa legs group","tiger":"big meat fur pattern legs","leopard":"meat fur pattern africa legs climb night","cheetah":"meat fur pattern africa legs","zebra":"big fur pattern africa legs group",
    "giraffe":"big fur pattern africa legs neck","elephant":"big horns africa legs neck group","rhino":"big horns africa legs","hippo":"big water africa legs","gorilla":"big fur africa climb",
    "chimpanzee":"fur africa climb group","monkey":"fur africa climb group neck","crocodile":"big meat water africa eggs legs","ostrich":"big feathers africa eggs neck","hyena":"meat fur pattern africa legs night group",
    "wolf":"meat fur legs group cold night","fox":"meat fur legs night","brown bear":"big meat fur legs climb","polar bear":"big meat fur legs cold water","panda":"big fur pattern legs climb",
    "kangaroo":"big fur jump neck group","koala":"fur climb night legs","deer":"big fur horns legs jump group","moose":"big fur horns legs cold","camel":"big fur legs africa neck",
    "squirrel":"tiny fur legs jump climb neck","mouse":"tiny fur legs night","hedgehog":"tiny legs night","bat":"fly tiny fur night group","raccoon":"fur legs night climb pattern",
    "eagle":"fly meat feathers eggs","owl":"fly meat feathers eggs night","penguin":"water feathers eggs cold group meat","flamingo":"fly feathers eggs africa neck group","peacock":"feathers eggs pattern neck",
    "swan":"fly water feathers eggs neck","pigeon":"fly feathers eggs group","shark":"big meat water","dolphin":"big meat water jump group","blue whale":"big water cold","octopus":"meat water eggs venom",
    "jellyfish":"water venom group","crab":"water shell eggs","seal":"big meat water fur cold group","seahorse":"tiny water eggs","snake":"meat eggs venom pattern","turtle":"pet water shell eggs legs",
    "tortoise":"pet shell eggs legs","frog":"tiny water eggs legs jump","lizard":"pet tiny eggs legs climb","chameleon":"pet tiny eggs legs climb meat","spider":"tiny meat eggs venom","scorpion":"tiny meat venom shell night africa",
    "bee":"farm fly tiny eggs venom insect group pattern","butterfly":"fly tiny eggs insect pattern","ant":"tiny eggs insect group","mosquito":"fly tiny eggs insect night","ladybug":"fly tiny eggs insect pattern shell","grasshopper":"fly tiny eggs insect jump",
    "snail":"tiny shell eggs"}.items()}

_LEAD = r"(?:(?:um+|uh+|well|hmm+|oh|i think|i guess|i'd say|pilot)[ ,]+)*"
YES = re.compile(_LEAD+r"(?:yes|yeah|yep|yup|sure|correct|right|exactly|definitely|of course|true|it (?:is|does|can|has|would)|that's right|you got it|usually|mostly)\b.*")
NO = re.compile(_LEAD+r"(?:no|nope|nah|never|not (?:really|at all|usually|quite|it|that)|wrong|false|it (?:isn't|doesn't|can't|hasn't|wouldn't)|incorrect)\b.*")
UNSURE = re.compile(_LEAD+r"(?:maybe|sometimes|not sure|i'm not sure|i don't know|don't know|no idea|(?:it )?depends|kind of|sort of|a bit|a little|could be|partly|skip|hard to say|i'm not certain)\b.*")


def _an(name):
    return ("an " if name[0] in "aeiou" else "a ")+name


class Twenty:
    """Answers may be wrong now and then, so every animal keeps a score rather than being ruled out."""
    LIMIT = 20

    def __init__(self):
        self.score = dict.fromkeys(ANIMALS,1.)
        self.left, self.asked, self.now = list(ASK), 0, None  # What was asked last: a fact, or ("is it", animal).

    def start(self):
        return "Think of an animal, and I'll find out which one. Answer yes, no, or not sure. Ready? "+self.next()

    def fits(self, key):
        return bool(YES.fullmatch(key) or NO.fullmatch(key) or UNSURE.fullmatch(key))

    def stop(self):
        return "Okay. We'll never know."

    def next(self):
        """The next question. A guess once one animal stands out."""
        self.asked += 1
        total = sum(self.score.values())
        ranked = sorted(self.score,key=self.score.get,reverse=True)
        if self.score[ranked[0]]/total>.6 or not self.left or self.asked>=self.LIMIT-1:
            self.now = ("is it",ranked[0])
            return f"Is it {_an(ranked[0])}?"

        def told(fact):
            """How much an answer would tell on average. Most when it splits the animals in half."""
            share = sum(s for a,s in self.score.items() if fact in ANIMALS[a])/total
            return -sum(x*math.log2(x) for x in (share,1-share) if x>0)
        best = sorted(self.left,key=told,reverse=True)[:3]
        self.now = random.choice([f for f in best if told(f)>told(best[0])-.03])
        self.left.remove(self.now)
        return ASK[self.now]

    def answer(self, key):
        """(what to say, whether the game goes on), or None if it wasn't an answer"""
        said = "unsure" if UNSURE.fullmatch(key) else "no" if NO.fullmatch(key) else "yes" if YES.fullmatch(key) else None
        if not said:
            return None
        if self.now[0]=="is it":
            name = self.now[1]
            if said=="yes":
                return f"Got it! {_an(name).capitalize()}, in {self.asked} questions. Want another round? Say, twenty questions.", False
            if said=="unsure":
                return f"Hmm. So, {_an(name)}, yes or no?", True
            del self.score[name]
        elif said!="unsure":
            for name in self.score:
                self.score[name] *= 1 if (self.now in ANIMALS[name])==(said=="yes") else .08
        if self.asked>=self.LIMIT or not self.score:
            return "I give up, you win! You know your animals.", False
        return self.next(), True


def request(key):
    if re.fullmatch(r"(?:let's |can we |i want to |i wanna )?(?:play |start )?(?:a (?:game|round) of |the )?(?:(?:twenty|20) questions|animal guessing game|guess (?:the|my) animal|akinator)(?: game)?(?: with me)?",key):
        return Twenty()
    return None
