"""CLI: demo + check. Stdlib only, no network."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .journal import load_journal
from .probes import ReceiverRegistry
from .reconciler import reconcile
from .evals import run_evals, report_json

ROOT = Path(__file__).resolve().parent.parent

def cmd_demo(_args):
    journal = load_journal((ROOT/"examples"/"sample_journal.json").read_text())
    receivers = ReceiverRegistry.from_dict(json.loads((ROOT/"examples"/"sample_receivers.json").read_text()))
    plan = reconcile(journal, receivers)
    print(f"run {plan.run_id}: safe_to_resume={plan.to_dict()['safe_to_resume']}")
    for d in plan.decisions: print(f"  {d.step_id}: {d.verdict} -> {d.action} ({d.reason})")
    # second sample: the unknown case
    journal2 = load_journal((ROOT/"examples"/"sample_journal_unknown.json").read_text())
    plan2 = reconcile(journal2, receivers)
    print(f"run {plan2.run_id}: safe_to_resume={plan2.to_dict()['safe_to_resume']}")
    for d in plan2.decisions: print(f"  {d.step_id}: {d.verdict} -> {d.action} ({d.reason})")
    return 0

def cmd_check(_args):
    report = run_evals()
    (ROOT/"eval_report.json").write_text(report_json())
    print(f"evals: {report['passed']}/{report['total']} passed")
    s=report["sweep"]
    print(f"crash sweep: {s['scenario_count']} scenarios, double_fires={s['double_fires']}, unknowns={s['unknowns']}, unknowns_escalated={s['unknowns_escalated']}, unknowns_guessed={s['unknowns_guessed']}")
    return 0 if report["all_passed"] else 1

def main(argv=None):
    p=argparse.ArgumentParser(prog="workflow_resume_checkpoint")
    sub=p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo"); sub.add_parser("check")
    # also: reconcile a journal file against a receivers file
    r=sub.add_parser("reconcile"); r.add_argument("journal"); r.add_argument("receivers")
    args=p.parse_args(argv)
    if args.cmd=="demo": return cmd_demo(args)
    if args.cmd=="check": return cmd_check(args)
    journal=load_journal(Path(args.journal).read_text())
    receivers=ReceiverRegistry.from_dict(json.loads(Path(args.receivers).read_text()))
    print(json.dumps(reconcile(journal, receivers).to_dict(), indent=2, sort_keys=True))
    return 0

if __name__=="__main__": sys.exit(main())
