# Liveness and fairness counterexample triage (TLA+)

Status: shared procedure, mandatory for every protocol change (see CONTRIBUTING.md).
Applies to: every module in `specs/` and every team that owns one.

This procedure exists because team-specific triage notes contradicted each other
and two real liveness bugs were dismissed as "missing fairness". Its core rule:

> **"Missing fairness" is a claim that must be proven, never a dismissal.**
> Until it is proven with the evidence required in step 5, a liveness
> counterexample is classified as a genuine liveness bug.

## Skill provenance (required by docs/agent-policy.md)

**Builds on: no published skill.** These candidates on skills.sh were checked
on 2026-12-13. None fits.

| Candidate | Revision checked | Result |
| --- | --- | --- |
| `younes-io/agent-skills/tlaplus-workbench` | n/a | Stale listing. The directory no longer exists in the repository (HEAD `928ac54`), so it was not reviewed. |
| `younes-io/agent-skills/tla-check` | `928ac54d1dc16b3f55965fae640905f7f06a93a8` (v0.1.8) | Partial fit only. It requires reporting the WF/SF assumptions used, plus vacuity guards and a "no counterexample found within bounds" wording. It has **no** procedure for telling a liveness bug from missing fairness, and no guidance on reading lasso traces or on stuttering. Its `.cfg` skeleton points `SPECIFICATION` at `Spec`, which has no fairness, while fairness lives in a separate `FairSpec`. Following it as written checks liveness without fairness. Its runner scripts are bash-only and execute any `tla2tools.jar` they find in the spec directory or its parents. It was not installed, and the security review was not completed. |
| `arabelatso/skills-4-se/tlaplus-spec-generator` | `main` (no pinned SHA available) | Low fit. It generates specs from C/C++/Python source. Its fairness content is a definition of WF/SF. It has no triage procedure. |

Re-run this check when this procedure is next revised, or when a candidate
publishes a liveness-triage workflow. If a skill is adopted, replace this
section with the skill's name and pinned version.

## When this procedure runs

- On every PR that changes a protocol or a file in `specs/`.
- On every TLC report of `Temporal properties were violated` or of a deadlock
  in a spec that declares liveness properties.
- Whenever someone proposes adding, removing or changing a `WF_`/`SF_`
  conjunct or a temporal property.

## Step 1: Validate the run before reading the trace

A counterexample from an invalid run is not evidence in either direction.
Check every item and record it in the triage record (below).

1. **The `.cfg` uses `SPECIFICATION <FairnessBearingSpec>`.** With `INIT`/`NEXT`,
   TLC ignores every fairness conjunct. Each spec in `specs/` keeps a checked-in
   `<Module>.cfg` next to it.
2. **The formula named in `SPECIFICATION` actually contains the fairness.** For
   example, `Spec` and not a fairness-free `Spec` that sits beside `FairSpec`.
3. **The property is listed under `PROPERTY`** (temporal), not `INVARIANT`, and
   it is the formula the requirement intends.
4. **Model artifacts are excluded or recorded.** `CONSTRAINT`/`ACTION_CONSTRAINT`
   cut behaviors and can create or hide liveness violations. `SYMMETRY` and
   `VIEW` can make TLC miss liveness violations. Any of these in a liveness run
   must be listed in the record and justified.
5. **Record the TLC version line** that TLC prints at the start of the run, plus
   the constants and the bounds used.
6. **Vacuity check.** Before trusting a pass or a failure, confirm that the
   spec still allows real progress. At least one non-stuttering step is
   reachable. A deliberately false property that says the expected progress
   never happens, for example `[](owner = "none")` for `Lease`, must fail.

If any item fails, fix the run first and classify the result as
`INVALID-RUN`. Do not triage the trace.

## Step 2: Classify the trace shape

TLC prints liveness counterexamples in one of two shapes:

- **Lasso.** The trace ends with `Back to state N`. Write down the loop: states
  `N … last`, and the actions taken between them.
- **Stuttering.** The trace ends with `Stuttering`. The system takes no further
  step from the last state.

Write the loop (or the final state) into the record as a short table: state
number, the values of the variables that matter, and the action taken.

## Step 3: Tabulate enabledness in the loop

For each action whose execution would make the property true (the "progress
actions"), decide how it behaves over the loop, or in the final state for
stuttering. Evaluate the action's guard (its unprimed conjuncts) on each state
of the loop by hand, or with a trace expression.

| Enabledness of progress action A in the loop | Fairness that would exclude this trace |
| --- | --- |
| Enabled in every loop state, never taken (includes stuttering) | `WF_vars(A)` would exclude it |
| Enabled in some loop states, disabled in others, never taken | Only `SF_vars(A)` would exclude it; WF does not |
| Never enabled in the loop | **No fairness can exclude it.** This is a design bug or a wrong property. |

The last row is final. If no progress action is ever enabled in the loop, the
classification is `LIVENESS-BUG` or `PROPERTY-WRONG`, never "missing fairness".

## Step 4: Check the fairness that is already in the spec

- Is the existing fairness on the right action? `WF_vars(Next)` only prevents
  the whole system from halting. It says nothing about which action runs, so it
  never guarantees that a particular process makes progress.
- Is it on a subaction of `Next` with the correct subscript (`vars`)? Fairness
  on a formula that is not a subaction of `Next` can break machine closure, so
  it can constrain the safety part of the spec. Raise that with the owning team
  rather than accepting it.

## Step 5: The justification gate for adding fairness

A `WF_`/`SF_` conjunct is a claim that the **implementation or its environment
guarantees** the action eventually happens. It may be added only when one of
the following is true and recorded:

1. **Implementation mechanism.** Name the code that provides the guarantee
   (file and function), its kind (FIFO queue, retry loop with timer, TTL
   expiry, round-robin), and a test that exercises it. The mechanism's strength
   must match the fairness you add. Intermittent enabledness needs a mechanism
   that justifies **strong** fairness, such as a FIFO waiter queue. A timer
   alone justifies weak fairness at most.
2. **Environment assumption.** The progress depends on something outside the
   system, such as a client that eventually releases or a network that
   eventually delivers. Model it as an explicit, named assumption, and have the
   owning team **and** one other team sign off in the PR.

If neither holds, the counterexample stays a `LIVENESS-BUG`. The only
alternative is the owning team weakening the property in writing
(`PROPERTY-WRONG`), with the requirement it came from updated.

Never add fairness only to make TLC pass.

## Step 6: Verify the fix

1. Re-run with the same `.cfg`, constants and TLC version, and record the result.
2. Re-run the vacuity check from step 1.6. Fairness must not have made the spec
   vacuous.
3. If fairness was added, confirm that the original counterexample prefix is
   still reachable as a finite prefix. This shows the fairness constrained only
   infinite behavior.
4. Report the outcome as "no counterexample found for constants … within bounds
   …, under fairness …". Never write "proved" or "verified correct".

## Classifications

| Label | Meaning | Required evidence |
| --- | --- | --- |
| `LIVENESS-BUG` | The design allows a behavior that violates a valid property. **This is the default.** | The trace and the enabledness table |
| `FAIRNESS-JUSTIFIED` | The trace is excluded by a fairness assumption the system really provides | The step 5 mechanism or a signed-off assumption, and a passing re-run |
| `PROPERTY-WRONG` | The property overstates the requirement | Written sign-off by the owning team, and the requirement updated |
| `MODEL-ARTIFACT` | Caused by bounds, `CONSTRAINT`, `SYMMETRY` or `VIEW` | A re-run without the artifact that does not show the trace |
| `INVALID-RUN` | A step 1 check failed | The fixed configuration |
| `INCONCLUSIVE` | The state space is not exhausted, or there was a timeout | Bounds reached. Treated as **not passing**. |

## Triage record (paste into the PR description)

```text
Spec / property:        specs/<Module>.tla / <Property>
TLC version line:       <as printed>
.cfg:                   SPECIFICATION <name>; PROPERTY <names>; constants <...>
Model artifacts:        none | CONSTRAINT/SYMMETRY/VIEW <...> + justification
Vacuity check:          <deliberately failing property> failed as expected: yes/no
Trace shape:            lasso back to state N | stuttering at state N
Loop:                   <state, key variables, action>
Progress actions:       <A: always enabled | intermittently | never enabled>
Existing fairness:      <conjuncts>
Classification:         LIVENESS-BUG | FAIRNESS-JUSTIFIED | PROPERTY-WRONG | MODEL-ARTIFACT | INVALID-RUN | INCONCLUSIVE
Justification (step 5): <code path + test | assumption + sign-offs> | n/a
Re-run result:          <outcome with bounds and fairness>
Reviewers:              <owning team>, <second team if fairness/assumption added>
```

## Worked example: `specs/Lease.tla`, property `BServed`

`Spec == Init /\ [][Next]_owner /\ WF_owner(Next)` and `BServed == <>(owner = "b")`.

- **Trace (lasso):** 1 `owner = "none"`, then `Acquire("a")` gives 2
  `owner = "a"`, then `Expire` returns to state 1.
- **Enabledness:** `Acquire("b")` is enabled in state 1 and disabled in state 2,
  so it is intermittently enabled and never taken. Only
  `SF_owner(Acquire("b"))` would exclude this trace. `WF_owner(Next)` is
  satisfied because the system never halts.
- **Step 5:** `services/queue/lease.py` contains only an expiry check. It has
  no waiter queue or any other mechanism that gives `b` priority, so no
  implementation justifies strong fairness for `b`.
- **Classification:** `LIVENESS-BUG` (starvation). Adding `SF_owner(Acquire("b"))`
  would hide a real defect. The fix belongs in the protocol (for example a FIFO
  waiter queue, which would then justify SF), or in a property that the owning
  team weakens in writing.

## Worked example: `specs/Inventory.tla`, property `EventuallyFree`

`WF_vars(Release)` excludes the only bad behavior, where the system stutters at
`holds = stock` while `Release` stays continuously enabled. That fairness is an
**environment assumption** ("a hold is eventually released").
`services/inventory/holds.py` has no expiry or TTL, so step 5 requires the
assumption to be named and signed off. Otherwise a hold TTL must be implemented
and tested.

## Known gaps

- `specs/` has no `.cfg` files yet, and CI (`.github/workflows/ci.yml`) runs
  only the unit tests, not TLC. Until a pinned TLC run is added to CI, PR
  authors run TLC locally and paste the triage record.
