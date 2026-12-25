"""Find the user's real folders, including ones moved into OneDrive."""
import ctypes
import os
from pathlib import Path
import uuid

IDS = {"desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
       "documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
       "downloads": "374DE290-123F-4565-9164-39C4925E467B",
       "music": "4BD8D571-6D19-48D3-BE97-422220080E43",
       "pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
       "videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC"}


def known_folder(name):
    if os.name == "nt":
        shell, ole = ctypes.windll.shell32, ctypes.windll.ole32
        ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        guid = ctypes.create_string_buffer(uuid.UUID(IDS[name.lower()]).bytes_le, 16)
        found = ctypes.c_wchar_p()
        try:
            if shell.SHGetKnownFolderPath(guid, 0, None, ctypes.byref(found)) == 0 and found.value:
                return Path(found.value)
        finally:
            ole.CoTaskMemFree(ctypes.cast(found, ctypes.c_void_p))
    return Path.home()/name
