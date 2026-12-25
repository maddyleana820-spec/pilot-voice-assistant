"""Games to play by talking: a quiz, guess the number, and rock paper scissors."""
import random
import re

import tracker
import guessing
import wordgames
from organizer import number

QUESTIONS = [("What is the capital of Australia?","Canberra","canberra"),("How many legs does a spider have?","Eight","eight|8"),("Which planet is closest to the sun?","Mercury","mercury"),
             ("What gas do plants take in from the air?","Carbon dioxide","carbon dioxide|co2"),("Who painted the Mona Lisa?","Leonardo da Vinci","leonardo|da vinci"),("What is the largest ocean?","The Pacific","pacific"),
             ("How many minutes are in two hours?","A hundred and twenty","120|(?:a |one )?hundred (?:and )?twenty"),("What is the tallest animal?","The giraffe","giraffe"),("In which country are the pyramids of Giza?","Egypt","egypt"),
             ("What is the chemical symbol for gold?","A U","a\\.? ?u"),("Which is the largest planet in our solar system?","Jupiter","jupiter"),("Who wrote Romeo and Juliet?","William Shakespeare","shakespeare"),
             ("How many strings does a normal guitar have?","Six","six|6"),("What is frozen water called?","Ice","ice"),("Which country has a maple leaf on its flag?","Canada","canada"),
             ("What is the square root of 81?","Nine","nine|9"),("Which animal is known as man's best friend?","The dog","dogs?"),("What is the longest side of a right triangle called?","The hypotenuse","hypotenuse"),
             ("How many players from one team are on the pitch in football?","Eleven","eleven|11"),("What is the capital of Japan?","Tokyo","tokyo"),("Which organ pumps blood through the body?","The heart","heart"),
             ("What is the hardest natural material?","Diamond","diamonds?"),("How many colors are in a rainbow, traditionally?","Seven","seven|7"),("Which sea animal has three hearts?","The octopus","octopus"),
             ("What is the smallest prime number?","Two","two|2"),("Which metal is liquid at room temperature?","Mercury","mercury"),("What do bees make?","Honey","honey"),("Which continent is the Sahara in?","Africa","africa"),
             ("What is the longest river in South America?","The Amazon","amazon"),("Which planet has the most visible rings?","Saturn","saturn"),("Who developed the theory of relativity?","Albert Einstein","einstein"),("What is the main ingredient of guacamole?","Avocado","avocados?"),
             ("How many bones does an adult human have?","Two hundred and six","206|two hundred (?:and )?six"),("Which language has the most native speakers?","Mandarin Chinese","mandarin|chinese"),("What is the largest land animal?","The elephant","elephants?"),("In which city is the Colosseum?","Rome","rome"),
             ("Which instrument has 88 keys?","The piano","piano"),("What do you call a baby kangaroo?","A joey","joey"),("Which is the smallest continent?","Australia","australia"),("Who was the first person on the moon?","Neil Armstrong","armstrong"),
             ("What is the currency of Japan?","The yen","yen"),("How many sides does a hexagon have?","Six","six|6"),("Which gas makes up most of the air?","Nitrogen","nitrogen"),("What is the fastest land animal?","The cheetah","cheetah"),
             ("Which country gave the Statue of Liberty to the United States?","France","france"),("What is the largest organ of the body?","The skin","skin"),("In which country is Machu Picchu?","Peru","peru"),("Who invented the World Wide Web?","Tim Berners-Lee","berners"),
             ("What is the largest desert with sand?","The Sahara","sahara"),("How many days does a leap year have?","Three hundred and sixty-six","366|three hundred (?:and )?sixty[- ]six"),("Which bird is a symbol of peace?","The dove","dove"),("What is H two O?","Water","water"),
             ("Which country is the Taj Mahal in?","India","india"),("How many zeros are in one million?","Six","six|6"),("Which fruit do raisins come from?","Grapes","grapes?"),("What is the boiling point of water in Celsius?","One hundred degrees","100|(?:a |one )?hundred"),
             ("Which planet is called the red planet?","Mars","mars"),("Who painted The Starry Night?","Vincent van Gogh","van gogh|vincent")]
GIVE_UP = re.compile(r"(?:i )?(?:don't|do not) know|no idea|dunno|skip(?: (?:it|this(?: one)?))?|pass|next(?: question)?|tell me|i give up",re.I)


def _guess(key):
    """The number in a short guess such as "is it forty two", or 0."""
    found = re.fullmatch(r"(?:(?:is it|maybe|how about|what about|i guess|i say|i think|it's|um|uh|then|okay|number)[ ,]+)*(\d{1,3}|[a-z]+(?:[- ][a-z]+)?)",key)
    return 0 if not found else int(found[1]) if found[1].isdigit() else number(found[1]) if found[1] not in ("a","an") else 0


class Quiz:
    def __init__(self, length=5):
        self.left, self.score, self.length = random.sample(QUESTIONS,length), 0, length

    def start(self):
        return f"Quiz time, {self.length} questions. {self.left[0][0]}"

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key) or re.search(r"\b(?:"+self.left[0][2]+r")\b",key,re.I))

    def stop(self):
        return f"Okay. You had {self.score} right."

    def answer(self, key):
        """(what to say, whether the game goes on), or None if it wasn't an answer"""
        _, right, pattern = self.left.pop(0)
        if re.search(r"\b(?:"+pattern+r")\b",key,re.I):
            self.score += 1
            said = random.choice(("Yes! ","Correct. ","That's it. "))
        else:
            said = ("It was " if GIVE_UP.fullmatch(key) else "Not quite. It was ")+right[0].lower()*(right.split()[0] in ("The","A") and right!="A U")+right[(right.split()[0] in ("The","A") and right!="A U"):]+". "
        if self.left:
            return said+self.left[0][0], True
        return said+f"You got {self.score} out of {self.length}."+(" Impressive!" if self.score>=self.length-1 else " Want another round? Say, play a quiz."), False


class Guess:
    def __init__(self):
        self.secret, self.tries = random.randint(1,100), 0

    def start(self):
        return "I'm thinking of a number from 1 to 100. What's your guess?"

    def fits(self, key):
        return bool(GIVE_UP.fullmatch(key) or _guess(key))

    def stop(self):
        return f"Okay. It was {self.secret}."

    def answer(self, key):
        n = _guess(key)
        if GIVE_UP.fullmatch(key):
            return f"It was {self.secret}.", False
        if not n:
            return None
        self.tries += 1
        if n==self.secret:
            return f"{n} is right! It took you {self.tries} guess{'es' if self.tries!=1 else ''}.", False
        return ("Higher" if n<self.secret else "Lower")+random.choice((".",", keep going."," than that.")), True


class Hands:
    BEATS = {"rock":"scissors","paper":"rock","scissors":"paper"}

    def __init__(self):
        self.mine = self.yours = 0

    def start(self):
        return "First to two wins. Rock, paper or scissors?"

    def fits(self, key):
        return bool(re.fullmatch(r"(?:(?:i (?:take|choose|pick|have)|okay|um|uh)[ ,]+)*(?:rock|paper|scissors?)",key))

    def stop(self):
        return "Okay, good game."

    def answer(self, key):
        found = re.search(r"\b(rock|paper|scissors?)\b",key)
        if not found:
            return None
        yours, mine = found[1].rstrip("s")+"s"*found[1].startswith("sc"), random.choice(tuple(self.BEATS))
        if yours==mine:
            return f"I also have {mine}. Again!", True
        won = self.BEATS[yours]==mine
        self.yours += won
        self.mine += not won
        said = f"I have {mine}. "+("You win this one. " if won else "That one's mine. ")
        if 2 in (self.yours,self.mine):
            return said+("You win the game!" if won else "I win the game! Good match."), False
        return said+f"{self.yours} to you, {self.mine} to me. Next?", True


def request(key):
    if re.fullmatch(r"(?:let's |can we |i want to )?(?:play |do |start |give me )?(?:a |the |some )?(?:quiz|trivia(?: questions?)?|quiz questions?|quiz game|trivia game|quiz me|trivia quiz)|(?:quiz|test) me",key):
        return Quiz()
    if re.fullmatch(r"(?:let's |can we |i want to )?(?:play |start )?(?:the )?(?:guess(?:ing)? (?:the |a |my )?(?:number|game)|number guessing game)",key):
        return Guess()
    if re.fullmatch(r"(?:let's |can we |i want to )?(?:play |start )?rock,? paper,? (?:and |or )?scissors",key):
        return Hands()
    return tracker.game(key) or guessing.request(key) or wordgames.request(key)
