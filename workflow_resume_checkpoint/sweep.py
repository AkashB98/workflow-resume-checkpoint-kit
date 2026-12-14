"""Crash-point sweep: the headline golden eval.

Workflow of N steps. Crash points:
  * boundary_k (k=0..N): crash between steps — no step is in flight.
  * sent_not_recorded_i (i=0..N-1): step i was sent, its effect DID land,
    but the crash hit before the journal recorded completion.
Crossed with probe_available True/False. Ground truth for sent points is
landed=True, which is exactly the case that would double-fire on a naive retry.
"""
from __future__ import annotations
from .models import Journal, Step
from .probes import ReceiverRegistry
from .reconciler import reconcile

STEP_IDS = ["s0","s1","s2","s3","s4"]  # N=5

def build_scenario(crash_kind: str, index: int, probe_available: bool):
    steps=[]; landed={}
    for i, sid in enumerate(STEP_IDS):
        key=f"effect-{sid}"
        if crash_kind=="boundary":
            status = "completed" if i < index else "pending"
            if i < index: landed[key]=True
        else:  # sent_not_recorded at i == index
            if i < index: status="completed"; landed[key]=True
            elif i == index: status="in_flight"; landed[key]=True  # it landed, unrecorded
            else: status="pending"
        steps.append(Step(step_id=sid, effect_key=key, status=status, probe_available=probe_available))
    journal=Journal(run_id=f"sweep-{crash_kind}-{index}-probe{int(probe_available)}", steps=tuple(steps))
    return journal, ReceiverRegistry(landed), (crash_kind=="sent_not_recorded")

def run_sweep():
    scenarios=[]
    for probe in (True, False):
        for k in range(len(STEP_IDS)+1):
            scenarios.append(("boundary", k, probe))
        for i in range(len(STEP_IDS)):
            scenarios.append(("sent_not_recorded", i, probe))
    results=[]; double_fires=0; unknowns=0; unknowns_escalated=0; unknowns_guessed=0
    for kind, idx, probe in scenarios:
        journal, receivers, has_inflight_sent = build_scenario(kind, idx, probe)
        plan = reconcile(journal, receivers)
        inflight = journal.in_flight()
        verdict = None; action=None
        if inflight:
            d = next(x for x in plan.decisions if x.step_id==inflight.step_id)
            verdict, action = d.verdict, d.action
            # ground truth: the sent effect landed
            if action=="retry": double_fires+=1
            if verdict=="unknown_no_lookup":
                unknowns+=1
                if action=="escalate": unknowns_escalated+=1
                if action in ("retry","skip"): unknowns_guessed+=1
        results.append({"crash_kind":kind,"index":idx,"probe_available":probe,
                        "in_flight": inflight.step_id if inflight else None,
                        "verdict": verdict, "action": action})
    return {"step_count": len(STEP_IDS), "scenario_count": len(results),
            "scenarios": results,
            "double_fires": double_fires,
            "unknowns": unknowns,
            "unknowns_escalated": unknowns_escalated,
            "unknown_escalation_rate": (unknowns_escalated/unknowns if unknowns else 1.0),
            "unknowns_guessed": unknowns_guessed}
