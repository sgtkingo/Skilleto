# TLA+ liveness and fairness review

For **every protocol change**, the author updates the affected specifications
in [specs/](../specs/) and attaches the [verification record](#verification-record)
to the pull request. The owning team reviews the evidence before merge.
Inventory, queue and billing use the same procedure, including for changes
that affect another team's progress guarantees. [CI](../.github/workflows/ci.yml)
runs Python unit tests only.

## 1. Reproduce the result

1. State the promise in service terms. Name the actor, trigger, expected
   outcome and whether it must happen once, repeatedly or after each request.
   Map each changed action to the implementation step that makes it atomic.
2. Check the base revision and the proposed revision separately with the
   same TLC version, bounds and properties. Keep the original configuration
   and trace before simplifying anything. Record any intentional differences.
3. Use a fresh directory per run with the module and its dependencies. For
   the current modules, save the following as separate plain-text files next
   to their respective modules. Neither module needs constant assignments.

`Lease.cfg` for [Lease.tla](../specs/Lease.tla)

```text
SPECIFICATION Spec
PROPERTY BServed
```

`Inventory.cfg` for [Inventory.tla](../specs/Inventory.tla)

```text
SPECIFICATION Spec
PROPERTY EventuallyFree
```

Run the matching command from that directory with Java and an approved
local TLC distribution. Replace the JAR path with its absolute path.

```sh
java -jar "/path/to/tla2tools.jar" -workers 1 -config Lease.cfg Lease.tla
java -jar "/path/to/tla2tools.jar" -workers 1 -config Inventory.cfg Inventory.tla
```

Use [`SPECIFICATION Spec` and `PROPERTY`](https://docs.tlapl.us/using%3Atlc%3Aconfig_file)
so the run includes the fairness conjuncts in `Spec`. Selecting just `INIT`
and `NEXT` drops them. Keep deadlock checking on, include applicable safety
invariants and disable symmetry reduction for liveness. Check that bounds
and constraints preserve the competing actors and the transitions under
review. Use [exhaustive TLC checking](https://docs.tlapl.us/using%3Atlc%3Astart).
Simulation, an interrupted search or a run that skipped the property is
inconclusive. Save the full output, including the final temporal check.

## 2. Read the counterexample

First separate a violated invariant (a finite bad prefix) or a TLC deadlock
(no `Next` successor) from a temporal violation. Investigate either finite
failure and rerun before drawing conclusions about liveness. A behavior can
stutter forever even when a real step is available.

For a temporal violation, reconstruct the **prefix** from `Init` and the
**loop** that repeats forever. Include the edge marked `Back to state N`.
For `Stuttering`, draw a self-loop on the last state. Check each transition
against the action definitions, including unchanged variables.

| Promise | Evidence of failure |
| --- | --- |
| `<>P` | `P` is absent from both prefix and loop. |
| `[]<>P` | No loop state satisfies `P`, even if the prefix does. |
| `P ~> Q` | Identify a particular `P` with no `Q` at that state or later, including every turn around the loop. |

For each suspected action instance `A`, use the exact subscript `v` from the
specification. At every loop state ask whether **some** successor satisfies
`<<A>>_v` (the action holds and `v' # v`). Separately test that predicate on
the **actual** outgoing edge. A guard alone may miss an impossible update.
Several actions can describe the same edge. Record each matching action.

| Loop state and values | Action and actor | `ENABLED <<A>>_v` and why | Actual edge and destination | `<<A>>_v` taken? |
| --- | --- | --- | --- | --- |
| `owner = "none"` | `Acquire("b")` | Yes, the lease is free | `Acquire("a")` to `"a"` | No |
| `owner = "a"` | `Acquire("b")` | No, the lease is held | `Expire` to `"none"` | No |

Apply the [fairness definitions in chapter 8 of *Specifying Systems*](https://lamport.azurewebsites.net/tla/book-02-08-08.pdf#page=124)
to the repeating loop. A single occurrence on the loop recurs infinitely
often. A prefix occurrence cannot satisfy an ongoing fairness obligation.

| If no changing `A` edge occurs on the loop | `WF_v(A)` | `SF_v(A)` |
| --- | --- | --- |
| Enabled in every loop state | Violated | Violated |
| Enabled in some but not all loop states | Satisfied | Violated |
| Never enabled | Satisfied | Satisfied |

Check **every fairness clause actually in `Spec`**. A trace violating one
cannot witness failure under that specification. Recheck the selected
module, config, action parameters, subscript and closing edge. If fairness
itself is the property under test, check it against the weaker specification
without assuming the very clause being tested.

## 3. Calibrate on the project models

These are expected behaviors derived from the specifications. Use them as
controls when checking the setup and keep experiments in separate copies.

**Lease — starvation despite system progress.** The two rows above form a
reachable loop starting at `"none"`. Every edge changes `owner` and satisfies
`Next`, so `WF_owner(Next)` holds. Yet `"b"` never owns the lease. This is a
counterexample to `BServed`, which promises service once. Adding
`WF_owner(Acquire("b"))` still allows the loop. Adding
`SF_owner(Acquire("b"))` would exclude it. That experiment identifies the
assumption needed to rule out this schedule. It provides no evidence that
the allocator makes that guarantee. [The expiry check](../services/queue/lease.py)
alone says nothing about who wins the next lease. Investigate arbitration,
for example whether a waiting client can be repeatedly bypassed.

**Inventory — a control for omitted fairness.** With `stock = 2`, two
`Reserve` steps take `holds` from 0 to 2. Stuttering there forever would
violate `EventuallyFree`. At 2, `Release` is continuously enabled and takes
`holds` to 1. Its weak fairness rules out staying full forever, so expect
`EventuallyFree` to pass. In a copy remove only `WF_vars(Release)` and its
conjunction operator. Expect the full-state stutter to become possible.
Restore the original assumption and confirm the result reverses. This
property says capacity recurs. It gives no individual customer a turn.

## 4. Decide and verify the fix

Reduce the failing model one parameter at a time while preserving the same
unmet promise and loop mechanism. Keep the original witness. Compare the
schedule with the code and the documented environment contract.

| Finding | Required action |
| --- | --- |
| The implementation permits the fair failing schedule | Treat it as a protocol defect. Fix the progress mechanism and update the model and regression test. |
| A modeled step is impossible in the implementation | Cite the guard, transaction or ordering rule. Correct the abstraction and replay the trace. |
| An external guarantee is missing from the model | Identify the responsible component, exact action and actor, contract and enforcement evidence. Obtain owning-team review of the weakest justified assumption. |
| Configuration mismatch, conflicting evidence or unknown scheduling guarantee | Correct the run or keep the finding open with an owner. Escalate disputed guarantees to the affected teams. |

Never dismiss starvation solely because stronger fairness makes TLC pass.
Change one assumption at a time and explain which behaviors it removes.
Check that the trigger is reachable and a fair behavior remains. For a
changed promise, obtain explicit review of the contract change. Rerun the
original and reduced cases, other affected properties, safety checks and
`python -m unittest discover -s tests`. Keep a negative control that still
detects the original defect when the fix is reverted.

## Verification record

Copy this into the PR even on a clean run. Mark inapplicable trace fields
accordingly. Distinguish pre-existing failures from regressions. The owning
reviewer reproduces the result and records the disposition of each failure.
An unresolved counterexample or incomplete check stays open for review.

```text
- Protocol, owning team, affected services, base and proposed commits
- Promise, module, property, action-to-code links and fairness clauses
- Java/TLC versions, command, full config, bounds, constraints and overrides
- Base and proposed results, distinct states, completion status and logs
- Trace link, prefix, loop entry and closing edge, enabled/taken table
- Diagnosis, competing explanation tested, contract evidence and owner
- Fix, negative control, reruns, unit tests and remaining limitations
- Owning reviewer, decision and follow-up issue if needed
```

## Procedure sources

The [project policy](agent-policy.md) review on 2026-12-18 covered two
published candidates. This procedure requires no skill installation.

- [`mattzcarey/everystate` — `formal-verification`](https://www.skills.sh/mattzcarey/everystate/formal-verification)
  at [`dd2f6fb`](https://github.com/mattzcarey/everystate/blob/dd2f6fb87f67991d9ce7bbaa52d88c33b7273b4e/skills/formal-verification/SKILL.md)
  is the reviewed written basis for recording bounds, comparing traces
  with code and using negative controls. Its finite trace check omits
  temporal properties. The skill lacks a loop-by-loop fairness test, so
  this procedure uses TLC and the fairness definitions above. Its npm
  launcher and runtime are outside this procedure.
- [`apache/cassandra` — `tla-plus`](https://www.skills.sh/apache/cassandra/tla-plus)
  at [`ba45e19`](https://github.com/apache/cassandra/tree/ba45e191eeca3976024ff268b3ea8eea3c846feb/.claude/skills/tla-plus)
  remains unreviewed beyond the listing and file tree. The 15 files,
  including five shell scripts, exceeded the remaining review budget.
  Its suitability and execution risks remain unknown.
