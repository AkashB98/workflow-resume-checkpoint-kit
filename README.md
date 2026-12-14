# workflow-resume-checkpoint-kit

**A long agent workflow crashes mid-run. On resume, completed steps are easy — skip them. The hard part is the one step that was in flight when the crash hit: its effect may have landed, or may not, and the journal cannot tell you. This kit reconciles exactly that step. It never double-fires; unknowns are surfaced, not guessed; and it never auto-retries an unknown step.**

Stdlib-only Python. No dependencies, no network, no API keys. All sample data is synthetic.

> Honest claims, stated everywhere in this repo: **never double-fires; unknowns surfaced, not guessed; never auto-retries an unknown step.** This kit does **not** claim exactly-once delivery — exactly-once over an unreliable boundary is not a claim a resume helper gets to make. What it guarantees is narrower and checkable: a step is only retried when an *authoritative* receiver probe definitively confirms its effect is absent, and only skipped when a probe confirms it landed. A probe that merely says "not found" is not proof of absence — see the design note below.

## The failure mode

```
step A  ██████████ recorded completed
step B  █████ sent ──── 💥 crash ──── journal never recorded B
step C  ░░░ not started
```

On resume, B is ambiguous — the *"sent but not recorded"* window:

- Retry B blindly and, if B actually landed, you have **double-fired** it (charged twice, emailed twice, posted twice).
- Skip B blindly and, if B never landed, the workflow silently loses an effect.
- There is no third option inside the journal. The answer, if one exists, lives at the **receiver** — the payment provider, mailbox, or API that either did or did not process B's effect.

## Verdicts for the in-flight step

| Verdict | Meaning | Resume action |
|---|---|---|
| `landed` | **receiver probe** — a lookup at the system that received the effect — confirms the effect landed | `skip` |
| `not_landed` | An **authoritative / definitive** probe for this step type confirms the effect is absent | `retry` (safe) |
| `unknown_no_lookup` | No **idempotency / receiver lookup** — a way to ask the receiver "did you already process this, under this key?" — exists for this step, the probe has no record for its key, **or the probe says "not found" but is not authoritative for this step type** | `escalate` to a human — **never guess, never auto-retry** |

A positive probe ("yes, it landed") is existence proof, so `landed` needs no authority flag. A negative probe is different: "not found" can mean *absent*, or it can mean *the receiver is still processing and has not recorded it yet*. Only a step type whose lookup is defined as definitive — e.g. a synchronous commit log where a missing record really does mean it never committed — may declare `probe_authoritative: true` and earn a `not_landed` verdict. Every other negative is an unknown.

Completed steps get `completed_skip → skip` and not-yet-started steps stay `pending`. At most one step may be `in_flight` in a journal; a journal claiming two is rejected, because two ambiguous windows is a different (harder) problem this kit does not pretend to solve.

## Input: a minimal journal (this kit is not a ledger)

The kit takes a journal as **input** in a deliberately minimal format — it does not build, store, or manage one:

```json
{
  "run_id": "demo-run-1",
  "steps": [
    {"step_id": "fetch-context", "effect_key": "effect-fetch-context",
     "status": "completed", "probe_available": true},
    {"step_id": "charge-card", "effect_key": "effect-charge-card",
     "status": "in_flight", "probe_available": true, "probe_authoritative": true},
    {"step_id": "send-receipt", "effect_key": "effect-send-receipt",
     "status": "pending", "probe_available": true}
  ]
}
```

`effect_key` is the key the receiver can be probed by; `probe_available` says whether such a lookup exists at all for that step; `probe_authoritative` (default `false`) says whether a *negative* answer from that lookup is definitive for this step type — leave it off unless it truly is, because it is the only field that can unlock an automatic retry. Receivers are supplied as a plain mapping of `effect_key → true/false` (landed / absent) — in a real deployment that mapping is one lookup call per in-flight step, made by your code, not this kit.

For the full append-only ledger / event-sourced run store this format is a thin slice of, see the sibling **agent-fleet-control-kit** — this kit intentionally does not rebuild it.

## Run it

```bash
python3 -m workflow_resume_checkpoint demo     # two sample resumes (landed, then unknown)
python3 -m workflow_resume_checkpoint check    # golden evals -> eval_report.json (exit 0 = pass)
python3 -m workflow_resume_checkpoint reconcile examples/sample_journal.json examples/sample_receivers.json
python3 -m unittest discover -s tests -v
```

Demo outcome: in `demo-run-1` the in-flight `charge-card` step probes as landed, so it is skipped — no double charge. In `demo-run-2` the in-flight step has no lookup at all, so the plan escalates it and reports `safe_to_resume=false`, even though a receiver record happens to exist in the sample data: without a lookup *for that step*, the reconciler will not use it.

## Headline golden eval: the crash-point sweep

A 5-step workflow is crashed at **every** possible point, crossed with probe availability:

- **6 step boundaries** (before step 1, between each pair, after the last step) — no step in flight
- **5 "sent but not recorded" points** (one per step) — that step in flight, and its effect *did* land: the worst case for a naive retry
- **× probe available yes / no** → **22 scenarios**

Assertions over the whole matrix, pinned in `eval_report.json`:

| Assertion | Result |
|---|---|
| Double-fires across the whole matrix | **0** |
| Unknowns escalated | **5 / 5 — 100%** |
| Unknowns resolved by guessing (retried or skipped) | **0** |

The 5 unknowns are exactly the 5 sent-but-not-recorded points with no probe: with no way to check, every one escalates instead of risking a second fire. With a probe, every sent point resolves to `landed → skip`.

## What this proves

- **Resume safety is a per-step verdict, not a workflow flag.** One ambiguous step blocks safe auto-resume; the rest of the plan (skips, the pending order) is still computed and shown.
- **A probe you cannot make is information, not an inconvenience.** `unknown_no_lookup` is a first-class outcome with its own action (`escalate`), not a fallback retry.
- **A probe that says "not found" is also information — about the probe, not just the effect.** Unless that probe is authoritative for the step type, the step stays unknown and is never auto-retried.
- **The guarantee is testable.** The crash-point sweep is exhaustive over crash position for its workflow size, so "never double-fires" is an enumerated claim about the matrix, not a slogan.

## vs. neighbouring kits

- **agent-fleet-control-kit** — owns the ledger: append-only event log, idempotent commands, fleet control. This kit consumes a minimal journal and owns only the reconcile decision for the in-flight step. Duplicate *commands* are fleet-control's problem; an effect whose *outcome is unknown* is this kit's.
- **async-tool-lifecycle-eval-kit** — scores how strategies handle async tool results that arrive late, twice, out of order, orphaned, or never. Checked for this README: it does **not** treat "pending at crash" as a lifecycle state — it has no crash, no journal, and no resume; a never-arriving result is scored as a wrong answer there, whereas here an unresolvable in-flight step is escalated, not scored or retried. Different boundary: arrival anomalies *within* a live run vs. reconciliation *after* the run has died.

## Design notes

- **Cross-check history.** The terminal Claude consult rated this candidate AGREE-WITH-CUTS, rank #2, in reconcile-only form (no ledger — adopted). The workspace Claude leg returned a split verdict — DISAGREE as a standalone repo — with one honesty point that was adopted in full and tightened the design: *a receiver probe saying "not found" does not prove the effect didn't land, because the receiver may still be processing it.* Hence `probe_authoritative`: `not_landed` (and therefore any automatic retry) is only reachable on a definitive negative; a merely-negative or non-authoritative probe classifies as `unknown_no_lookup` and escalates. The golden evals pin both sides — `not_landed_retries` (authoritative) and `negative_non_authoritative_escalates` / `negative_default_not_authoritative_escalates` (not authoritative / field omitted).
- **Default is the safe side.** `probe_authoritative` defaults to `false`, so a journal that says nothing about authority can never auto-retry an in-flight step on a negative probe.

## Honest limits

- One in-flight step only; concurrent in-flight steps need per-step locking/ordering this kit does not model.
- The probe is trusted only where it earns it. A positive record is taken at face value; a negative is taken as definitive only when the step declares `probe_authoritative: true` — and if that declaration is wrong for a step type (its receiver *is* eventually consistent), a retry could still double-fire. Declaring authority is a claim about the receiver, and this kit cannot verify it for you.
- Receivers are an in-memory mapping in the sample code; wiring a real lookup (and deciding its timeout — a timed-out probe is an `unknown`, not a `not_landed`) is the caller's job.
- No exactly-once claim, no journal/ledger, no workflow engine, no retries are executed — the output is a *plan* (`skip` / `retry` / `escalate` / `pending` per step); acting on it stays with the caller, and an `escalate` should stay escalated until a human decides.

## Context

Long-running, resumable agent execution is becoming a shipped product surface — e.g. OpenAI's GPT-6.3 "Astra" Persistent mode (Dec 12, 2026) markets agents that keep working across sessions. Persistence makes the crash-resume window above a routine event, not an edge case.

## POC framing

This is a proof of concept for one decision — *what may safely happen to the in-flight step on resume* — not a production workflow engine. Its value is the verdict discipline and the exhaustive crash-point sweep that pins it, so a refactor can't quietly turn an unknown into a retry.

## License

MIT — see `LICENSE`.
