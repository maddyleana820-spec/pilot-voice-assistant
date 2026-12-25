"""Exact Windows volume and the current song, using only built-in Windows features."""
import ctypes as c
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
import uuid

PTR = c.c_void_p


def _guid(text):
    return c.create_string_buffer(uuid.UUID(text).bytes_le, 16)


def _call(obj, slot, *types):
    table = c.cast(obj, c.POINTER(c.POINTER(PTR))).contents
    return c.WINFUNCTYPE(c.c_long, PTR, *types)(table[slot])


def _check(result):
    if result < 0:
        raise OSError("Windows audio is unavailable")


@contextmanager
def _speaker(kind="5CDF2C82-841E-4546-9722-0CF74078229A"):
    """IAudioEndpointVolume, or another part, of the default output device."""
    ole = c.windll.ole32
    started = ole.CoInitializeEx(None, 0) >= 0
    held = []
    try:
        devices, device, volume = PTR(), PTR(), PTR()
        _check(ole.CoCreateInstance(_guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23,
                                    _guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), c.byref(devices)))
        held.append(devices)
        _check(_call(devices, 4, c.c_int, c.c_int, c.POINTER(PTR))(devices, 0, 1, c.byref(device)))
        held.append(device)
        _check(_call(device, 3, PTR, c.c_uint, PTR, c.POINTER(PTR))(
            device, c.cast(_guid(kind), PTR), 23, None, c.byref(volume)))
        held.append(volume)
        yield volume
    finally:
        for obj in reversed(held):
            _call(obj, 2)(obj)
        if started:
            ole.CoUninitialize()


def levels(count=40):
    """How loud the speakers are, from 0 to 1, each time it is asked. Only the level is read, never the sound."""
    level = c.c_float()
    with _speaker("C02216F6-8C67-4B5B-9D00-D008E73E0064") as meter:
        read = _call(meter, 3, c.POINTER(c.c_float))
        for _ in range(count):  # Then the caller starts again, in case the speakers were changed.
            _check(read(meter, c.byref(level)))
            yield level.value


def _read(speaker):
    level = c.c_float()
    _check(_call(speaker, 9, c.POINTER(c.c_float))(speaker, c.byref(level)))
    return round(level.value*100)


def get_volume() -> str:
    """Read the current speaker volume."""
    with _speaker() as speaker:
        muted = c.c_int()
        _check(_call(speaker, 15, c.POINTER(c.c_int))(speaker, c.byref(muted)))
        return f"The volume is {_read(speaker)} percent"+(" and muted." if muted.value else ".")


def set_mute(on):
    """Mute the speakers, or bring the sound back."""
    with _speaker() as speaker:
        _check(_call(speaker, 14, c.c_int, PTR)(speaker, int(on), None))


def set_volume(percent: int, relative: bool = False) -> str:
    """Set the speaker volume from 0 to 100, or change it by an amount."""
    with _speaker() as speaker:
        level = max(0, min(100, percent+(_read(speaker) if relative else 0)))
        _check(_call(speaker, 7, c.c_float, PTR)(speaker, level/100, None))
        if level:
            _check(_call(speaker, 14, c.c_int, PTR)(speaker, 0, None))
    return f"Volume {level} percent."


# A fixed script with no user input. Windows PowerShell can read the same media
# information that appears in the Windows volume flyout.
SESSION = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$as=([WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Wait-Op($op,$type){$t=$as.MakeGenericMethod($type).Invoke($null,@($op));[void]$t.Wait(4000);$t.Result}
$M=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$P=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties,Windows.Media.Control,ContentType=WindowsRuntime]
$s=(Wait-Op ($M::RequestAsync()) $M).GetCurrentSession()
'''
_SCRIPT = SESSION+r'''
if($s){$i=Wait-Op ($s.TryGetMediaPropertiesAsync()) $P
@{title=$i.Title;artist=$i.Artist;status=[string]$s.GetPlaybackInfo().PlaybackStatus}|ConvertTo-Json -Compress}else{'{}'}
'''


def media():
    """{title, artist, status} of the song or video Windows knows about, or {}."""
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
                            capture_output=True, stdin=subprocess.DEVNULL, timeout=9,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(result.stdout.decode("utf-8-sig"))


def now_playing() -> str:
    """Name the song or video that is playing on this PC."""
    try:
        info = media()
    except ValueError:
        return "I couldn't check what's playing."
    if not info.get("title"):
        return "Nothing seems to be playing."
    lead = "This is " if info.get("status") == "Playing" else "Paused on "
    return lead+info["title"][:120]+(" by "+info["artist"][:80] if info.get("artist") else "")+"."
