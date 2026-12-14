"""Load the minimal journal JSON (input only)."""
from __future__ import annotations
import json
from .models import Journal
def load_journal(text: str) -> Journal:
    return Journal.from_dict(json.loads(text))
