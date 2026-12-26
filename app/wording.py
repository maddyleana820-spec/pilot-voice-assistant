"""Other ways to say a request. When nothing understood a sentence, it is tried once more in plainer words."""
import re

from everyday import take_duration
from organizer import NUMBERS, TENS, number

_POLITE = re.compile(r"^(?:(?:please|hey|hi|okay|ok|so|well|just|kindly|also|and|olly|alexa|siri|cortana|hey google|ok google|google (?=please|can|could|what|tell|play)|can you|could you|would you|will you|can we|"
                     r"i(?:'d| would) like you to|i (?:want|need) you to|go ahead and|i was wondering if you could|do you mind|try to|be sure to|make sure to|help me)[, ]+)+",re.I)
_END = re.compile(r"(?:,? (?:please|for me|right now|at the moment|thanks|thank you|if you can|if you could|will you|would you|olly|now))+$",re.I)
_CLOCKED = r"(?:\d{1,2}|"+"|".join(NUMBERS[1:13])+r")"
_DAY = (r"(?:(?:on |for |this |next )*(?:today|tonight|tomorrow(?: (?:morning|afternoon|evening|night))?|(?:mon|tues|wednes|thurs|fri|satur|sun)day(?: (?:morning|afternoon|evening|night))?)|(?:for |on )?(?:the |my )?day after tomorrow|"
        r"(?:this |next |for the |for this |the )?(?:weekend|week|month)|(?:on )?(?:the )?(?:january|february|march|april|may|june|july|august|september|october|november|december) [\w-]+(?: \w+)?)")
_ASK = r"(?:do|does|did|is|are|am|will|would|should|can|could|what|what's|when|where|how|how's|which|who|has|have|tell|show|give|read|check|see|list|let|find|get|view|look|any|anything|please)\b"


_TWO = re.compile(r"\b(?:and|then|also)\b|, ")  # Two requests in one sentence. Only the language model can split those.
_NOT_MINE = re.compile(r"\b(?:how (?:do|does|can|should|often)|best|local|cultural|world|town|dashboard|auto\w*|opinions?|minutes|summary|sports?|free events|music events|around me|might|did|last (?:week|month|year)|a way|speak)\b")


def spoken(text):
    """Clean up a sentence: no politeness, and "seven hundred and thirty a. m." as 7:30 am."""
    text = " ".join(text.replace("’","'").strip(" .!?,").split())
    text = re.sub(r"\b([ap])\. ?m\b\.?",r"\1m",text,flags=re.I)
    text = re.sub(r"\bu\. ?s\. ?d\b\.?","usd",text,flags=re.I)
    text = re.sub(r"\bg\. ?b\. ?p\b\.?","gbp",text,flags=re.I)
    text = re.sub(r"\bg\. ?m\. ?t\b\.?","gmt",text,flags=re.I)
    text = re.sub(r"^(what|how|where|who|when|that)s\b",r"\1's",text,flags=re.I)
    def hundred(m):
        hour, more = number(m[1].lower()), number((m[2] or "").lower().replace("-"," ")) if m[2] else 0
        return f"{hour}:{more:02d}" if 1<=hour<=24 and more<60 else m[0]
    text = re.sub(r"\b("+"|".join(NUMBERS[1:13])+r") hundred(?: (?:and )?((?:"+"|".join(TENS)+r")(?:[- ](?:"+"|".join(NUMBERS[1:10])+r"))?))?(?= [ap]m\b| hours\b|$| tomorrow| today)",hundred,text,flags=re.I)
    text = re.sub(r"(?<=:\d\d) hours\b","",text)
    text = re.sub(r"\b("+_CLOCKED+r"(?::\d\d)?)(?: o'?clock)? in the morning\b",r"\1 am",text,flags=re.I)
    text = re.sub(r"\b("+_CLOCKED+r"(?::\d\d)?)(?: o'?clock)? (?:in the (?:afternoon|evening)|at night)\b",r"\1 pm",text,flags=re.I)
    text = re.sub(r"\b((?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|today)'?s (?=meeting|appointment|schedule|event|morning|afternoon|evening|weather|temperature|forecast)",r"\1 ",text,flags=re.I)
    text = re.sub(r"\b(?:for |in |over )?(?:the |this )?(?:coming|school|next (?:seven|five|few|7|5)) (?:week|days)\b","this week",text,flags=re.I)
    text = _POLITE.sub("",text)
    return _END.sub("",text).strip(" ,")


def _day_in(key):
    m = re.search(r"\b"+_DAY+r"\b",key)
    return re.sub(r"^(?:for|on) ","",m[0]) if m else ""


def _weather(key):
    """Rain, coats and temperatures, for a day and a place."""
    if re.fullmatch(r"(?:is it|will it|is it going to|will it be|is it going to be|is it a) (?:freez(?:e|ing)|storm(?:ing|y)?|thunder(?:ing)?|cloudy|foggy|chilly|nice|mild|good day (?:for|to go to) (?:the beach|the park|a walk|a picnic|a bike ride|a run))(?: (?:out|outside|overnight|right now|now|today|tonight|"+_DAY+r"))*|what should i wear(?: outside)?(?: (?:today|tonight|tomorrow))?|(?:do i need|should i (?:wear|take|bring)) (?:an? |my )?(?:hat|umbrella|coat|jacket|scarf|sweater|gloves)(?: (?:today|tonight|tomorrow|outside))*",key):
        return ("weather "+("today" if re.search("tonight|overnight",key) else _day_in(key))).strip()
    m = re.search(r"\b(rain(?:ing|y|coat)?|umbrella|snow(?:ing)?|weather|forecast|temperature|climate|jacket|coat|sweater|gloves|scarf|boots|shorts|sun ?glasses|sunny|windy|chilly|freezing|(?:cold|warm|hot|nice) outside|like outside|outside like|(?<=the )(?:high|low)(?:est temperature)?(?= (?:be |for |of |in )?(?:today|tomorrow|this)))\b",key)
    if (not m or not re.match(_ASK,key) or len(key.split())<3 or _TWO.search(key) or re.search(r"\b(?:in|at) the (?!morning|afternoon|evening|next)\w+",key) or
            re.search(r"\b(?:cook\w*|bak\w+|fry\w*|eggs?|oven|kitchen|room|fridge|cpu|gpu|processor|audio|volume|typical\w*|usually|generally|often|activities|best|smell|diary|opinion|first|birthday|following|noise|sounds?|rid|chicken|turkey|i (?:love|hate|like))\b",key)):
        return None
    if re.search(r"\b(?:yesterdays?|last|stock|shares?|year|was|were|average|history|song|movie|buy|order|remind|email|why|book|app|website|my (?:coat|jacket|sweater|boots|gloves|scarf|umbrella) (?:is|was))\b",key):
        return None
    day = _day_in(key)
    city = re.search(r"\b(?:in|for|at|(?<=weather )of|(?<=temperature )of|(?<=forecast )of|(?<=condition )of|(?<=umbrella )to) (?!the\b|home\b|be\b|rain|snow|wear|bring|take|carry|need|handy\b|shorts\b|sun ?glasses|gloves|boots|(?:next|today|tomorrow|week)\b|my\b|our\b|this\b|next\b|today\b|tomorrow\b|your\b)([a-z][a-z ]{2,30}?)(?= "+_DAY+r"\b|$)",re.sub(r"\b(?:for|on) "+_DAY+r"\b","",key))
    where = f" in {city[1].strip()}" if city and not re.search(_DAY,city[1]) else ""
    ask = "will it rain" if re.match(r"rain|umbrella",m[1]) else "will it snow" if m[1].startswith("snow") else "weather"
    return " ".join((ask+where+" "+day).split())


def _alarm(key):
    m = re.fullmatch(r"(?:alarm time|alarm me|alarm|(?:i (?:wanna|want to|need to|have to|must)|i've got to) (?:get|wake) up|get me up|i need (?:an|my) alarm|(?:set|fix|schedule|add|put|make|create|start|turn on|activate)(?: me)?(?: an?| the| my| another)?(?: (?!no\b|off\b)[a-z]+)? alarm(?: clock)?(?: to wake me(?: up)?| on)?) ?(?:for|at|to|on)? ?(.+)",key)
    if m:
        when = re.sub(r"^(?:for |after |in )(?=.*\b(?:minutes?|hours?)\b)|^(?=\w+ (?:minutes?|hours?) from now)","in ",m[1])
        when = re.sub(r" from now$","",when)
        when = re.sub(r"^(?:next morning|tomorrow morning) (?:to|at|for) (.+)$",r"tomorrow at \1",when)
        when = re.sub(r" (?:i need to|i have to|so i can|so that|because|without) .*$","",when)
        when = re.sub(r"\beveryday\b","every day",when)
        return "set an alarm "+(when if re.match(r"in |every |tomorrow |on ",when) else "for "+when)
    if re.search(r"\balarms?\b|\bwak(?:e|ing) (?:me )?up\b",key) and re.match(_ASK,key) and not _TWO.search(key) and not re.search(r"\b(?:clear|not|need|get|handle|does the system|a way|cancel|delete|remove|disable|turn|stop|fire|smoke|sound|mean|snooze|why|how do)\b",key):
        return "list my alarms"
    m = re.fullmatch(r"(?:disable|unset|deactivate|cancel|delete|remove|turn off|get rid of|kill|clear) (?:all )?(?:of )?(?:the |my |any )?(?:current |existing )?alarms?(?: (?:which|that) (?:is|are) set)?(?: (?:at|for|on|set for) (.+))?",key)
    if m:
        return f"cancel the alarm for {m[1]}" if m[1] else "cancel all alarms" if re.search(r"\ball\b|alarms",key) else "cancel my alarm"
    return None


def _at_clock(text):
    """"Friday nine am" is "Friday at nine am"."""
    return re.sub(r"(?<!\bat )(?<!\bto )(?<!\bfrom )(?<!:)\b("+_CLOCKED+r"(?::\d\d)? ?[ap]m)\b",r"at \1",text)


def _calendar(key):
    day = _day_in(key)
    if re.fullmatch(r"(?:my |the |today )*(?:schedule|agenda|calendar)(?: (?:please|today|for today))*|do i have (?:any )?(?:plans|anything (?:on|planned|going on|happening)?)(?: for| on)? ?"+_DAY+r"(?: (?:at|around) .+)?|(?:which|what) days? (?:of )?(?:this|next) week (?:do i have plans|am i (?:busy|free))|when am i free(?: "+_DAY+r")?",key):
        return f"what's on my calendar {day or ('next week' if 'next week' in key else 'this week' if 'week' in key else 'today')}"
    if re.fullmatch(r"(?:what|which) (?:event|meeting|appointment)(?: of mine)? (?:is|comes) (?:up )?next|what comes next (?:on|in) my (?:calendar|schedule|day)",key):
        return "when is my next event"
    if re.fullmatch(r"(?:am i|will i be|i'm i) (?:busy|free|available|booked)(?: .*)?|(?:is )?(?:there )?(?:anything|something|what's|what is) (?:happening|planned|scheduled|going on|coming up|booked) (?:for |on )?(?:me )?"+_DAY+r"|where am i supposed to be .+|how(?:'s| is) my (?:schedule|calendar|day)(?: .*)?",key) and not re.search(r"\bin (?:the world|my (?:city|town)|\w+ city)|\bnews\b|screen|media",key):
        return f"what's on my calendar {day or 'today'}"
    if re.match(_ASK,key) and not _TWO.search(key) and not _NOT_MINE.search(key) and re.search(r"\b(?:my|i|i'm|calendar|schedule|agenda|appointments?|meetings?)\b",key) and re.search(r"\b(?:appointments?|meetings?|events?|schedule|calendar|agenda)\b",key) and not re.match(r"(?:do|did) you|let (?!me\b)|find|tell (?!me\b)",key) and not re.search(r"\b(?:cancel|delete|remove|clear|get rid|add|create|current events|city|near|notes|mean|email|history|movie|set)\b",key):
        if re.search(r"\bnext (?:\w+ )?(?:appointment|meeting|event|thing|scheduled?)|\bnext (?:in|on) my\b|upcoming",key) and not re.search(r"next (?:week|month|\w+day)",key):
            return "when is my next event"
        m = re.fullmatch(r"(?:what time|when)(?:'s| is| do i have| are| am i having)? (?:my |the )(.+?(?:appointment|meeting))(?: "+_DAY+r")?",key)
        if m:
            return f"when is my {m[1]}"
        return f"what's on my calendar {day or 'this week'}"
    m = (re.fullmatch(r"(?:mark|put|add|note|enter|include|register|save|write)(?: down)? (?P<what>.+?) (?:in|to|on|into|onto) (?:my |the )?(?:calendar|schedule|agenda|diary)(?P<when>(?: .+)?)",key) or
         re.fullmatch(r"(?:add|put|mark|enter)(?: down)? (?:to|in|on) (?:my |the )?(?:calendar|schedule|agenda)(?P<when>(?: "+_DAY+r")?) (?P<what>.+)",key) or
         re.fullmatch(r"(?:fill|mark) (?:my |the )?calendar (?:with|for) (?P<what>.+)(?P<when>)",key) or
         re.fullmatch(r"(?:calendar invite for|set up|set|fix|arrange|organize|book|make|create|put|mark|schedule|add) (?P<what>(?:an? |my |the |our )?(?:[\w']+ ){0,4}(?:meeting|appointment|event|dinner|lunch|breakfast|party|visit|interview|exam|birthday|reservation|class)\b.*)(?P<when>)",key))
    if m and not re.search(r"\b(?:list|reminder|alarm|timer|note|playlist|every)\b|^(?:book|make) .*\b(?:flight|reservation|booking)\b",key):
        return _at_clock(f"add {re.sub(r'^(?:an? |the |my )?(?:calendar )?(?:event|entry) (?:for |called |named )?','',m['what'])} to my calendar{m['when']}")
    m = re.fullmatch(r"(?:cancel|cancels|clear|delete|remove|erase|empty|wipe|take(?= (?:off|away|.+ off)\b)|get rid of)(?: up| off| away)? (?:all |everything |out )?(?:of )?(?:my |the |on my |in my |entire |whole )*(?:scheduled |calendar )*(?:calendar|schedule|events?|appointments|meetings|day)?(?: (?:of|from|in|on) (?:my |the |all )*(?:calendar|schedule|events))?(?: (?:of all events))?(?: (?P<day>"+_DAY+r"))?",key)
    if m and re.search(r"\b(?:calendar|schedule|events|appointments|meetings|day)\b",key) and not re.search(r"\bnext (?:calendar )?event\b",key):
        return f"clear my calendar {m['day'] or ''}".strip()
    if re.fullmatch(r"(?:cancel|delete|remove)(?: my| the)? (?:next|upcoming) (?:calendar |scheduled )?(?:event|meeting|appointment)",key):
        return "cancel my next event"
    m = re.fullmatch(r"(?:cancels?|clear|delete|remove|take(?= .+ (?:off|from)\b))(?: off)? (?:my |the )?(.+?)(?: (?:from|off) (?:my |the )?(?:calendar|schedule|agenda))?(?: (?:for |on |at )?("+_DAY+r"))?(?: (?:from|off) (?:my |the )?(?:calendar|schedule|agenda))?",key)
    if m and (m[2] or re.search(r"calendar|agenda|schedule",key)) and not re.search(r"\b(?:alarm|reminder|timer|list|note|email|plan)s?\b",m[1]):
        return f"cancel {m[1]} {m[2] or ''} on my calendar".replace("  "," ")
    return None


def _lists(key):
    m = re.fullmatch(r"(?:what(?:'s| is| do i have| have i got)?(?: still| left| remaining)+|is there (?:still )?anything(?: left)?|do i (?:still )?have anything(?: left)?)(?: (?:on|in)) (?:my |the )?([a-z]+(?: [a-z]+){0,2}) list|read (?:my |the )?([a-z]+(?: [a-z]+)?) list(?: back)?(?: to me)?(?: again)?",key)
    if m and "play" not in key:
        return f"what's on my {m[1] or m[2]} list"
    if re.fullmatch(r"how many (?:tasks|to-?dos)(?: (?:do i (?:still )?have|are there|are|left|still|open|to do))*|do i have (?:any )?tasks(?: left| today)?",key):
        return "what's on my to do list"
    if re.fullmatch(r"(?:name|list|tell me) (?:all )?(?:of )?my lists",key):
        return "what lists do i have"
    if re.fullmatch(r"(?:(?:show|read|tell|give)(?: me)?|what|what are|what's|which|do i have|i (?:need|want) to (?:see|hear)|i would like to hear|where is|where are|is there anything on|(?:can you )?tell me what)(?: out)?(?: any| all| of| my| the| all my| what)* ?(?:lists?|list i have)(?: do i have| i have| (?:are )?available| do you have| have i got| today| out loud)*",key):
        return "what lists do i have"
    m = (re.fullmatch(r"(?:what's|what is|what do i have|what have i got|tell me what's|tell me what is|tell me (?:the )?items (?:that are )?|read(?: me)?(?: out)?(?: the items)?|let me (?:see|hear)|show(?: me)?(?: what's)?|check|see|view|open|list)(?: (?:on|in))? (?:my |the )?((?!to-?do\b|to do\b|task\b|play\b|alarm\b|friend|contact|price|wine\b|guest\b)[a-z]+(?: [a-z]+)?) list",key))
    if m:
        return f"what's on my {m[1]} list"
    m = re.fullmatch(r"(?:i need to )?(?:add|put) (.+?) (?:to|on) (?:my |the )?(?:to-?do list|to do list|list of things to do|list of tasks|tasks?)(?: (?:for )?(?:today|tomorrow))?",key)
    if m:
        return f"add {m[1]} to my to do list"
    m = re.fullmatch(r"(?:i (?:need|want|have) to )?(?:add|put|include|write) (.+?) (?:to|on|in|onto|into) (?:my |the |a |our )?((?!play|to-?do|to do|contact)[a-z]+(?: [a-z]+)?) list",key)
    if m:
        return f"add {m[1]} to my {m[2]} list"
    m = re.fullmatch(r"(?:i need to )?(?:add|put) (.+?) (?:to|on) (?:my |the )?(?:to-?do list|to do list|list of things to do|list of tasks|tasks?)(?: (?:for )?(?:today|tomorrow))?",key)
    if m:
        return f"add {m[1]} to my to do list"
    m = re.fullmatch(r"(?:i (?:need|want) to )?(?:create|start|make|begin|open|set up|prepare|generate)(?: me)? (?:a |an |another )?(?:new |blank |empty )*(?:([a-z]+(?: [a-z]+)?) )?list(?: (?:called|named|of|for|with the (?:name|title)) (?:my |the )?([a-z]+(?: [a-z]+)?))?",key)
    if m and not re.search(r"play|\breading of\b",key):
        name = m[1] or m[2] or ""
        return ("start a new list "+("" if name in ("new","blank","me") else name)).strip()
    if re.fullmatch(r"(?:remove|delete|erase)(?: the| my)? last (?:item|one|thing)(?: listed| (?:from|on|off) (?:my |the )?list)?",key):
        return "remove last item from my list"
    m = re.fullmatch(r"(?:remove|delete|erase|take)(?: off)? (?:the )?(?:item )?(.+?) (?:from|off) (?:my |the )?list",key)
    if m and m[1] not in ("it","that","this","item","that item","the item"):
        return f"remove {m[1]} from my list"
    m = re.fullmatch(r"(?:remove|get rid of|delete|erase|clear) (?:my |the )?(?:list (?:for|of) (?:the |my )?)?((?!to-?do|to do|task|play|last|this|that|whole|entire)[a-z]+(?: (?!list)[a-z]+)?)(?: list)?",key)
    if m and "list" in key and m[1]!="list":
        return f"clear my {m[1]} list"
    return None


_ZONE = {"eastern":"new york","central":"chicago","mountain":"denver","pacific":"los angeles","gmt":"reykjavik","greenwich":"reykjavik"}
_NAMED = "|".join(("london paris berlin madrid rome moscow tokyo osaka beijing shanghai delhi mumbai chennai bangalore kolkata hyderabad dubai singapore sydney melbourne brisbane perth auckland wellington toronto vancouver "
                   "montreal chicago boston seattle houston dallas denver miami atlanta phoenix washington istanbul cairo lagos nairobi johannesburg seoul bangkok jakarta manila lisbon dublin amsterdam brussels vienna zurich "
                   "stockholm oslo helsinki copenhagen athens warsaw prague budapest karachi lahore dhaka kathmandu colombo").split()+list(_ZONE)+
                  ["new york","los angeles","san francisco","las vegas","hong kong","new delhi","sao paulo","mexico city","kuala lumpur","cape town","tel aviv"])


def _time(key):
    m = re.fullmatch(r"(?:.{0,30}?\b(?:time|hour)\b.{0,20}?) in ((?!the\b|a\b|an\b|this\b|my\b|our\b|your\b)[a-z .'-]{3,30}?)(?: time)?(?: compared to .+)?",key)
    if m and re.match(r"(?:what|which|tell|give|show|i want|i need|mention|check|do you know|the|current|exact|time|hey|find)",key) and not re.search(r"\b(?:first|last|next|many|long|best|time to|times|when it|if it|train|flight|leave|every)\b",key):
        return f"what time is it in {m[1]}"
    m = re.fullmatch(r"(?:(?:what|tell|give|show)(?:'s| is| me)? )?(?:the )?(?:current |exact )?("+_NAMED+r")(?: standard| daylight)? time(?: now)?|time ("+_NAMED+r")(?: \w\w)?",key)
    if m:
        place = m[1] or m[2]
        return f"what time is it in {_ZONE.get(place,place)}"
    if re.fullmatch(r"(?:tell me |give me |do you know |let me know |show me |check )?(?:what(?:'s| is)? |which )?(?:the )?(?:current |exact |right )?time(?: (?:is it|it is|is|of (?:the )?day))*(?: today| now| right now| currently)*",key):
        return "what time is it"
    if re.fullmatch(r"(?:tell me |give me |do you know |let me know |show me |what's |what is |what )*(?:the |today's |todays |current )*(?:date|today's date|day)(?: is| it| of)*(?: today)?(?: is it)?(?: today| now)?|(?:what's |what is )today",key):
        return "what's the date"
    m = re.fullmatch(r"(?:what|which) (?:is the )?(?:day|weekday)(?: of the week)? (?:is |on |falls on )*(?:on )?(?:the )?(.{3,30}?)(?: on)?",key) or re.fullmatch(r"(?:show me |tell me )?(?:what|which) day (?:the )?(.{3,30}?) (?:is on|is|falls on)",key) or re.fullmatch(r"(?:the )?(.{3,30}?) is on (?:what|which) day(?: of the week)?",key)
    if m:
        return f"what day is {m[1]}"
    return None


def _sound(key):
    what = r"(?:the |my )?(?:sound|volume|speakers?|speaker volume|audio|music|noise|volume (?:on|of) (?:the |my )?speakers?|sound (?:on|of) (?:the |my )?speakers?|it)"
    m = re.fullmatch(r"(?:set|change|turn|increase|raise|decrease|lower|reduce|put|bring)(?: up| down)? "+what+r"(?: up| down)? (?:to|at) (.+?)(?: ?%| percent)?",key)
    if m:
        level = {"max":"max","maximum":"max","full":"max","the max":"max","very soft":"15","very low":"15","low":"20","soft":"20","half":"half","minimum":"5","the lowest":"5"}.get(m[1],m[1])
        return f"set the volume to {level}"
    if re.fullmatch(r"(?:increase|raise|turn up|bring up|pump up|boost)(?: up)? "+what+r"(?: (?:a (?:bit|little)|by one|level))*|(?:make|turn) "+what+r" (?:a (?:bit|little) )?(?:louder|higher)|(?:louder|more volume)|turn "+what+r" (?:right )?up(?: a (?:bit|little))?|i want volume on my speakers",key):
        return "volume up"
    if re.fullmatch(r"(?:decrease|lower|reduce|turn down|bring down|cut down)(?: down)?(?: all)? "+what+r"(?: (?:a (?:bit|little)|by one|level))*|turn "+what+r" (?:right )?down(?: a (?:bit|little))?|(?:make|turn) "+what+r" (?:a (?:bit|little) )?(?:quieter|lower|softer)|(?:quieter|less volume)|turn down volume",key):
        return "volume down"
    m = re.fullmatch(r"(?:i (?:would like|want|need) to )?(?:mute|silence|cut off|turn off|shut off|set)(?: the| my| mute| silent)*(?: (?:sound|speakers?|noise|audio|mode))?(?: on (?:the |my )?speakers?)?(?: for (.+)| until (.+))?|(?:go )?silent(?: mode)?(?: for (.+)| until (.+))?|i (?:don't|dont|do not) want (?:any )?sound",key)
    if m and re.search(r"mute|silen|sound|speaker|noise|audio",key):
        length, until = m[1] or m[3], m[2] or m[4]
        if length:
            return f"mute for {length}" if take_duration(length)[0] else None
        return f"mute until {until}" if until else "mute"
    if re.fullmatch(r"(?:speak|talk)(?: up| louder| loudly| as loud(?:ly)? as you can)(?: a (?:bit|little))?",key):
        return "speak louder"
    if re.fullmatch(r"(?:speak|talk)(?: a (?:bit|little))?(?: more)? (?:softly|quietly|softer|quieter)",key):
        return "speak softer"
    if re.fullmatch(r"(?:set )?(?:no|stop|pause|turn off|hold) (?:the |all |my )?notifications(?: (?:for (.+)|until .+))?",key):
        m = re.search(r" for (.+)",key)
        return f"be quiet for {m[1]}" if m else None
    return None


def _music(key):
    m = re.fullmatch(r"skip (?:the next )?(two|three|four|five|\d) (?:songs|tracks)",key)
    if m:
        return f"next track {m[1]} times"
    if re.fullmatch(r"(?:play |start |go to |skip to |put on |make )?(?:the )?next (?:podcast )?(?:episode|song|track)(?: (?:in|of) (?:the |a |this |my )?(?:podcast|playlist|album|list))?(?: to play)?|music change|change (?:the )?(?:song|music)",key):
        return "next track"
    if re.fullmatch(r"(?:play |start |go (?:back )?to |i want to see |put on )?(?:the )?(?:previous|last) (?:podcast )?(?:episode|song|track)|go back to the (?:podcast|song|one) before",key):
        return "previous track"
    if re.fullmatch(r"(?:identify|find me|find|tell me|what's|what is|name)(?: me)?(?: the)?(?: name of)?(?: this| that| the| current)*(?: name of)? (?:song|track)(?: (?:currently )?(?:playing|is this|called))?|(?:who(?:'s| is)|tell me|what's the name of)(?: the)? (?:singer|artist|band)(?: (?:of|that sings|who sings|on) (?:this|that|the) (?:song|track))?|who (?:sings|is singing|made|plays) (?:this|that)(?: song| track)?|what's this playing",key):
        return "what song is this"
    if re.fullmatch(r"(?:turn on|switch on|start|activate|run|put on)(?: the)? radio(?: programme| station)?",key):
        return "play live radio"
    m = re.fullmatch(r"(?:tune (?:in|into|in to)|turn (?:on|to))(?: the)? (?:radio (?:to |station )?)?(.+?)(?: (?:radio|station|channel|fm))*",key)
    if m and re.search(r"\b(?:tune|radio|station|fm)\b",key):
        return f"play {m[1]} radio"
    m = re.fullmatch(r"(?:i(?:'d| would)? (?:like|love|want|wanna)(?: to)?|let me|let's|let us|i feel like)(?: (?:listen(?:ing)?(?: to)?|hear(?:ing)?))(?: to)?(?: some| a)? (.+)",key)
    if m and not re.search(r"\b(?:news|joke|story|weather|email|message|notes?|list|you|your|voice|it|about|reminders?|podcasts? before|that artist|quotes?|proverbs?|these|wrote|happened|items|before)\b",m[1]):
        return f"play {m[1]}"
    m = re.fullmatch(r"(?:find|search for|look for|locate|select|get)(?: me)?(?: some)? (.+?),? and play(?: it| them)?|(?:start playing|begin playing|shuffle and play|find and play)(?: some| my)? (.+)|play (?:song|any (?:music|songs?) by|anything by|all (?:the )?songs (?:by|from)) (.+?)(?: and i'll be happy)?",key)
    if m and (m[1] or m[2] or m[3]) not in ("music","playlist","the playlist","a playlist","number"):
        return f"play {m[1] or m[2] or m[3]}"
    return None


def _facts(key):
    m = re.fullmatch(r"(?:what(?:'s| is)? |tell me |give me |do you know |i want )*(?:the |a )?(?:exact |correct )?(?:definition|meaning) (?:of|for) (?:the word |the term |an? )?([\w'-]+)|(?:tell me )?what (?:an? |the word )?([\w'-]+) means|(?:please )?define(?: the word| an?)? ([\w'-]+)",key)
    if m and not re.search(r"\b(?:this|that|it|word|life)$",key):
        return f"define {m[1] or m[2] or m[3]}"
    m = re.fullmatch(r"how (?:to|do i|do you|would you|can i) spell(?: out)?(?: the word)? ([\w'-]+)|(?:tell me )?the spelling of ([\w'-]+)",key)
    if m:
        return f"how do you spell {m[1] or m[2]}"
    m = re.fullmatch(r"(?:what(?:'s| is) |solve |calculate |work out |add up |add |tell me )*(?:this |the )?(?:equation |sum )?(.+(?: plus | minus | times | divided by | multiplied by |[-+*/]).+)",key)
    if m and not re.search(r"\b(?:equals?|gmt|list|calendar|remind)\b",key):
        return f"what is {m[1]}"
    money = r"((?:(?:american|canadian|australian|us|british|united states|indian|japanese|mexican|swiss|hong kong|new zealand) )?(?:dollars?|euros?|pounds?(?: sterling)?|yen|rupees?|pesos?|francs?|yuan|won|usd|eur|gbp|inr|jpy|cad|aud|chf|cny))"
    m = (re.fullmatch(r"(?:.*\bexchange(?: rates?)?\b.*?|currency )(?:for|of|from|between|to|on)?(?: the| one)? ?"+money+r" (?:and|to|vs|versus|in|into|against)(?: the| one)? "+money,key) or
         re.fullmatch(r"(?:how much is |what is |what's |convert )?(?:one |1 |an? |the )?"+money+r"(?: worth)? (?:in|to|into)(?: the)? "+money+r"(?: today)?",key))
    if m:
        return f"convert 1 {_money(m[1])} to {_money(m[2])}"
    m = re.fullmatch(r"how many "+money+r" (?:to|for|in|is|are in)(?: an?| one| the)? "+money,key) or re.fullmatch(r"what(?:'s| is) the "+money+r" equivalent of (?:one |an? |the )?"+money,key)
    if m:
        return f"convert 1 {_money(m[2])} to {_money(m[1])}"
    if re.fullmatch(r"(?:tell|say|give|do you know|i need|find|got|know|do you have)?(?: me| us)?(?: an?| some| any| random| another| one more)*(?: (?:good|funny|silly|random|short|quick|new))* ?jokes?(?: (?:that .+|to tell .+))?|(?:tell|say)(?: me)? (?:something|things?) (?:funny|that .*laugh)|tell funny things|make me laugh|what's a silly joke you know",key):
        return "tell me a joke"
    return None


_LEAD = r"(?:(?:please |can you |could you |hey )*(?:tell me|show me|show|give me|get me|get|read me|read|bring up|pull up|check|find me|find|let me hear|let me know|update me on|catch me up on|fill me in on|i want|i need|i'd like|do you have|are there|is there|any|what are|what is|what's|what about) )?"
_FILL = r"(?:(?:me|some|any|a|all|about|the|today's|this morning's|current|latest|most recent|recent|breaking|top|trending|main|big|hot|daily|important|world|morning|evening|new|live) )*"


def _news(key):
    if re.search(r"\b(?:write|post|email|letter|sensor|software|driver|windows|app|computer|laptop|feed|subscribe|stop|good news|bad news|fake news)\b",key):
        return None
    if re.fullmatch(_LEAD+_FILL+r"(?:news(?: stories| topics| updates?)?|headlines?|current affairs|world events)(?: (?:today|tonight|now|right now|please|updates?|of the (?:day|hour|week)|(?:of|from) (?:today|this (?:morning|week))|(?:in|around) the world|is it))*",key) or \
       re.fullmatch(r"what(?:'s| is|s) (?:going on|happening|new)(?: today| right now| now)* (?:in|around) the world(?: today| right now| now)*",key):
        return "what's the news"
    m = re.fullmatch(_LEAD+_FILL+r"(?:news(?: stories)?|headlines?|updates?|stories|reports?) (?:on|about|regarding|concerning|from) (?:the )?(.{2,60}?)(?: (?:today|now|right now|please))*",key)
    if m and not re.search(r"\b(?:me|my|you|your|it|this|that|him|her|them)\b",m[1]):
        return f"news about {m[1]}"
    return None


def _near(key):
    """Traffic, and what happens around here."""
    if re.search(r"\btraffic\b",key) and re.match(r"(?:how|what|is|are|any|check|show|tell|give|look|update|current|see|find)\b",key) and not re.search(r"\b(?:lights?|cones?|site|website|web|air|ticket|law|police|rules?|yesterday|human|drugs?|internet|network|cause[sd]?|mean|stuck|measured|controlled|made)\b",key):
        return "how's the traffic"
    when = r"(?: (?:today|tonight|tomorrow|now|right now|this week|this weekend|on (?:friday|saturday|sunday)))"
    evening = r" (?:tonight|this weekend)"
    m = re.fullmatch(r"(?:"+_LEAD+r"|search for |list )(?:(?:the|any|some|an?|upcoming|latest|local|current|interesting|cultural|live|fun|free|cool|good) )*(?:events?|concerts?|festivals?|shows|gigs|activities|things to do)(?: (?:are |that are )?(?:happening|going on|coming up|on))?"+when+r"? (?:in|around|near|at) (?:the )?([a-z][a-z .'-]{2,30}?)(?: area)?"+when+r"?",key) or \
        re.fullmatch(r"what (?:events|concerts) are (?:happening|going on|on) in ((?!the|my|this|here)[a-z][a-z .'-]{2,30}?)"+when+r"?",key) or \
        re.fullmatch(r"what(?:'s| is) (?:happening|going on|on) in ((?!the|my|this|here)[a-z][a-z .'-]{2,30}?)"+evening,key)  # Without the evening, it is a question about the news.
    if m:
        return "events near me" if re.fullmatch(r"(?:me|here|my (?:area|city|town|neighbou?rhood)|town|city|neighbou?rhood|area)",m[1]) else f"events in {m[1]}"
    return None


def _money(name):
    return {"american dollar":"us dollar","american dollars":"us dollars","united states dollar":"us dollar","pound sterling":"pound","pounds sterling":"pounds","mexican peso":"peso","indian rupee":"rupee","indian rupees":"rupees","japanese yen":"yen","swiss franc":"franc"}.get(name,name)


def _post(key):
    if not re.search(r"\b(?:e-?mails?|inbox|gmail)\b",key) or not re.match(_ASK+"|new|unread|all",key) or _TWO.search(key) or re.search(r"\b(?:did you|when you|send|write|reply|address|delete|account|password|phishing|spam|subject|alphabetical|notify|let me know when)\b",key):
        return None
    m = re.search(r"\b(?:from|of|has|did) (?!my (?:inbox|contacts)|the last|work today|today|this|i\b|any|new\b|come\b|unread)((?:my )?[a-z]+(?: (?!sen[dt]\b|e-?mail|sent|in\b|today|yet|on\b|about|come|has\b)[a-z]+)?)(?= (?:in|today|yet|on|sent|sen[dt]|e-?mail)|$|'s)",key)
    return f"read emails from {m[1]}" if m else "check my email"


def _remind(key):
    if re.fullmatch(r"how many (?:pending |open |active )?reminders (?:do i have|are there|are set)(?: pending| left| set| today)*",key):
        return "list my reminders"
    if re.fullmatch(r"(?:do i have|are there|what are|show me|tell me|give me|read|list|what)(?: any| all| my| the)*(?: active| current| upcoming)? reminders?(?: (?:do i have|are set|set|for .+|today|tomorrow|this week|i have))*|(?:tell|give) me (?:the )?(?:details of )?(?:my )?next reminder",key):
        return "list my reminders"
    if re.fullmatch(r"(?:give|show|read|tell)(?: me)? (?:my |the )?to-? ?do list(?: for (?:today|tomorrow|this week))?",key):
        return "what's on my to do list"
    m = re.fullmatch(r"(?:(?:i need|don't let me forget,? i need|set|put|create|make|add|schedule|give me|leave)(?: up)?)(?: me)? ?(?:an? |the |another )?(?:new )?(?:reminder|notification) (?:to |for |that |about |of )?(.+)|(?:don't|do not) let me forget (?:to |about )?(.+)|(?:notify|alert) me (?:about |of |to |that )?((?!if\b|when\b|unless\b|\w+ (?:\w+ )?before\b).+)|(.*\b(?:mon|tues|wednes|thurs|fri|satur|sun)day at .+?) remind me (?:to |about |of )?(.+)",key)
    if m:
        what = m[1] or m[2] or m[3] or f"{m[5]} {m[4]}"
        if re.match(r"(?:\d|noon\b|midnight\b)|(?:"+"|".join(NUMBERS[1:13])+r")(?::\d\d)?(?: [ap]m| o'?clock|$)",what):
            return "remind me at "+what
        return "remind me to "+what if not re.match(r"(?:my|the|an?|that|in|at|on|every|tomorrow|today|when|january|february|march|april|may|june|july|august|september|october|november|december|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",what) else "remind me about "+what
    return None


# (what people say, what Pilot knows it as). The whole sentence has to match.
_EVERYDAY = tuple((re.compile(said),known) for said, known in (
    (r"(?:it's|that's|this is|you're|the (?:music|sound|volume) is) (?:way |much |a bit |a little )?too loud|(?:turn|bring) (?:the )?(?:radio|music|podcast|song|sound|volume|it) down(?: a (?:bit|little|notch))?|not so loud","volume down"),
    (r"i can(?:'t|not|not even| barely| hardly) hear (?:you|it|this|that|the (?:music|sound|radio|podcast))|(?:it's|that's|you're|the (?:music|sound|volume) is) (?:way |much |a bit |a little )?too quiet|(?:turn|bring) (?:the )?(?:radio|music|podcast|song|sound|volume|it) up(?: a (?:bit|little|notch))?","volume up"),
    (r"skip (?:this|that|it|the song|the track)(?: one| song| track)?|i don't like this (?:song|track|one)|next (?:one|song|track)","next track"),
    (r"(?:show|give)(?: me)? (?:the|my) desktop|hide (?:all (?:the |my )?windows|everything)","show desktop"),
    (r"(?:reopen|bring back|open again|restore) (?:the |my |that )?(?:last |closed )?tab(?: (?:that )?i (?:just )?closed)?(?: again)?","reopen tab"),
    (r"what (?:do|did) (?:i|we) (?:need|have|want) to (?:buy|get)(?: (?:at|from) the (?:shop|store|supermarket|market))?","what's on my shopping list"),
    (r"what year (?:is it|are we in)|which year is it","what's today's date"),
    (r"(?:start )?record(?:ing)? (?:my|the|this) screen","record my screen"),
    (r"full volume|(?:set |turn )?(?:the )?volume (?:to |up to )?(?:the )?(?:max|maximum|full)|volume all the way up","set volume to 100"),
    (r"(?:put|set) (?:it|the sound|the volume) (?:on|to) mute","mute"),
    (r"(?:increase|raise|turn up) (?:the )?brightness (?:a (?:bit|little)|slightly)","raise the brightness"),
    (r"(?:decrease|reduce|lower|turn down) (?:the )?brightness (?:a (?:bit|little)|slightly)","lower the brightness"),
    (r"(?:maximi[sz]e|enlarge) (?:this|the|my)(?: window)?","maximize window"),
    (r"what(?:'s| are| is) (?:my |the )?(?:tasks?|to-?dos?)(?: (?:for )?(?:today|now))?|what (?:do|should) i (?:have|need) to do(?: today)?","what's on my to do list"),
    (r"where(?:'s| is| are) (?:my |the )?downloads(?: folder)?|where did (?:my|the) downloads? go","open the downloads folder"),
    (r"(?:play|put on) (?:something nice|some music|some songs|a song)","play music"),
    (r"(?:go|take me|switch) to (?:the|my) desktop","show desktop"),
    (r"(?:show|open)(?: me)? my files","open file explorer"),
    (r"what(?:'s| is) on tomorrow","what's on my calendar tomorrow"),
    (r"scroll (?:down|further down) (?:a (?:bit|little)|more|further)","scroll down"),
    (r"scroll (?:up|further up) (?:a (?:bit|little)|more|further)","scroll up"),
    (r"paste (?:it|this|that)(?: (?:here|in here|in there|there))?","paste"),
    (r"sing (?:me |us )?something(?: nice)?","sing a song"),
    (r"(?:tell me|how(?:'s| is)|what(?:'s| is)|give me) my day(?: (?:looking|look|like|looking like))?(?: today)?","brief me"),
    (r"(?:is|how(?:'s| is)) (?:my |the )?battery(?: (?:ok|okay|low|doing|full))?","battery status"),
    (r"did i miss (?:any|a|some) reminders?|what (?:are|were) my reminders","list my reminders"),
    (r"(?:play|put on) (?:something|some music|music) (?:for|to help me|while i|to) (?:stud(?:y|ying)|focus(?:ing)?|concentrat(?:e|ing)|read(?:ing)?|homework)","play study music"),
    (r"(?:play|put on) (?:something|some music|music) (?:for|to help me|to) (?:sleep(?:ing)?|fall asleep|bed(?:time)?)","play sleep music"),
    (r"(?:make|turn) (?:the |my )?(?:screen|display|monitor) (?:less bright|down|dimmer)|(?:the |my )?(?:screen|display|monitor) is (?:way |much |a bit )?too bright|too bright","lower the brightness"),
    (r"(?:the |my )?(?:screen|display|monitor) is (?:way |much |a bit )?too (?:dark|dim)|make (?:the |my )?(?:screen|display|monitor) less dark","increase the brightness"),
    (r"(?:my |the |this )?(?:laptop|computer|pc) is (?:so |very |really |too |running |being )*(?:slow|sluggish|laggy)(?: today)?|what(?:'s| is) (?:using|eating|taking)(?: up)? (?:all )?(?:my|the) (?:memory|ram|cpu|processor)","why is my computer slow"),
    (r"how much (?:space|room|storage) (?:is|do i have|have i got) (?:left|free)(?: on (?:my|the|this) (?:computer|laptop|pc|disk|drive))?|(?:is|am i running) (?:my (?:disk|drive|computer) (?:almost )?full|out of space)","how much disk space is left"),
    (r"(?:is|are) (?:my |the |our )?(?:wi-?fi|internet|connection|network) (?:working|ok|okay|down|on|slow|connected)(?: today)?|am i (?:online|connected)(?: to the internet)?|(?:my |the )?(?:wi-?fi|internet) is (?:slow|not working)","check my internet connection"),
    (r"(?:take|get|grab) (?:a |me a )?(?:picture|photo|shot|snapshot) of (?:my|the|this) (?:screen|desktop|display)|(?:capture|snap) (?:my|the|this) screen","take a screenshot"),
    (r"(?:can you )?be quiet for a (?:while|bit|moment)|(?:leave me alone|don't (?:disturb|bother) me) for a (?:while|bit)|give me some quiet|go away|leave me alone","be quiet for 30 minutes"),
    (r"(?:fix|correct|check) (?:the |my )?(?:spelling|grammar|typos|mistakes)(?: here| in this| in here)?","fix the spelling of this"),
    (r"(?:say|repeat) (?:that|it) (?:again )?(?:slower|more slowly)|slow down when you (?:talk|speak)|you(?:'re| are) (?:talking|speaking) too fast","speak slower")))


def _everyday(key):
    for said, known in _EVERYDAY:
        if said.fullmatch(key):
            return known
    m = re.fullmatch(r"(?:we're|we are|i'm|i am|we've run|i've run|we ran|i ran) (?:almost |nearly )?out of (?!here|time|breath|office|town|money|ideas?|control|battery|space|memory|luck|patience|the|my|order)([a-z][a-z ]{1,24})",key)
    if m:
        return f"add {m[1]} to my shopping list"
    m = re.fullmatch(r"(?:put|move|snap) (.{2,25}?) (?:on|to) the (left|right)(?: side)?,? and (?:put |move |snap )?(.{2,25}?) (?:on|to) the (left|right)(?: side)?",key)
    if m and m[2]!=m[4]:
        return f"put {m[1]} on the {m[2]}, put {m[3]} on the {m[4]}"
    m = re.fullmatch(r"(?:calculate |what(?:'s| is) )?(\d+(?:\.\d+)?) into (\d+(?:\.\d+)?)",key)  # In India, "into" means times.
    if m:
        return f"{m[1]} times {m[2]}"
    m = re.fullmatch(r"(?:the |what's the |live |latest )*((?:cricket|football|ipl|match|game) scores?|gold (?:price|rate)|silver (?:price|rate)|petrol (?:price|rate))(?: today| now)?",key)
    if m:
        return "search google for "+m[1]
    m = re.fullmatch(r"(?:did|have) (?:i|we) (?:add|added|put) (?!too\b|enough\b|on\b|it\b|that\b|this\b|him\b|her\b|them\b|you\b|my\b|in\b)([a-z]+(?: [a-z]+)??)(?: (?:to|on) (?:the|my) (?:shopping )?list)?(?: already| yet)?",key)
    if m:
        return f"is {m[1]} on my shopping list"
    m = re.fullmatch(r"(?:turn )?(bluetooth|wi-?fi|airplane mode|night light) (on|off)",key)
    if m:
        return f"turn {m[2]} {m[1]}"
    m = re.fullmatch(r"open (chrome|edge|firefox|my browser|the browser) and (?:go to|open) ([a-z][a-z.]{1,30})",key)
    if m:
        return f"open {m[2]}"
    m = re.fullmatch(r"i (?:need|have|want) to focus for (.+)",key)
    if m:
        return "focus for "+m[1].replace("half an hour","30 minutes")
    m = re.fullmatch(r"(?:tell|let) me (?:know )?when it(?:'s| is) (\d{1,2}(?::\d\d)?(?: ?[ap]m)?|noon)",key)
    if m:
        return "set an alarm for "+m[1]
    m = re.fullmatch(r"(?:find|show)(?: me)? (?:a |some |any )?(?:good |nice |cheap )+([a-z ]{3,30}?)(?: place)?(?: (?:nearby|around here|close by))?",key)
    if m and re.search(r"\b(?:pizza|burger|coffee|tea|sushi|indian|chinese|italian|thai|mexican|restaurants?|cafes?|bars?|hotels?|food|breakfast|lunch|dinner|ice cream|bakery|gym|dentist|doctor)$",m[1]):
        return f"find {m[1]} near me"
    m = re.fullmatch(r"(?:add|put) (.{2,60}?) (?:to|on) (?:the|my) list",key)
    if m:
        return f"add {m[1]} to my shopping list"
    m = re.fullmatch(r"(?:cross|take|scratch|strike) (?:the )?(.{2,40}?) off (?:the|my) list",key)
    if m:
        return f"remove {m[1]} from my shopping list"
    m = re.fullmatch(r"(?:what|how much) (?:did i|have i) (?:spend|spent)(?: so far)? (today|this week|this month)",key)
    if m:
        return "how much did i spend "+m[1]
    m = re.fullmatch(r"i (?:just |already )?(?:had|got|ate|bought) (?:a |an |some |my )?([a-z][a-z ]{1,30}?) for ((?:\d[\d,.]*|[$€£₹]\d[\d,.]*) ?(?:rupees|dollars|euros|pounds|bucks)?)(?: today)?",key)
    if m and re.search(r"[$€£₹]|[a-z]",m[2]):
        return f"i spent {m[2]} on {m[1]}"
    m = re.fullmatch(r"(?:what(?:'s| is)|how (?:much|tall) is|convert) (\d) (?:foot|feet|ft) (\d{1,2})(?: (?:inches|inch|in))? (?:in|to) (cm|centimeters|centimetres|meters|metres)",key)
    if m and int(m[2])<12:
        return f"convert {int(m[1])*12+int(m[2])} inches to {m[3]}"
    return None


def plainer(text):
    """Other sentences that could mean the same, the likeliest first."""
    said = spoken(text)
    key = said.lower()
    if not key or len(key.split())>22:
        return []
    note = re.fullmatch(r"(?:make|take|write|leave) (?:me )?a note(?: (?:that|to|saying|of))? (?!about\b|for\b|on\b|of\b|in\b)(.{3,150})|note down (?:that )?(.{3,150})",said,re.I)
    if note:
        return ["take a note: "+(note[1] or note[2])]
    found = [f(key) for f in (_everyday,_alarm,_remind,_calendar,_lists,_time,_sound,_music,_facts,_post,_weather,_news,_near)]
    return [x for x in dict.fromkeys([said,*filter(None,found)]) if x.lower()!=text.lower().strip(" .!?,")]