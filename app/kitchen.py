"""Recipes, read out one step at a time while your hands are busy."""
import random
import re
import threading
from urllib.parse import quote

import organizer
from outside import urlopen  # noqa: F401 (tests replace it)
import wordplay

ONLINE = {"recipe","cook_with"}
SITE = "https://www.themealdb.com/api/json/v1/1/"
_UNITS = (("tablespoons",r"tbsp?s?|tbls?|tblsp"),("teaspoons",r"tsp?s?"),("grams",r"gr?"),("kilograms","kg"),("milliliters","ml"),("ounces","oz"),("pounds","lbs?"),("minutes","mins?"),("hours","hrs?"))
STATE = {"recipe":None,"at":-1,"found":[]}
LOCK = threading.Lock()


def plain(text):
    """Written measures as words, so that the voice reads them well."""
    text = re.sub(r"(\d+)\s*[-–]\s*(\d+)",r"\1 to \2",text)
    for word, short in _UNITS:
        text = re.sub(rf"(?<![A-Za-z])({short})\b(?:\.(?= [a-z(]))?",word,re.sub(rf"(\d)({short})\b",r"\1 \2",text),flags=re.I)
    text = re.sub(r"\b(1|1/2|1/4|½|¼|half an?|an?) (tablespoon|teaspoon|gram|kilogram|milliliter|ounce|pound|minute|hour)s\b",r"\1 \2",text)
    text = re.sub(r"\s*/\s*(\d+)\s*°?\s*F\b","",re.sub(r"(\d+)\s*°\s*C\b|(\d+)\s*C\b(?=[\s/,.)]|$)",lambda m:f"{m[1] or m[2]} degrees",text))
    text = re.sub(r"\((\d+)\s*°\s*F[^)]*\)","",text)
    return " ".join(text.split())


def steps(text):
    """The instructions in pieces that are short enough to remember."""
    out = []
    for line in re.split(r"[\r\n]+",text):
        line = re.sub(r"^(?:step\s*)?\d*\s*[.):-]?\s*","",line.strip(),flags=re.I)
        if len(line)<12 or re.match(r"prep\s*:",line,re.I):
            continue
        piece = ""
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])",line):
            if piece and len(piece)+len(sentence)>230:
                out.append(plain(piece))
                piece = ""
            piece = f"{piece} {sentence}".strip()
        if piece:
            out.append(plain(piece))
    return out


def read(meal):
    parts = []
    for i in range(1,21):
        what, much = (str(meal.get(f"{k}{i}") or "").strip() for k in ("strIngredient","strMeasure"))
        if what:
            parts.append((plain(much),what.lower()))
    return {"name":meal["strMeal"].strip(),"from":meal.get("strArea") or "","parts":parts,"steps":steps(meal.get("strInstructions") or "")}


def _get(path):
    return wordplay._get(SITE+path).get("meals") or []


def _open(recipe, others=()):
    with LOCK:
        STATE.update(recipe=recipe,at=-1,found=list(others))
    names = [what for _,what in recipe["parts"]]
    return (f"{recipe['name']}. You need {len(names)} things: {wordplay._joined(names)}. It has {len(recipe['steps'])} steps. "
            "Say next step when you're ready, or put the ingredients on my shopping list.")


def do_recipe(dish=""):
    try:
        found = _get("search.php?s="+quote(dish) if dish else "random.php")
        if not found and " " in dish:  # "spicy chicken curry" is there as "chicken curry".
            found = _get("search.php?s="+quote(dish.split(" ",1)[1]))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return wordplay.OFFLINE
    found = [m for m in found if m.get("strInstructions")]
    if not found:
        return f"I have no recipe for {dish}. Say, look up a recipe for {dish} online, and I'll search the web."
    words = dish.casefold().split()
    best = min(found,key=lambda m:(sum(w not in m["strMeal"].casefold() for w in words),len(m["strMeal"])))
    return _open(read(best),[m["strMeal"] for m in found if m is not best][:4])


def do_cook_with(what):
    try:
        found = [m["strMeal"] for m in _get("filter.php?i="+quote(what.replace(" ","_")))]
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return wordplay.OFFLINE
    if not found:
        return f"I found nothing with {what}. Try one main ingredient, such as chicken or rice."
    picked = random.sample(found,min(4,len(found)))
    with LOCK:
        STATE["found"] = picked
    return f"With {what} you could make {', '.join(picked[:-1])+' or '+picked[-1] if len(picked)>1 else picked[0]}. Say, give me the recipe for the one you like."


def do_step(move):
    with LOCK:
        recipe = STATE["recipe"]
        if not recipe:
            return "No recipe is open. Say, for example, give me a recipe for pancakes."
        if move=="stop":
            STATE.update(recipe=None,at=-1)
            return "Okay, I closed the recipe. Enjoy your meal!"
        if move=="parts":
            return "You need "+wordplay._joined([f"{much} {what}".strip() for much,what in recipe["parts"]])+"."
        if move=="other":
            others = STATE["found"]
            return f"There's also {wordplay._joined(others)}." if others else "That's the only one I found."
        at = {"next":STATE["at"]+1,"back":STATE["at"]-1,"again":STATE["at"],"first":0}.get(move,move if isinstance(move,int) else 0)
        if at>=len(recipe["steps"]):
            return f"That was the last step. Enjoy your {recipe['name']}!"
        STATE["at"] = at = max(0,at)
        last = " That's the last step." if at==len(recipe["steps"])-1 else ""
        return f"Step {at+1}. {recipe['steps'][at]}{last}"


def do_shop():
    recipe = STATE["recipe"]
    if not recipe:
        return "No recipe is open."
    import extras
    for _, what in recipe["parts"]:
        extras.do_list_add("shopping",what)
    return f"I put {len(recipe['parts'])} things for {recipe['name']} on your shopping list."


def request(t, key):
    m = re.fullmatch(r"(?:(?:give|find|get|show|read|i need|i want|look for|search for|do you have|have you got)(?: me)?(?: a| the| some| any)?(?: good| easy| simple| quick)* )?(?:the )?recipes? (?:for|of) (?:a |an |some |the )?([a-z][a-z' -]{1,40})",key) or re.fullmatch(
        r"(?:give|find|get|show|read)(?: me)? (?:a |an |the )?([a-z][a-z' -]{1,40}?) recipe",key) or re.fullmatch(r"how (?:do|can|should) (?:i|you|we) (?:cook|bake) (?:a |an |some |the )?([a-z][a-z' -]{1,40})",key) or re.fullmatch(
        r"(?:i'm|i am) (?:hungry for|craving|in the mood for) (?:a |an |some )?([a-z][a-z' -]{1,30}?),? (?:and )?how (?:is it made|do i (?:make|cook|bake) (?:it|one|some|that))",key)
    if m and not re.fullmatch(r"random|new|good|easy|simple|quick|nice|dinner|lunch|breakfast|something|this|that|it|different|the ingredients",m[1]):
        return "recipe",(m[1],)
    if re.fullmatch(r"(?:give|find|show|tell|suggest)(?: me)? (?:a |some )?(?:random |new |good |easy |nice |different )?recipe(?: idea)?|(?:give me|do you have|i need|any)(?: an?| some| any)? (?:idea|ideas|suggestion|suggestions) (?:for|on) (?:dinner|lunch|what to cook|cooking)(?: tonight| today)?|"
                    r"what (?:should|can|could|shall) (?:i|we) (?:cook|make for (?:dinner|lunch))(?: tonight| today)?|surprise me with a recipe",key):
        return "recipe",()
    m = re.fullmatch(r"what (?:can|could|should) (?:i|we) (?:cook|make|bake|eat) with (?:some |the |my |a |an )?([a-z][a-z -]{1,30})|(?:give me |any |find )?(?:recipes?|ideas?|something to (?:cook|make)) with (?:some |a |an )?([a-z][a-z -]{1,30})",key)
    if m:
        return "cook_with",(m[1] or m[2],)
    if re.fullmatch(r"(?:(?:what's|what is|read|tell me|give me|go to|on to) )?(?:the )?next (?:cooking )?step(?: please)?",key):
        return "step",("next",)
    if re.fullmatch(r"(?:(?:what was|read|tell me|go to|go back to) )?(?:the )?(?:previous|last) (?:cooking )?step|(?:go )?back (?:a|one) step",key):
        return "step",("back",)
    if re.fullmatch(r"(?:repeat|read|say) (?:the|that|this) (?:cooking )?step(?: again)?",key):
        return "step",("again",)
    m = re.fullmatch(r"(?:read |go to |tell me |what's )?step (?:number )?(\d{1,2}|[a-z]+)",key)
    if m and (m[1].isdigit() or organizer.number(m[1])):
        return "step",(max(0,(int(m[1]) if m[1].isdigit() else organizer.number(m[1]))-1),)
    if re.fullmatch(r"(?:(?:what are|read|tell me|repeat|list|read me) )?(?:the |all the )?ingredients(?: again)?|what (?:ingredients )?do i need for (?:the|this) recipe|how much of everything(?: do i need)?",key):
        return "step",("parts",)
    if re.fullmatch(r"(?:stop|close|end|finish|quit) (?:the |this )?(?:recipe|cooking)|i(?:'m| am) (?:done|finished) cooking",key):
        return "step",("stop",)
    if re.fullmatch(r"(?:any |do you have |are there )?(?:an)?other recipes?|(?:what|which) other recipes(?: are there| do you have)?",key):
        return "step",("other",)
    if re.fullmatch(r"(?:put|add) (?:the |all the |all |these |those )?ingredients (?:to|on|onto) (?:my |the )?shopping list",key):
        return "shop",()