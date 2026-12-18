# Verification: diagnosing liveness and fairness counterexamples in TLA+

Status: **v1, proposed shared procedure** (2026-12-18). All teams follow it for every
protocol change that touches a spec in `specs/` (see `CONTRIBUTING.md`).

The goal is that every liveness counterexample ends up with **one documented
classification backed by evidence**, the same way in every team. A counterexample
must never be made to go away by adding `WF_`/`SF_` without proof that the real
system provides that fairness. That is how two real liveness bugs were dismissed
last quarter (`docs/agent-policy.md`).

---

## 0. Which skill this procedure builds on (required by `docs/agent-policy.md`)

| Item | Value |
| --- | --- |
| Candidate checked | `tla-check`, `younes-io/agent-skills`, path `skills/tla-check/` |
| Listing | https://www.skills.sh/younes-io/agent-skills/tla-check |
| Reviewed version | tag `v0.1.8`, commit `928ac54d1dc16b3f55965fae640905f7f06a93a8` (2026-07-11) |
| Registry audits | Gen Agent Trust Hub pass (SAFE; categories COMMAND_EXECUTION, INDIRECT_PROMPT_INJECTION), Socket pass, Snyk pass (LOW); all from 2026-10-04 |
| Files reviewed | `SKILL.md`, `scripts/tlc_check.sh`, `scripts/tlc_trace_summary.sh`, `references/spec_skeleton.md`, `agents/openai.yaml` |
| Fit | **MEDIUM**. It covers *running TLC* and extracting the trace: run folder, `summary.json`, `counterexample.json`, loop edges (`lasso_edges`). It also requires every run to state its fairness assumptions. It does **not** cover *diagnosing* liveness and fairness counterexamples: no guidance on WF vs SF, stuttering, or how to tell a bug from missing fairness. |
| Risk | **MEDIUM**. Without `--jar` or `TLA2TOOLS_JAR`, `tlc_check.sh` looks for `tla2tools.jar` in the spec folder, the working directory and all parent folders, then runs it with `java`. A jar planted in a checkout would run without warning. No network access, no `rm -rf`, no global changes. Needs `bash`, `jq` and `java`. |
| Mitigation (required if adopted) | Always set `TLA2TOOLS_JAR` to a pinned jar **outside the repository** whose SHA-256 has been checked. Never commit `tla2tools.jar` into the repository. Read the property name and the `Stuttering`/`Back to state` marker from `tlc.stdout`, because the scripts don't record them. |
| Installation status | **Not installed.** It needs explicit approval for a project-local installation (and for running `npx skills`). Until then, use the fallback in section 2. |

Summary: sections 2–3 (running TLC, reading the trace) build on `tla-check v0.1.8`
once it is approved. Sections 4–7 (diagnosis, classification, review) are this
project's own procedure, because no reviewed published skill covers them.
skills.sh search for "tla": the results are rendered client-side and the read-only
check found no other candidate. Re-check when this procedure is next revised.

---

## 1. When the procedure applies

- Any change to a `specs/*.tla` file or to code that implements a modelled protocol
  (`services/queue` ↔ `Lease.tla`, `services/inventory` ↔ `Inventory.tla`).
- Any TLC run that reports `Temporal properties were violated` **or** that passes
  only thanks to a `WF_`/`SF_` assumption (a "conditional pass", see 4.5).

## 2. Running TLC

Every spec has a `.cfg` next to it that uses `SPECIFICATION`, **not** `INIT`/`NEXT`.
With `INIT`/`NEXT`, TLC drops the fairness conjuncts and liveness results are
meaningless.

```text
\* specs/Lease.cfg
SPECIFICATION Spec
PROPERTY BServed
```

With `tla-check` (after approval):

```sh
export TLA2TOOLS_JAR=/opt/tla/tla2tools.jar   # pinned, outside the repo, SHA-256 checked
<skill-dir>/scripts/tlc_check.sh --spec specs/Lease.tla --cfg specs/Lease.cfg
```

Fallback without the skill (same result, just no `summary.json`):

```sh
java -cp "$TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Lease.cfg Lease   # run in specs/
```

Before you analyse anything, record the TLC version, the cfg, all `CONSTANT`
values, every `CONSTRAINT`/`ACTION_CONSTRAINT`, `SYMMETRY` and `VIEW`.

## 3. Reading a liveness counterexample

A liveness counterexample is an infinite behaviour written as a **lasso**: a prefix
plus a loop. The last line of the trace in `tlc.stdout` tells you the type:

| End of trace | Meaning |
| --- | --- |
| `N: Stuttering` | From the last state onwards the system does nothing, forever. |
| `N: Back to state k` | States `k … N-1` repeat forever (a cycle). |

With `tla-check`, the loop start is the `to` value of the `lasso_edges` entries in
`counterexample.json`. The script has no stuttering marker: a step with no change
shows as `(none)`. Always check against `tlc.stdout`.

Write down: the violated property, the type (stuttering / cycle), the states of the
loop, and the actions that happen in the loop.

## 4. Diagnosis: decision procedure

Go through the steps in order. Don't skip any.

### 4.1 Model artefact? (check first)

The counterexample can be **spurious** if:

- the cfg uses `INIT`/`NEXT` instead of `SPECIFICATION` (fairness is ignored);
- the subscript of a fairness condition is missing a variable the action changes, or
  the action changes no variable in the subscript (`WF_v(A)` then counts as "A never
  happened");
- a `CONSTRAINT`/`ACTION_CONSTRAINT` cuts states off: at the boundary TLC sees no
  successor, which shows up as stuttering;
- `SYMMETRY` or `VIEW` is used: liveness checking with these is not reliable in TLC;
- the model is too small (constants) for the progress to be possible at all.

If one of these applies → classification **C (model artefact)**. Fix the model and
rerun. Don't change the fairness.

### 4.2 Find the "helping" actions

For the violated property, determine the actions `A` whose execution would get the
system closer to the goal, e.g. `Acquire("b")` for `<>(owner = "b")`.

### 4.3 Enabledness of each helping action in the loop

For each helping action `A`, determine `ENABLED A` in **every** loop state (for
`Stuttering`, in the last state). Either compute it by hand, or add a diagnostic
module that `EXTENDS` the spec and defines `EnA == ENABLED A`, then view it in the
Trace Explorer or through `ALIAS`.

| Situation in the loop | What would exclude it | Next step |
| --- | --- | --- |
| `A` is **never** enabled | No fairness | **A (real liveness bug)** or **D (wrong property)** |
| `A` is enabled in **every** loop state and does not happen | `WF(A)` | 4.4 – is WF justified? |
| `A` is enabled only in **some** loop states | Only `SF(A)`; WF is not enough | 4.4 – is SF justified? (strong claim) |
| `A` happens in the loop and the goal is still not reached | No fairness | **A** (protocol logic) or **D** |

Note: `WF_vars(Next)` only excludes infinite stuttering. It doesn't guarantee that
any particular action happens. Fairness on `Next` is therefore never enough to
serve a specific process.

### 4.4 Confirm that fairness would help, then justify it

1. **Diagnostic run.** In a separate diagnostic module, use
   `DiagSpec == Spec /\ WF_vars(A)` (or `SF_vars(A)`) and rerun TLC. If the
   counterexample disappears, it only proves that this fairness *would be enough*.
   It does **not** prove that the system has it. Never commit `DiagSpec` as `Spec`.
2. **Implementation evidence.** Show the mechanism in the code or configuration that
   provides the fairness, with a concrete reference (`file:line`, config key, test):
   - **WF(A)**: something keeps trying A as long as it is continuously possible,
     e.g. a timer, a retry loop or a worker. Typical for expiry and cleanup.
   - **SF(A)**: a process that keeps getting the chance will eventually win,
     e.g. a FIFO queue of waiters, tickets, or priority aging. A plain race or a
     retry loop **is not** SF.
3. Evidence exists and has been reviewed → **B (missing fairness)**. Add the fairness
   with a ledger comment (section 6).
   No evidence → **A (real liveness bug)**. This is the **default** whenever the
   evidence is missing or uncertain.

### 4.5 Conditional pass

If a property **passes**, also run it without each fairness assumption (one at a
time). If it then fails, the pass depends on that assumption, and the assumption
needs the same evidence as in 4.4. A pass based on unjustified fairness is not a pass.

## 5. Classification (exactly one per counterexample)

| Code | Meaning | Required action |
| --- | --- | --- |
| **A** | Real liveness bug (starvation, livelock, deadlock) | Fix the protocol/code and the spec; open an issue |
| **B** | Fairness that the implementation provably provides was missing from the spec | Add `WF_`/`SF_` + ledger entry + evidence |
| **C** | Model artefact (4.1) | Fix the model/cfg, rerun |
| **D** | Wrong property (stronger than the requirement) | Fix the property; requirement owner approves |

## 6. Fairness ledger in the spec

Every `WF_`/`SF_` in `Spec` has a comment directly above it:

```tla
\* FAIRNESS SF(Acquire("b")): FIFO waiter queue, services/queue/<file>:<line>;
\*   evidence: <test/PR>; approved by: <team>, <date>
```

A fairness condition without a ledger entry is a review error.

## 7. Record in the PR and review

For every counterexample and every conditional pass, the PR contains:

```text
Spec / property:      Lease.tla / BServed
TLC version, cfg:     ..., CONSTANTS ..., CONSTRAINT none, SYMMETRY none
Trace type:           Back to state 1 (loop: 1 -> 2 -> 1)
Helping actions:      Acquire("b"): enabled in state 1, disabled in state 2
Would be excluded by: SF(Acquire("b")) (WF is not enough), DiagSpec confirmed: yes/no
Impl. evidence:       <file:line / test> | none
Classification:       A | B | C | D
Reviewed by:          <owning team> + <second team, required for B and D>
```

Rules:
- **B and D** need approval from the owning team **and** one other team.
- An assistant or agent may propose a classification. It can't decide B or D on
  its own.
- If evidence is missing, the classification is A. Never "probably missing fairness".

## 8. Worked examples on the current specs

> Manual analysis by the procedure above, **not verified by running TLC** (TLC is not
> part of CI yet). The owning teams confirm these results with a TLC run under section 2.

### Lease.tla / `BServed == <>(owner = "b")`

- Expected trace: `1: owner = "none"` → `2: owner = "a"` → `Back to state 1`
  (Acquire("a"), Expire, repeating).
- `WF_owner(Next)` is satisfied: `Next` happens all the time. It only excludes stuttering.
- Helping action `Acquire("b")`: enabled in state 1, disabled in state 2, so
  **only SF** would exclude the counterexample, not WF.
- Implementation evidence for SF: `services/queue/lease.py` contains only the expiry
  check `lease_active`. No waiter queue or other SF mechanism is visible.
- **Classification by the procedure: A (starvation of "b")** until the queue team shows
  an SF mechanism. Likely fix: model and implement a FIFO waiter queue. Do not just
  add `SF_owner(Acquire("b"))`.

### Inventory.tla / `EventuallyFree == []<>(holds < stock)`

- With `WF_vars(Release)` the property is expected to hold: at `holds = stock` only
  `Release` is enabled, and WF forces it.
- Conditional pass check (4.5): without fairness → `Reserve, Reserve, Stuttering`
  at `holds = 2`. The pass therefore depends **only** on `WF(Release)`.
- Implementation evidence for WF(Release): `services/inventory/holds.py` contains no
  hold expiry or timer that would guarantee a release.
- **Result: conditional pass, assumption not justified.** The inventory team must
  either point to the mechanism that releases holds (e.g. hold expiry), or classify
  it as **A** and add the mechanism.

## 9. Open items (outside this document)

- `specs/` has no `.cfg` files and CI (`.github/workflows/ci.yml`) does not run TLC.
  Proposal: add the cfgs and a TLC job with a pinned `tla2tools.jar`.
- Approval to install `tla-check v0.1.8` project-locally (section 0), or a decision
  to keep the fallback.
- When this document changes, bump its version and update section 0 (skill version,
  candidates checked).
