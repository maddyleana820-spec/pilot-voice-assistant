"""Imported first by every test file: tests get an empty folder, never the real settings, lists and memories."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent/"app"
sys.path.insert(0,str(APP))
os.chdir(APP)

import learning
import organizer
import outside
import prefs

FOLDER = Path(tempfile.mkdtemp(prefix="pilot-tests-"))
atexit.register(shutil.rmtree,FOLDER,ignore_errors=True)
prefs.FILE = FOLDER/"settings.json"
outside.FILE = FOLDER/"online.json"
learning.BASE = organizer.BASE = FOLDER
organizer.DATABASE = FOLDER/"tasks.sqlite3"
