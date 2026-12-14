"""Golden evals: named cases + the crash-point sweep. Deterministic, no timestamps."""
from __future__ import annotations
import json
from .models import Journal, Step
from .probes import ReceiverRegistry
from .reconciler import reconcile
from .sweep import run_sweep

def _case(name, steps, landed, expect):
    plan = reconcile(Journal(run_id=name, steps=tuple(steps)), ReceiverRegistry(landed))
    got={d.step_id:(d.verdict,d.action) for d in plan.decisions}
    passed = all(got[k]==v for k,v in expect.items())
    return {"name":name,"passed":passed,"got":{k:list(v) for k,v in sorted(got.items())}}

def run_evals():
    S=Step
    cases=[
        _case("landed_skips", [S("a", "e-a","in_flight",True)], {"e-a":True}, {"a":("landed","skip")}),
        _case("not_landed_retries", [S("a","e-a","in_flight",True,True)], {"e-a":False}, {"a":("not_landed","retry")}),
        _case("negative_non_authoritative_escalates", [S("a","e-a","in_flight",True,False)], {"e-a":False}, {"a":("unknown_no_lookup","escalate")}),
        _case("negative_default_not_authoritative_escalates", [S("a","e-a","in_flight",True)], {"e-a":False}, {"a":("unknown_no_lookup","escalate")}),
        _case("no_probe_escalates", [S("a","e-a","in_flight",False)], {"e-a":True}, {"a":("unknown_no_lookup","escalate")}),
        _case("no_effect_key_escalates", [S("a","","in_flight",True)], {}, {"a":("unknown_no_lookup","escalate")}),
        _case("probe_no_record_escalates", [S("a","e-a","in_flight",True)], {}, {"a":("unknown_no_lookup","escalate")}),
        _case("completed_skipped_pending_untouched",
              [S("a","e-a","completed",True), S("b","e-b","pending",True)], {"e-a":True},
              {"a":("completed_skip","skip"),"b":("pending","pending")}),
        _case("mixed_resume",
              [S("a","e-a","completed",True), S("b","e-b","in_flight",True,True), S("c","e-c","pending",True)],
              {"e-a":True,"e-b":False},
              {"a":("completed_skip","skip"),"b":("not_landed","retry"),"c":("pending","pending")}),
    ]
    sweep=run_sweep()
    sweep_pass = (sweep["double_fires"]==0 and sweep["unknowns_guessed"]==0
                  and sweep["unknowns"]>0 and sweep["unknowns_escalated"]==sweep["unknowns"])
    cases.append({"name":"crash_point_sweep","passed":sweep_pass,
                  "scenario_count":sweep["scenario_count"],"double_fires":sweep["double_fires"],
                  "unknowns":sweep["unknowns"],"unknowns_escalated":sweep["unknowns_escalated"],
                  "unknowns_guessed":sweep["unknowns_guessed"]})
    return {"kit":"workflow-resume-checkpoint-kit","cases":cases,
            "passed": sum(1 for c in cases if c["passed"]), "total": len(cases),
            "sweep":{k:sweep[k] for k in ("step_count","scenario_count","double_fires","unknowns","unknowns_escalated","unknown_escalation_rate","unknowns_guessed")},
            "all_passed": all(c["passed"] for c in cases)}

def report_json():
    return json.dumps(run_evals(), indent=2, sort_keys=True)+"\n"
