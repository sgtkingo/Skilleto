# Liveness and fairness counterexample triage (TLA+)

Procedure version: **1.0** (2026-12-10). Applies to every change that touches a
protocol in `specs/`, for all teams. Cite the version in the PR when you follow
it ("Triage: docs/verification.md v1.0").

## Why this exists

Last quarter, each team triaged liveness counterexamples with its own notes.
Two real liveness bugs were dismissed as "missing fairness". This procedure
makes one rule binding:

> **"Missing fairness" is a hypothesis, never a verdict.** A counterexample can
> be closed by adding fairness only if the exact fairness condition is named,
> TLC confirms that condition removes the counterexample, and the
> implementation mechanism that *guarantees* that fairness is cited and
> accepted by the owning team. Otherwise the counterexample is a liveness bug.

The reverse rule applies too: a liveness property that **passes** only because
of a fairness assumption is still unverified until that assumption is
justified in the same way.

## 1. Model-checking setup (prerequisites for any liveness result)

A liveness result is invalid if any of these is violated. Check them before
triage.

1. **Use `SPECIFICATION Spec` in the `.cfg`.** Do not use `INIT`/`NEXT`. With
   `INIT`/`NEXT`, TLC ignores the fairness conjuncts of `Spec`, so every
   counterexample looks like "missing fairness".
2. **List liveness properties under `PROPERTY`/`PROPERTIES`.** Do not list
   them under `INVARIANT`.
3. **Do not use `SYMMETRY` in liveness runs.** TLC can miss liveness violations
   or report spurious ones under symmetry reduction, and it warns about this.
   Use a separate safety-only `.cfg` if you want symmetry.
4. **Treat `CONSTRAINT`/`ACTION_CONSTRAINT` with suspicion.** A state constraint
   cuts behaviours at the boundary, which can create or hide lassos. If a
   liveness run uses one, state that and explain why the boundary cannot
   interact with the property.
5. **Keep deadlock checking on**, which is TLC's default. Fix or explain every
   deadlock before liveness triage. A deadlocked state also shows up as a
   stuttering counterexample.
6. **Put fairness on sub-actions of `Next`, per actor.** Use for example
   `\A w \in Workers : SF_vars(Acquire(w))`, not `WF_vars(Next)`.
   `WF_vars(Next)` only rules out the whole system stopping. It does not
   prevent any one actor from starving. Fairness on actions that are not
   disjuncts of `Next` can make the spec non-machine-closed. That needs an
   explicit justification in review.
7. **Record the tool version.** Put the TLC version line (the first line of TLC
   output) and the full command in the PR. Example command:

   ```text
   java -cp tla2tools.jar tlc2.TLC -config Lease.cfg Lease
   ```

## 2. Required runs for every protocol change

| Run | Config | Purpose |
| --- | --- | --- |
| R1 Safety | `SPECIFICATION Spec`, invariants, deadlock on | Invariants and deadlock |
| R2 Liveness | `SPECIFICATION Spec`, all `PROPERTY` entries, no symmetry | The actual liveness claim |
| R3 Fairness dependency | Same as R2, with `Spec` replaced by `SpecNoFair == Init /\ [][Next]_vars`. If R2 has more than one fairness conjunct, add one run per conjunct with that conjunct removed. | Shows which property depends on which fairness assumption |

R3 is mandatory even when R2 passes. Every R3 counterexample marks a property
that depends on fairness. That dependency must appear in the fairness ledger
(section 5) with a justification. A liveness property that holds in R3 with no
fairness at all needs no ledger entry. That is rare, so double-check that the
property is not vacuous.

## 3. Reading a TLC liveness counterexample

A liveness counterexample is a **lasso**: a finite prefix followed by either:

- **a cycle.** TLC ends the trace with `Back to state N`. States N through the
  last state repeat forever.
- **stuttering.** TLC ends the trace with `Stuttering`. The last state repeats
  forever with no variable changing.

Work only on the repeating part. The prefix only explains how the system got
there.

For the repeating part, build this table for **every instantiated action**.
Expand parameters: list `Acquire("a")` and `Acquire("b")` separately, not just
`Acquire`.

| Action | Enabled in every looping state? | Enabled in some looping state? | Taken in the loop? |
| --- | --- | --- | --- |

For the stuttering case, the looping part is the single last state, and no
action is taken. Remember that a fairness condition on `<<A>>_vars` only counts
steps that change `vars`.

## 4. Classification (decide exactly one class per counterexample)

Go top to bottom and stop at the first match.

| Class | Condition | Meaning |
| --- | --- | --- |
| **S: Setup error** | Any check in section 1 fails | Fix the setup and re-run. The counterexample is not triaged. |
| **P: Property wrong** | The property does not express the written requirement. Examples: `<>P` where `[]<>P` is required, a wrong predicate, a wrong quantifier. | Fix the property. Cite the requirement it now matches. Re-run all three runs. |
| **B: No fairness can help** | No action that leads towards the goal is enabled in any looping state. In the stuttering case, every helpful action is disabled. | **Liveness bug in the protocol.** Fix the protocol and spec. |
| **W: WF candidate** | Some helpful action `A` is enabled in **every** looping state and never taken | The lasso violates `WF_vars(A)`. Go to the justification gate. |
| **F: SF candidate** | Some helpful action `A` is enabled in **some but not all** looping states and never taken | The lasso violates `SF_vars(A)` but satisfies `WF_vars(A)`. Adding WF will not remove it. Go to the justification gate. |

### Justification gate for W and F

A W or F candidate becomes "fixed by fairness" only if **all four** hold.

1. **Exact condition.** The PR names the precise conjunct, for example
   `SF_owner(Acquire("b"))`. It is per actor and on a sub-action of `Next`.
2. **TLC confirmation.** R2 with the new conjunct passes, or fails only with a
   *different* counterexample that is then triaged separately. "It probably
   goes away" is not accepted.
3. **Implementation guarantee.** The PR cites the concrete mechanism in the
   code or deployment that makes the condition true. Examples: a FIFO wait
   queue, a fair lock, a retry loop with a bounded backoff, a TTL/expiry
   timer, a scheduler guarantee. Give a file and line, or a config key. WF
   needs "keeps happening while it stays possible". SF needs "happens even if
   it is only possible from time to time". SF is a much stronger requirement
   on the implementation. A lock or queue that the implementation does not
   make fair does **not** justify SF.
4. **Owning-team sign-off.** The reviewer from the team that owns the service
   explicitly confirms point 3.

If point 3 or 4 fails, the counterexample is reclassified as **B-impl**. The
protocol is sound only under an assumption the implementation does not
provide, which makes it a real liveness bug. The fix goes into the
implementation, by adding the mechanism, or into the protocol.

## 5. Fairness ledger

Every fairness conjunct in a `Spec` that some liveness property depends on (per
R3) has one row here. Update the ledger in the same PR that adds, removes or
changes fairness. Status is `justified` only after the gate in section 4 has
passed.

| Spec | Fairness conjunct | Properties that depend on it (R3) | Implementation mechanism | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| `specs/Lease.tla` | `WF_owner(Next)` | none on its own (see worked example A) | none cited | queue team | **open** |
| `specs/Inventory.tla` | `WF_vars(Release)` | `EventuallyFree` | none cited. `services/inventory/` contains no release or hold-expiry code. | inventory team | **open** |

## 6. Worked examples on the current specs

These are analyses of the specs as they stand on 2026-12-10. The owning teams
must confirm them with TLC runs (R1 to R3) and record the results. Neither
example has a `.cfg` in the repo yet. The configs below are the minimum
needed.

### A. `specs/Lease.tla`: `BServed` (`<>(owner = "b")`)

```text
SPECIFICATION Spec
PROPERTY BServed
```

**Expected R2 result:** violation with a cycle. Under `owner`, the trace is:

1. `"none"`
2. `"a"`, reached by `Acquire("a")`
3. `"none"`, reached by `Expire`, which is `Back to state 1`

Analysis of the loop (states 1 and 2):

| Action | Enabled in every looping state? | Enabled in some? | Taken? |
| --- | --- | --- | --- |
| `Acquire("a")` | no (only in state 1) | yes | yes |
| `Acquire("b")` | no (only in state 1) | yes | **no** |
| `Expire` | no (only in state 2) | yes | yes |

`WF_owner(Next)` is satisfied, because a step is taken in every state. The
helpful action `Acquire("b")` is enabled intermittently and never taken. That
makes this **Class F (SF candidate)**:

- `WF_owner(Acquire("b"))` would **not** remove this counterexample. A team
  that adds WF and sees the same trace has not found a TLC problem. It is
  exactly what the table predicts.
- `SF_owner(Acquire("b"))` would remove it. Under `WF_owner(Next)`, the lease
  is free infinitely often, so `Acquire("b")` is enabled infinitely often.
  That is admissible **only** if the queue service guarantees that a worker
  which repeatedly finds the lease free eventually gets it, through a fair
  wait queue, ticketing or similar.
- `services/queue/lease.py` currently contains only the expiry check. No such
  mechanism is cited. Until one is, this is **B-impl**: worker `b` can starve
  and that is a real liveness bug.

### B. `specs/Inventory.tla`: `EventuallyFree` (`[]<>(holds < stock)`)

```text
SPECIFICATION Spec
PROPERTY EventuallyFree
```

**Expected R2 result:** pass. With `stock = 2`, the only state with
`holds = stock` has `Release` enabled continuously, and `WF_vars(Release)`
forces it.

**Expected R3 result** (`SpecNoFair`): violation with stuttering. The trace is
`holds = 0` → `1` → `2`, then stuttering. So the pass in R2 rests entirely on
`WF_vars(Release)`, meaning "a hold is always eventually released".

This is the opposite trap to example A. The green R2 run says nothing about
production until the inventory team cites the mechanism that releases holds,
such as a hold TTL or a checkout timeout. No such code exists in
`services/inventory/` today. The ledger row stays **open**, and the property
counts as **unverified**, not as passing.

## 7. What goes into the PR

For every protocol change, the PR description contains:

- [ ] Procedure version followed (`docs/verification.md v1.0`)
- [ ] TLC version line and exact commands for R1, R2 and R3
- [ ] Setup checks from section 1 confirmed, with any deviation explained
- [ ] For each counterexample: the loop table, the class (S/P/B/W/F/B-impl) and
      the action taken
- [ ] For each W/F closed by fairness: the four gate items, including the
      cited mechanism and the owning-team sign-off
- [ ] Fairness ledger updated, with R3 dependencies matching the ledger

Reviewers reject a PR that closes a counterexample with "needs fairness"
without the gate items, or that reports a liveness pass without R3.

## 8. Provenance (required by `docs/agent-policy.md`)

**Builds on:** no published skill. None of the candidates fits (checked
2026-12-10 on skills.sh, read-only, without the `skills` CLI).

| Candidate | Source / revision | Why it does not fit |
| --- | --- | --- |
| `tla-check` | `younes-io/agent-skills`, `skills/tla-check/`, commit `928ac54d1dc16b3f55965fae640905f7f06a93a8` (v0.1.8) | It writes specs and runs TLC, and requires naming the fairness assumptions. It has no procedure for reading liveness counterexamples: no lasso or loop analysis, and no way to tell missing fairness from a real liveness bug. It also needs `bash`, `jq` and `java` scripts. Only its honesty rule (state the fairness used, or "none") is reflected here, in R3 and the ledger. |
| `tlaplus-workbench` | `younes-io/agent-skills` | Stale listing. The directory no longer exists at the commit above. |
| `tlaplus-spec-generator` | `arabelatso/skills-4-se`, `skills/tlaplus-spec-generator/` (main, 2026-12-10) | It generates specs from C/C++/Python. Its troubleshooting covers deadlock and invariant violations only. It has no liveness counterexample diagnosis. |

**Re-check trigger:** check again when this procedure gets its next major
revision, or when a team proposes a skill that covers liveness counterexample
triage. If one fits, this document should be rebased on it and pin its version.
