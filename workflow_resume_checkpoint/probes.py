"""Receiver probes: the ONLY source of truth about an in-flight effect."""
from __future__ import annotations
class ReceiverRegistry:
    """Maps effect_key -> True (landed) / False (absent). Absent key = no record."""
    def __init__(self, landed: dict | None = None):
        self._landed = dict(landed or {})
    @classmethod
    def from_dict(cls, d): return cls({str(k): bool(v) for k,v in dict(d).items()})
    def probe(self, effect_key: str):
        """Return True/False if the receiver has a record, else None."""
        if not effect_key: return None
        return self._landed.get(effect_key)
