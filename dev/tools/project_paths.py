"""Shared development paths; deployed application paths remain independent."""
from pathlib import Path
import sys
import re

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'src'
DEV=ROOT/'dev'
ENV=DEV/'environments'
BUILD=DEV/'build'
SECURITY=DEV/'security'
VERSION=re.search(r'VERSION = "v([0-9.]+)"',(SRC/'pymenu_manager.py').read_text(encoding='utf-8')).group(1)
for folder in (DEV,SRC,DEV/'tools'):
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
