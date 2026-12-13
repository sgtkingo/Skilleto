# Verification: triaging TLA+ liveness and fairness counterexamples

Status: shared procedure, mandatory for every protocol change (see CONTRIBUTING.md).
Applies to: every spec in `specs/` and every team that owns one.
Version: 1.0 (2026-12-12).

## Why this exists

Each team used to triage liveness counterexamples its own way. The notes
contradicted each other, and two real liveness bugs were closed as "missing
fairness". This document makes one rule binding for every team:

> **"Add fairness" is a claim about the implementation, not a fix to the spec.**
> Add fairness to a spec only when you can point to the mechanism in the code or
> runtime that guarantees it. Without that evidence, the counterexample is a
> protocol bug, or at best an open question. It is never a modelling nit.

## Skill provenance (required by docs/agent-policy.md)

This procedure is **not built on a published skill**. On 2026-12-12 we checked
these skills.sh candidates, and none could be adopted:

| Candidate | Revision checked | Why it was not adopted |
| --- | --- | --- |
| `younes-io/agent-skills` → `skills/tla-check` | commit `928ac54d1dc16b3f55965fae640905f7f06a93a8` (2026-07-11) | Partial fit. It is a generic TLC runner with honesty rules, such as "state fairness assumptions for liveness", and it can summarize lassos. It has **no decision procedure** for telling missing fairness apart from a real bug, and that is the exact failure we had. It also needs bash, Java and jq. Its two shell scripts (~19 KB) were not reviewed verbatim, so the security risk is still **UNKNOWN**. Registry audits on 2026-10-04 (Gen Agent Trust Hub, Socket, Snyk) all passed, but an audit does not replace a review. |
| `younes-io/agent-skills` → `tlaplus-workbench` | same repository HEAD | Stale listing: the skill no longer exists in the repository. |
| `melodic-software/claude-code-plugins` → `tla-specification` | not resolved | The listing describes a general TLA+ language skill, not counterexample triage. Its files could not be reviewed because the repository tree was too large to fetch. The registry audits disagree with each other: one says the skill has no files, another says 1 of 1 files is flagged. |

Revisit this choice when a reviewed, versioned skill covers liveness and
fairness triage. If one is adopted, record its name and pinned version here.

## When to run this procedure

Run it for every protocol change, in the same pull request as the spec change,
whenever any of these is true:

1. TLC reports `Temporal properties were violated`.
2. The change **adds, strengthens or moves** a `WF_`/`SF_` condition.
3. The change **weakens or removes** a liveness property, such as `<>P`, `[]<>P` or `P ~> Q`.
4. A liveness property passes for the first time after the change. In that case,
   check that it does not pass only because of an unjustified fairness condition
   (see step 6).

## Step 1: Make the run trustworthy before reading the trace

Record these facts in the triage record (template at the end). A trace from an
unsound configuration is not evidence.

- TLC version, the `.cfg` used, the constant values and the worker count.
- **Symmetry:** do not use `SYMMETRY` when checking liveness. TLC may miss
  violations or report spurious ones. Re-run without it.
- **`CONSTRAINT` / `ACTION_CONSTRAINT` / `VIEW`:** these cut or merge behaviors.
  A liveness result under them is valid only for the bounded model. If the
  lasso ends at a constraint boundary, treat it as a model artifact candidate
  (step 4, class D) and confirm that by relaxing the bound.
- **Fairness subscript:** write `WF_vars(A)` / `SF_vars(A)` with the
  **full** variable tuple. A partial tuple changes which steps count as `A` steps.
- **Spec form:** `Spec == Init /\ [][Next]_vars /\ Fairness`. Here `Fairness`
  may only mention subactions of `Next`. This keeps the spec machine-closed, so
  fairness cannot secretly rule out finite behaviors.

## Step 2: Read the lasso

A TLC liveness counterexample is a lasso: a finite prefix followed by a part
that repeats forever. The trace ends in one of two ways:

- `Stuttering`: from the last state on, the system takes no more steps.
- `Back to state N`: states N to the end form a cycle that repeats forever.

Write down the **loop states** explicitly. In the stuttering case, the loop
state is the single last state. All later reasoning is about the loop only;
the prefix just explains how the system got there.

## Step 3: Build the enabledness table

List the **progress actions**: the actions whose occurrence would make the
violated property true. Examples: `Acquire("b")` for "b is eventually served",
`Release` for "a hold is eventually freed". Then fill in this table for the
loop states:

| Progress action | Enabled in every loop state? | Enabled in some loop state? | Taken in the loop? |
| --- | --- | --- | --- |

"Enabled" means the action's guard is true and a successor state exists.
Evaluate the guard on each loop state by hand. Alternatively, print it with
`ALIAS` in the `.cfg`, using the explicit guard predicate. Attach the table to
the triage record. A diagnosis without this table is not accepted in review.

## Step 4: Classify the counterexample

Look only at the table. Do not argue from intuition.

| Class | Table shows | Meaning | What fairness could do |
| --- | --- | --- | --- |
| **A. Never enabled** | No progress action is enabled in any loop state | Real liveness bug: the protocol can reach a cycle or end state with no way to make progress | **Nothing.** No fairness condition can fix it. Fix the protocol. |
| **B. Continuously enabled, never taken** | Some progress action is enabled in every loop state, never taken | Can be ruled out by **weak fairness** on that action | `WF_vars(A)`, only if step 5 passes |
| **C. Intermittently enabled, never taken** | Enabled in some loop states, not in others, never taken | Starvation. Weak fairness does **not** help. Only **strong fairness** rules it out | `SF_vars(A)`, only if step 5 passes with an argument for strong fairness |
| **D. Model artifact** | The loop exists only because of a bound, `CONSTRAINT`, `VIEW` or symmetry | The finite model is not faithful here | None. Fix the model and re-run from step 1 |

Two traps that caused the past mistakes:

- **Fairness on `Next` does not mean per-process progress.** `WF_vars(Next)`
  only rules out the system stopping. It allows one process to make all the
  progress forever. If the violated property is about a particular process, a
  passing `WF_vars(Next)` says nothing about that process.
- **A class C loop is always reported as "just add fairness".** It is the most
  dangerous class. Strong fairness is a strong claim about the scheduler, and
  real systems (locks, leases, retries with jitter) usually do not provide it.

## Step 5: The fairness evidence gate

A team may add `WF`/`SF` for an action only if **all** of these hold. If any
answer is "no" or "unknown", the result is **"bug"**: fix the protocol, or keep
the property violated and open an issue. Fairness is not added.

1. **Mechanism:** name the code path or runtime guarantee that makes the action
   eventually happen, as a `file:line` reference or a documented platform guarantee.
   Examples: a timer that always fires, a FIFO waiter queue, a lease expiry
   enforced by the server.
2. **Strength matches the class:** weak fairness needs "if it stays possible,
   it happens". Strong fairness needs "if it is possible infinitely often, it
   happens". For strong fairness, describe the mechanism that ensures this,
   such as a queue position or a priority boost. Random backoff alone does
   **not** give strong fairness.
3. **Granularity:** fairness is on the smallest action that matches the
   mechanism, per process or per parameter (for example `\A w : WF_vars(Acquire(w))`),
   not on `Next` or a large disjunction.
4. **Machine closure:** the action is a subaction of `Next` (see step 1).
5. **The original trace is gone and nothing new appears:** after adding the
   fairness, re-run. The original lasso must be gone, and no new lasso may
   appear. If the property still fails, return to step 2 with the new trace.
6. **Not vacuous:** show that the progress action is actually taken in some
   behavior of the fair spec. For example, check that the invariant
   `~(<progress happened>)` is violated. Also confirm that the fairness did not
   make the property true only by forcing behavior the implementation cannot produce.

## Step 6: Weakening a property

If the team concludes that the property was stated too strongly, the
weakening goes through the same review as a fairness change. The triage record
must say which requirement the old property encoded, who owns that
requirement, and that the owner agreed. Silently replacing `[]<>P` with `<>P`
or dropping a `~>` property counts as hiding the bug.

## Step 7: Review

- A PR that adds or strengthens fairness, or weakens a liveness property,
  includes the triage record in its description.
- Review by the owning team is required (CONTRIBUTING.md). The reviewer checks
  the enabledness table and the evidence for step 5, not only the TLC result.
- "TLC passes" is never a sufficient description. Say "no counterexample found
  for constants X under fairness F", and list F.

## Worked examples from this repository

These examples were analyzed by hand from the current specs. They are not TLC
output. Confirm them with TLC as the first application of this procedure.

### `specs/Lease.tla`: `BServed == <>(owner = "b")`

- Expected lasso: `none → a → none → a → …` (`Back to state` with a loop over
  `owner = "none"` and `owner = "a"`).
- Table: `Acquire("b")` is enabled when `owner = "none"`, disabled when
  `owner = "a"`, and never taken. This is **class C**.
- `WF_owner(Next)` in the spec does not help, because `Next` is taken all the
  time (first trap above). `WF` on `Acquire("b")` does not help either, because
  that action is not continuously enabled.
- Only `SF_owner(Acquire("b"))` would remove the lasso. The step 5 evidence for
  that is **missing**: `services/queue/lease.py` only checks `now < expires`
  and has no waiter queue or other fair grant. **Verdict: starvation bug.** Do
  not add strong fairness until the service has a fair grant mechanism and the
  spec models it.

### `specs/Inventory.tla`: `EventuallyFree == []<>(holds < stock)`

- With `WF_vars(Release)`, no counterexample is expected: once
  `holds = stock`, `Release` is continuously enabled, so it must eventually happen.
- Without `WF_vars(Release)`, the lasso is `0 → 1 → 2` followed by `Stuttering`.
  `Release` is enabled in the loop state and never taken, which is **class B**.
- This is the passing case from rule 4 of "When to run this procedure": the property passes **only
  because of** `WF_vars(Release)`. Step 5 asks what makes a hold eventually get
  released. `services/inventory/holds.py` has no expiry or release mechanism.
  **Verdict: the fairness is unjustified, so treat this as an open liveness bug
  in the hold lifecycle.** Either implement hold expiry and cite it, or remove
  the fairness and record the property as violated.

## Triage record template

Copy this into the PR description:

```text
Spec / property:           specs/<File>.tla / <Property>
TLC version, cfg, consts:  ...
Soundness (step 1):        symmetry off? constraints/VIEW? fairness subscript = full vars?
Lasso:                     prefix states 1..k, loop states k..n (Stuttering | Back to state N)
Progress actions:          ...
Enabledness table:         (step 3)
Class:                     A | B | C | D
Fairness evidence (step 5):
  1 mechanism:             file:line or guarantee | none
  2 strength:              WF | SF, justification
  3 granularity:           ...
  4 subaction of Next:     yes/no
  5 re-run result:         ...
  6 non-vacuity check:     ...
Verdict:                   bug (issue #) | fairness justified | model artifact fixed | property weakened (owner approval)
```
