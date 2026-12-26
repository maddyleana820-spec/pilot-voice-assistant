"""Shuffle, repeat, start over and jump in whatever music or video is playing."""
import json
import logging
import os
from pathlib import Path
import re
import subprocess

import everyday
from sound import SESSION

# A fixed script. The only things put into it are a word from _ACTIONS and a whole number.
_SCRIPT = SESSION+r'''
$t=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionTimelineProperties,Windows.Media.Control,ContentType=WindowsRuntime]
$r=[Windows.Media.MediaPlaybackAutoRepeatMode,Windows.Media,ContentType=WindowsRuntime]
if(!$s){'{}';exit}
$i=$s.GetPlaybackInfo();$l=$s.GetTimelineProperties();$at=$l.Position
if([string]$i.PlaybackStatus -eq 'Playing'){$at=$at+([DateTimeOffset]::Now-$l.LastUpdatedTime)}
$ok=$null
switch('ACTION'){
'stop'{if([string]$i.PlaybackStatus -ne 'Playing'){'{}';exit};$ok=Wait-Op ($s.TryPauseAsync()) ([bool])}
'shuffle'{$ok=Wait-Op ($s.TryChangeShuffleActiveAsync($true)) ([bool])}
'unshuffle'{$ok=Wait-Op ($s.TryChangeShuffleActiveAsync($false)) ([bool])}
'repeat'{$ok=Wait-Op ($s.TryChangeAutoRepeatModeAsync($r::Track)) ([bool])}
'repeat_all'{$ok=Wait-Op ($s.TryChangeAutoRepeatModeAsync($r::List)) ([bool])}
'unrepeat'{$ok=Wait-Op ($s.TryChangeAutoRepeatModeAsync($r::None)) ([bool])}
'restart'{$ok=Wait-Op ($s.TryChangePlaybackPositionAsync($l.StartTime.Ticks)) ([bool])}
'jump'{$to=[Math]::Min([Math]::Max($at.Ticks+SECONDS*10000000,$l.StartTime.Ticks),$l.EndTime.Ticks);$ok=Wait-Op ($s.TryChangePlaybackPositionAsync($to)) ([bool])}
}
@{ok=$ok;at=[int]$at.TotalSeconds;end=[int]$l.EndTime.TotalSeconds}|ConvertTo-Json -Compress
'''
_ACTIONS = {"stop":"Okay.","shuffle":"Shuffling.","unshuffle":"Shuffle is off.","repeat":"I'll keep this one on repeat.","repeat_all":"I'll repeat the whole list.",
            "unrepeat":"Repeat is off.","restart":"From the top.","jump":"","left":""}


def _control(action, seconds=0):
    if action not in _ACTIONS:
        raise ValueError(action)
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    script = _SCRIPT.replace("ACTION",action).replace("SECONDS",str(int(seconds)))
    result = subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",script],
                            capture_output=True,stdin=subprocess.DEVNULL,timeout=12,creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(result.stdout.decode("utf-8-sig"))


def _length(seconds):
    minutes, rest = divmod(max(0,seconds),60)
    parts = [f"{minutes} minute{'s' if minutes!=1 else ''}"]*bool(minutes)+[f"{rest} second{'s' if rest!=1 else ''}"]*bool(rest or not minutes)
    return " and ".join(parts)


def do_player(action, seconds=0):
    try:
        info = _control(action,seconds)
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        logging.warning("Player control failed (%s)",type(error).__name__)
        return "I couldn't reach the player."
    if not info:
        return "Nothing seems to be playing."
    if action=="left":
        return f"{_length(info['end']-info['at'])} left.".capitalize() if info["end"]>info["at"] else "This player doesn't say how long it is."
    if not info.get("ok"):
        what = {"stop":"stop it","shuffle":"shuffle","unshuffle":"change shuffle","restart":"start over","jump":"jump"}.get(action,"change repeat")
        return f"This player doesn't let me {what}."
    return _ACTIONS[action] or f"{'Forward' if seconds>0 else 'Back'} {_length(abs(seconds))}."


# Requests ------------------------------------------------------------------------------

_IT = r"(?:the |this |that |my )?(?:song|track|music|video|songs|playlist|tune|album|podcast|episode|movie|film|it|this|that)"
_PLAIN = (("stop",r"(?:stop|turn off|switch off|shut off|kill|halt|cut)(?: playing)? (?:the |this |my |that )?(?:music|songs?|track|tune)|(?:music|song) (?:off|stop)|no more music"),
          ("unshuffle",r"(?:turn (?:off )?(?:the )?shuffl(?:e|ing)(?: off)?|stop shuffling|no shuffle|shuffle off|disable shuffle|don't shuffle)(?: "+_IT+")?"),
          ("shuffle",r"(?:turn (?:on )?(?:the )?shuffle(?: on)?|shuffle|shuffle on|enable shuffle|mix up|put (?:on )?shuffle(?: on)?)(?: "+_IT+r")?|(?:put|play) "+_IT+r" (?:on|in) (?:shuffle|random order|a random order)"),
          ("unrepeat",r"(?:turn off (?:the )?(?:repeat|loop)|(?:turn (?:the )?)?(?:repeat|loop) off|stop (?:repeating|looping)|no repeat|don't repeat|disable repeat)(?: "+_IT+")?"),
          ("repeat_all",r"(?:repeat|loop) (?:the |my |this )?(?:whole |entire )?(?:playlist|album|list|queue)|repeat (?:all|everything)|repeat all songs"),
          ("repeat",r"(?:keep )?(?:repeat(?:ing)?|loop(?:ing)?) (?:the |this |that )?(?:current )?(?:song|track|video|tune)|(?:put|play|keep) "+_IT+r" (?:on|in) (?:repeat|loop|a loop)|(?:turn on (?:the )?|enable )(?:repeat|loop)|(?:repeat|loop) (?:on|one)|play (?:this|that) (?:song )?(?:over and over|again and again)(?: again)?"),
          ("restart",r"(?:start|play|restart|begin) "+_IT+r"(?: over(?: again)?| again| from the (?:beginning|start|top))|restart (?:the |this |that )?(?:song|track|video|music|podcast|episode)|(?:go )?back to the (?:beginning|start) of (?:the |this |that )?(?:song|track|video|episode)"),
          ("left",r"how (?:much|long)(?: time)? (?:of |is )?(?:this |the )?(?:song|video|track|episode|podcast|movie|film)?(?: is)?(?: left| remaining)(?: (?:in|of|on) (?:the |this )?(?:song|video|track|episode|podcast|movie|film))?|how much longer is (?:the |this )?(?:song|video|track|episode|podcast|movie|film)"))


def request(key):
    """(name, details) for one of these requests, or None."""
    for action, pattern in _PLAIN:
        if re.fullmatch(pattern,key):
            if action=="left" and not re.search(r"song|video|track|episode|podcast|movie|film",key):
                return None
            return "player",(action,)
    m = re.fullmatch(r"(?:(?P<on>skip(?: (?:forward|ahead))?|jump (?:forward|ahead)|fast forward|go forward|move forward)|(?P<back>rewind|skip back|jump back|go back|move back)) (?:by |for )?(?P<much>.+ (?:seconds?|minutes?))(?: "+_IT+r"| in "+_IT+")?",key)
    if m:
        seconds = everyday.take_duration(m["much"])[0]
        if seconds and seconds<=7200:
            return "player",("jump",int(seconds) if m["on"] else -int(seconds))
    if re.fullmatch(r"(?:skip (?:ahead|forward)|fast forward|jump ahead)(?: a (?:bit|little))?(?: "+_IT+")?",key):
        return "player",("jump",30)
    if re.fullmatch(r"(?:rewind|jump back|skip back)(?: a (?:bit|little))?(?: "+_IT+")?",key):
        return "player",("jump",-15)
    return None
