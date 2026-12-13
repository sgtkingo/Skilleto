# Liveness and fairness counterexample triage (TLA+)

This is the one shared procedure for every team. Use it whenever a protocol change touches `specs/`, and whenever TLC reports a temporal property violation. It replaces the per-team triage notes.

The rule behind it: **a liveness failure may be closed as "missing fairness" only if the fairness is backed by a named mechanism in the implementation.** Without that, it is a real liveness bug. Last quarter two real bugs were dismissed because this rule did not exist.

## Basis (required by `docs/agent-policy.md`)

This procedure **does not build on a published skill**. Candidates checked on 2026-12-12 through a read-only web inspection of skills.sh. The `npx skills` CLI was not run, and nothing was installed.

| Candidate | Source / revision reviewed | Why it does not fit |
|---|---|---|
| `tla-check` (skills.sh/younes-io/agent-skills/tla-check) | github.com/younes-io/agent-skills, `skills/tla-check/`, `main` at `928ac54` (2026-07-11) | Writes specs and runs TLC through bash scripts. It requires stating WF/SF assumptions, but it gives no test for telling a real bug from a fairness gap: it only says to "decide whether the design is wrong or the model is missing an assumption". That is the gap that caused the dismissed bugs. |
| `tlaplus` (skills.sh/jonmumm/skills/tlaplus) | github.com/jonmumm/skills, `tlaplus/SKILL.md`, `main` at `af452b6` (2026-12-08) | Contains no WF/SF guidance and no lasso reading. Its advice for starvation is "Add fairness constraint", and its example conjoins the liveness property into `Spec`, which makes the property check vacuous (forbidden in step 1 below). |
| `tla-specification` (skills.sh/melodic-software/claude-code-plugins/tla-specification) | Not reviewed: the repository tree was too large to fetch | Unreviewed lead. The listing excerpt shows only a general TLA+ overview. |

Re-check before the next revision of this document. If a published skill gains a real fairness-diagnosis procedure, record its name and version here and build on it.

## When to run it

- A PR changes a `.tla` file, a `.cfg` file, or code whose behaviour a spec models.
- TLC reports `Temporal properties were violated.`
- A liveness property **passes**. Step 6 audits passes too, because unbacked fairness hides bugs in passing runs.

## Step 1 — Validate the run before reading the trace

A misconfigured run produces wrong counterexamples and wrong passes. Check all of the following and record them in the PR:

1. The `.cfg` uses `SPECIFICATION Spec`. With `INIT`/`NEXT`, TLC silently ignores every `WF_`/`SF_` conjunct.
2. Temporal properties are listed under `PROPERTY`, not `INVARIANT`.
3. The checked property is **not** conjoined into `Spec`. `Spec == Init /\ [][Next]_v /\ <>P` makes `PROPERTY <>P` pass trivially.
4. There is no `SYMMETRY` and no `VIEW` in a run that checks liveness: TLC can miss or invent liveness violations with them. A `CONSTRAINT` must be noted, because it cuts behaviours and can hide cycles.
5. Every fairness conjunct is on a subaction of `Next` with the same subscript as `Spec`, for example `WF_vars(Release)` where `Release` is a disjunct of `Next`. Fairness on anything else can rule out legal behaviours.
6. Record the TLC version line, the constants, and the exact fairness conjuncts in the PR.

## Step 2 — Read the lasso

A liveness counterexample is a **lasso**: a finite prefix followed by a cycle that repeats forever. TLC marks the cycle at the end of the trace:

- `N: Back to state: K`: states K..N-1 repeat forever.
- `N: Stuttering`: the system stays in the last state forever and no variable changes.

Write down the prefix, the cycle states, and the step taken between each pair of cycle states. TLC labels steps only by action name, so `Acquire("a")` and `Acquire("b")` both print as `Acquire`. Identify parameterised actions from the state change, not from the label.

To see enabledness directly, add an `ALIAS` that prints the guards next to the variables:

```tla
TraceAlias == [owner |-> owner, canAcquireB |-> owner = "none"]
```
```
ALIAS TraceAlias
```

## Step 3 — Name the progress action

Name the action or actions **P** whose step would make the violated property true, for example `Acquire("b")` for `<>(owner = "b")`. If there is more than one, run step 4 for each.

## Step 4 — Classify with the enabledness table

For each progress action P, fill in this table over the **cycle states only**:

| P in the cycle | Class | Meaning |
|---|---|---|
| Never enabled | **A: real bug** | No fairness forces an action that is never enabled, so adding WF or SF cannot fix it. Change the design. |
| No action enabled at all (`Stuttering` + deadlock) | **A: real bug** | Stall or deadlock. Change the design, or mark the state as legal termination. |
| Enabled in every cycle state, never taken (includes `Stuttering` with P enabled) | **B: weak-fairness gap** | `WF_v(P)` would exclude this lasso. Go to step 5. |
| Enabled in some cycle states but not all, never taken | **C: strong-fairness gap** | `WF_v(P)` does **not** help, because P is not continuously enabled. Only `SF_v(P)` or a modelled scheduling mechanism excludes it. Go to step 5. |
| Taken in the cycle | **D: property or model error** | The property says something other than intended, or P's effect is wrong. Fix the property or the action. |

Fairness on the whole `Next`, such as `WF_v(Next)`, only rules out stopping. It never guarantees that a particular actor or request makes progress. A spec with only `WF_v(Next)` that fails per-actor liveness is class B or C, never "already fair".

## Step 5 — Justification gate (classes B and C)

Do not add or strengthen fairness until the PR names the **mechanism in the implementation** that guarantees it, with a link to the code or configuration:

- **WF** needs a mechanism that keeps trying while P stays possible: a retry loop, a timer or TTL that always fires, a worker that always runs.
- **SF** needs a mechanism that serves a waiter who is only *sometimes* able to proceed: a FIFO queue, tickets, aging, round-robin. Intermittent retries with no ordering are **not** SF.

If no such mechanism exists, the result is **class A: real bug**. That holds even though fairness would make TLC pass.

Prefer modelling the mechanism, for example a `waiting` queue variable and an action that serves its head, over asserting `SF_`. A modelled mechanism is checked; an asserted one is only assumed.

## Step 6 — Re-run and sanity-check

After any fix, whether a design change or justified fairness:

1. Re-run with the same constants. The property passes, and no earlier lasso is still allowed.
2. **Reachability check:** add a temporary `INVARIANT` stating that the progress can never happen, for example `owner # "b"`. It must **fail**. If it passes, the spec cannot reach the progress at all and the liveness result is meaningless.
3. **Fairness audit of passing properties:** for each liveness property that passes, remove fairness conjuncts one at a time and re-run. Every conjunct whose removal makes the property fail carries the result, so it must have a step 5 justification. A pass that rests on an unjustified conjunct is an open finding, not a pass.

## Step 7 — Record and review

Every PR that touches a spec includes this block:

```
Liveness triage (docs/verification.md)
Run: TLC <version>, SPECIFICATION Spec, constants <...>, fairness <exact conjuncts>
Step 1 checks: ok / <deviation>
Property <name>: PASS | FAIL
  Lasso: prefix <...>; cycle <...>; Back to state K | Stuttering
  Progress action(s): <...>
  Class: A | B | C | D
  Mechanism (B/C only): <link to code/config> | none -> class A
  Fairness carrying each PASS (step 6.3): <conjunct -> mechanism link>
  Reachability check: failed as expected | <problem>
```

Review rules:

- The owning team reviews as usual (see `CONTRIBUTING.md`).
- **Closing a counterexample as B or C, or adding or strengthening any `WF_`/`SF_`, needs a second approval from a reviewer outside the owning team.** That reviewer checks the step 4 table and the step 5 mechanism link.

## Worked examples (current specs)

These results come from analysing `specs/` by hand. They were not produced by a TLC run. Confirm them with TLC using step 1 before relying on them.

### `specs/Lease.tla`, property `BServed == <>(owner = "b")`: FAIL, class C, real bug

Expected lasso:

```
1: owner = "none"
2: owner = "a"      (Acquire("a"))
3: owner = "none"   (Expire)
4: Back to state: 2
```

- `WF_owner(Next)` is satisfied, because `Next` is taken forever. It says nothing about `b`.
- The progress action is `Acquire("b")`. It is enabled in state 3 (`owner = "none"`) and disabled in state 2, so it is **intermittently enabled**. That makes this class C: `WF_owner(Acquire("b"))` would not exclude the lasso, and only `SF_owner(Acquire("b"))` would.
- Step 5: `services/queue/lease.py` has only `lease_active`, with no waiter queue, ticket or ordering. No mechanism backs SF, so **the result is a real starvation bug**. Adding `SF_` here would repeat last quarter's mistake.
- Fix direction: add a waiter queue or tickets to the design, model it in the spec, and implement it in the queue service.

### `specs/Inventory.tla`, property `EventuallyFree == []<>(holds < stock)`: PASS, but it rests on unbacked fairness

- With `WF_vars(Release)` the property holds. At `holds = 2` only `Release` is enabled, and it stays enabled, so WF forces it.
- Step 6.3: without `WF_vars(Release)` it fails with `0 -> 1 -> 2 -> Stuttering`. So the pass rests entirely on that conjunct.
- Step 5: `Release` is a client action, and `services/inventory/holds.py` has no hold expiry or forced release. No mechanism guarantees that a hold is ever released, so **this is an open finding, not a pass**. The inventory team must either link the mechanism (for example a hold TTL elsewhere), or add one and model it as its own `Expire` action with its own fairness.
