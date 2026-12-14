"""Minimal journal format taken as INPUT. This kit does not build a ledger."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

class Verdict(str, Enum):
    COMPLETED_SKIP = "completed_skip"      # already recorded completed
    PENDING = "pending"                    # not yet started
    LANDED = "landed"                      # in-flight, probe confirms effect landed
    NOT_LANDED = "not_landed"              # in-flight, probe confirms effect absent
    UNKNOWN_NO_LOOKUP = "unknown_no_lookup"  # in-flight, cannot be checked

# action derived deterministically from verdict
ACTION_FOR = {
    Verdict.COMPLETED_SKIP: "skip",
    Verdict.PENDING: "pending",
    Verdict.LANDED: "skip",
    Verdict.NOT_LANDED: "retry",
    Verdict.UNKNOWN_NO_LOOKUP: "escalate",
}

@dataclass(frozen=True)
class Step:
    step_id: str
    effect_key: str = ""          # key the receiver can be probed by; "" = no lookup
    status: str = "pending"       # completed | in_flight | pending
    probe_available: bool = False # does a receiver/idempotency lookup exist for this step?
    probe_authoritative: bool = False # is a NEGATIVE probe definitive for this step type? (see reconciler)

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict): raise ValueError("step must be an object")
        sid = d.get("step_id")
        if not sid or not isinstance(sid, str): raise ValueError("step requires step_id")
        status = d.get("status", "pending")
        if status not in ("completed","in_flight","pending"): raise ValueError(f"bad status {status!r}")
        return cls(step_id=sid, effect_key=str(d.get("effect_key","")), status=status,
                   probe_available=bool(d.get("probe_available", False)),
                   probe_authoritative=bool(d.get("probe_authoritative", False)))

@dataclass(frozen=True)
class Journal:
    run_id: str
    steps: tuple[Step, ...]
    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict): raise ValueError("journal must be an object")
        run_id = d.get("run_id")
        if not run_id: raise ValueError("journal requires run_id")
        steps = tuple(Step.from_dict(s) for s in d.get("steps", []))
        ids = [s.step_id for s in steps]
        if len(ids) != len(set(ids)): raise ValueError("duplicate step_id")
        inflight = [s for s in steps if s.status=="in_flight"]
        if len(inflight) > 1: raise ValueError("at most one in-flight step is supported")
        return cls(run_id=str(run_id), steps=steps)
    def in_flight(self):
        for s in self.steps:
            if s.status=="in_flight": return s
        return None

@dataclass(frozen=True)
class StepDecision:
    step_id: str
    verdict: str
    action: str   # skip | retry | escalate | pending
    reason: str

@dataclass(frozen=True)
class ResumePlan:
    run_id: str
    decisions: tuple[StepDecision, ...]
    def actions(self): return {d.step_id: d.action for d in self.decisions}
    def escalations(self): return [d.step_id for d in self.decisions if d.action=="escalate"]
    def retries(self): return [d.step_id for d in self.decisions if d.action=="retry"]
    def to_dict(self):
        return {"run_id": self.run_id,
                "decisions":[{"step_id":d.step_id,"verdict":d.verdict,"action":d.action,"reason":d.reason} for d in self.decisions],
                "escalations": self.escalations(), "retries": self.retries(),
                "safe_to_resume": not self.escalations()}
