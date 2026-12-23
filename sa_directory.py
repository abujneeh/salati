"""Offline Saudi place index. Data and attribution are in sa_data/."""
from functools import lru_cache
import json
from pathlib import Path
import re

@lru_cache(maxsize=1)
def data():
    return json.loads(Path(__file__).with_name("sa_data").joinpath("directory.json").read_bytes())

def clean(text):
    return re.sub(r"^(?:(?:محافظة|محافظه|مدينة|مدينه|مركز)\s+)+","",text.strip())

