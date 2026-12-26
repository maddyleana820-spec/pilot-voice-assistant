from natural import Natural, PRESETS
from soft import Soft, VOICES, GENDER as SOFT_GENDER, installed
import cosy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT/"voices.json").read_text())

GENDER = {**SOFT_GENDER,"Cosy":"female","Cosmo":"male"}
ALIASES = {"cozy":"Cosy","cosyvoice":"Cosy","cosie":"Cosy","cosey":"Cosy","cosmos":"Cosmo","loona":"Luna","lunar":"Luna","una":"Luna","soft":"Luna","softer":"Luna","gentle":"Luna","natural":"Luna","human":"Luna","nicer":"Luna","ivey":"Ivy","ema":"Emma","jorge":"George","lilly":"Lily","zoey":"Zoe","ava":"Eva","meah":"Mia","aimee":"Amy", "aimie":"Amy", "jenni":"Jenny", "kristen":"Kristin",
           "christine":"Kristin", "corey":"Cori", "cory":"Cori", "clare":"Claire", "clear":"Claire",
           "allen":"Alan", "allan":"Alan", "jo":"Joe"}
NAMES = {n.lower():n for n in [*VOICES,*cosy.VOICES,*PRESETS,*CATALOG]} | ALIASES


def command(text):
    key = re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()
    key = re.sub(r"^(?:please |can you |could you )", "", key).removesuffix(" please")
    if key in ("list voices", "change voice", "change your voice", "voice options",
               "what voices do you have", "show voices", "voice menu", "list all voices"):
        return "list", ""
    if key in ("current voice", "what voice are you using"):
        return "current", ""
    if key in ("next voice", "previous voice"):
        return "cycle", key.split()[0]
    if key in ("list female voices", "list male voices"):
        return "list", key.split()[1]
    match = re.fullmatch(r"(preview|try|use|switch to|change (?:your )?voice to|set (?:your )?voice to) "
                         r"(?:(?:a|the) )?(?:voice )?([a-z]+)(?: voice)?",key)
    if match:
        action, name = match.groups()
        target = NAMES.get(name, {"female":"Luna","male":"Leo","default":"Luna"}.get(name))
        if target:
            return ("preview" if action in ("preview", "try") else "use"), target
        if "voice" in key or action == "preview":
            return "list", ""
    return None


class Voices:
    def __init__(self, folder, loader):
        folder = Path(folder)
        self.folder = folder
        self.loader = loader
        self.preference = folder/"selected.txt"
        self.available = [name for name, info in CATALOG.items()
                          if all(self.valid(p, size) for p,size in info["files"].items())]
        model = folder/"supertonic-3"
        if (model/"onnx"/"vocoder.onnx").is_file():
            self.available = [name for name,code in PRESETS.items()
                              if (model/"voice_styles"/(code+".json")).is_file()] + self.available
        if installed(folder/"kokoro"):
            self.available = [*VOICES,*self.available]
        if cosy.available(folder):
            self.available += cosy.VOICES
        try:
            saved = self.preference.read_text().strip()
        except (OSError, UnicodeError):
            saved = "Luna"
        for name in dict.fromkeys([saved,"Luna","Nova","Amy",*self.available]):
            if name in self.available:
                try:
                    self.voice = self.load(name)
                    self.name = name
                    return
                except Exception:
                    self.available.remove(name)
        raise RuntimeError("No usable voices. Run Setup.cmd again.")

    def valid(self, path, size):
        try:
            return (self.folder/Path(path).name).stat().st_size == size
        except OSError:
            return False

    def load(self, name):
        if name in cosy.VOICES:
            return cosy.Cosy(Soft(self.folder/"kokoro",cosy.VOICES[name]),name)
        if name in VOICES:
            return Soft(self.folder/"kokoro",name)
        if name in PRESETS:
            return Natural(self.folder/"supertonic-3",name)
        return self.loader(str(self.folder/(CATALOG[name]["id"]+".onnx")))

    def foreign(self, language):
        """A voice that speaks this language like a native, or None."""
        from stories import SPOKEN
        if not installed(self.folder/"kokoro"):
            return None
        lang, she, he = SPOKEN[language]
        return Soft(self.folder/"kokoro",he if GENDER.get(self.name)=="male" else she,lang)

    def respond(self, request):
        action, target = request
        if action == "list":
            groups = []
            for gender in ([target] if target else ["female","male"]):
                names = [n for n in self.available if GENDER.get(n)==gender or (n in PRESETS and gender=="female") or (n in CATALOG and CATALOG[n]["gender"]==gender)]
                groups.append(gender.title()+" voices. "+(", ".join(names) or "None installed")+".")
            return self.voice, " ".join(groups)+f" Say preview {self.name}, or switch to a name."
        if action == "current":
            return self.voice, f"I'm using {self.name}."
        if action == "cycle":
            index = self.available.index(self.name)+(1 if target=="next" else -1)
            target = self.available[index % len(self.available)]
        if target not in self.available:
            target = {"Luna":"Nova","Leo":"Ryan"}.get(target,target)
        if target in cosy.VOICES and target not in self.available:
            return self.voice, cosy.addons.missing("cosyvoice")
        if target not in self.available:
            return self.voice, f"{target} isn't installed. Run setup again."
        try:
            voice = self.voice if target == self.name else self.load(target)
        except Exception:
            return self.voice, "I couldn't load that voice. Run setup again."
        if action == "preview":
            return voice, f"Hi, I'm {target}. How does this sound? Say use {target} to keep this voice."
        try:
            tmp = self.preference.with_suffix(".tmp")
            tmp.write_text(target)
            tmp.replace(self.preference)
        except OSError:
            return self.voice, "I couldn't save that choice. I'm keeping my previous voice."
        self.name, self.voice = target, voice
        return voice, f"I'll use {target} from now on."
