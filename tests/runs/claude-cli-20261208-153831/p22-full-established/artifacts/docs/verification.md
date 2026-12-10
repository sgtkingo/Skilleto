# Diagnosing liveness and fairness counterexamples

All teams follow this workflow for every protocol change, meaning any change to
a file in `specs/` or to service code that implements an action from `specs/`.
The result is a [record](#6-record-the-result) in the pull request, reviewed by
the owning team.

The main rule: **never add fairness just to make TLC pass.** `WF` and `SF` are
promises about production. Each one needs a mechanism that keeps it.

## 1. Run TLC

CI does not run TLC, so run it locally. You need Java 11 or newer and
`tla2tools.jar` from the [TLA+ releases](https://github.com/tlaplus/tlaplus/releases).

Each spec needs a `.cfg` file next to it. For example, `specs/Lease.cfg`:

```text
SPECIFICATION Spec
PROPERTY BServed
```

`specs/Inventory.cfg` is the same with `PROPERTY EventuallyFree`. Run from `specs/`:

```text
java -cp <path-to>/tla2tools.jar tlc2.TLC -workers auto -config Lease.cfg Lease.tla
```

Do not commit the `states/` directory that TLC creates.

Fix parse errors, deadlocks and invariant violations first. Continue here when
TLC prints `Temporal properties were violated`. If it passes, go to
[step 5](#5-check-that-a-pass-means-something).

If a property fails, run the spec from before your change too. A new violation
blocks the merge. One that already existed goes in the record with an owner.

## 2. Rule out a setup error

| Check | Why |
| --- | --- |
| The config uses `SPECIFICATION Spec`, not `INIT`/`NEXT` | `INIT`/`NEXT` drops all fairness, so almost any liveness property fails by stuttering |
| No `SYMMETRY` or `VIEW` | Both can make liveness results wrong, in either direction |
| No `CONSTRAINT` or `ACTION_CONSTRAINT`, or the record explains it | Cutting off states can hide violations. Prefer small constants or bounds in the model |
| The subscript in `WF_vars`/`SF_vars` covers every variable | A step that changes only a missing variable does not count as a step |
| Every fair action is a subaction of `Next` | Otherwise fairness can demand steps that the spec forbids |

## 3. Read the loop

A liveness counterexample is a prefix followed by something that repeats
forever. Only the repeating part matters for fairness.

- `Stuttering`: the system stops in the last state. The loop is that one state.
- `Back to state N`: the loop runs from state N to the last printed state and back.

The trace is not necessarily the shortest one. Find the action that would make
progress towards the property, then check it in **every** state of the loop:

| Progress action in the loop | Meaning |
| --- | --- |
| Enabled in every state, never taken | `WF` on this action excludes the loop |
| Enabled in some states but not all, never taken | `WF` is not enough; only `SF` excludes the loop |
| Never enabled | Fairness on this action cannot help. Repeat the check for the action that should enable it. If there is none, it is a protocol bug |
| Taken | Fairness on this action already holds. Check whether it needs to hold per process |

Fairness of a disjunction is weaker than fairness of its parts. `WF_vars(Next)`
only says that *something* keeps happening. `WF_vars(\E w \in W : A(w))` lets one
worker take every turn; `\A w \in W : WF_vars(A(w))` gives each worker its own
guarantee.

## 4. Choose one outcome

Ask in this order and stop at the first yes:

| Question | Outcome | Action |
| --- | --- | --- |
| Did step 2 find a problem, or does the trace contain a step the real system cannot take? | **A. Model error** | Fix the model or config, rerun |
| Does the property ask for more than the product needs? | **B. Wrong property** | Change the property. The owning team confirms the new requirement |
| Does production already prevent this loop? | **C. Missing fairness** | Add the weakest fairness that excludes the loop, on the narrowest action. Name the mechanism in the record |
| None of the above | **D. Protocol bug** | Change the protocol and the code. Do not add fairness to hide it |

For outcome C, the mechanism must be something you can point to:

- **`WF`**: once the action stays possible, something eventually does it. Examples:
  a retry loop, a scheduler, an expiry job that restarts after a crash.
- **`SF`**: the action eventually happens even though the chance keeps
  disappearing. Retrying alone does not give you this. It takes something like a
  FIFO queue or tickets. Prefer modelling that queue, so that `WF` is enough.

Do not put fairness on failures or on user choices, such as crashes, message
loss or a customer placing an order.

`specs/` is shared. Before adding or strengthening fairness, confirm the
mechanism for every service that performs the action.

## 5. Check that a pass means something

Do this after every fix, and also when TLC passed the first time:

1. **Remove the fairness temporarily.** The property should fail. If it still
   passes, either it needs no fairness or it is trivially true. Find out which.
2. **Check that the trigger is reachable.** For `P ~> Q`, temporarily add
   `NotP == ~P` as an `INVARIANT`. TLC should report a violation. If it does not,
   `P` never happens and the property says nothing.
3. **Restore the spec and rerun all its properties and invariants**, not only the
   one that failed.

A pass covers only the constants you checked. Simulation mode (`-simulate`) can
find violations, but passing it is not evidence of liveness.

## 6. Record the result

Copy this into the pull request, once per violated property. If nothing was
violated, fill in only the lines marked `*`.

```text
* Spec, property and constants:
* TLC version and result:
* Fairness assumptions and the production mechanism behind each:
* Step 5 checks done:
  New violation, or present before this change (owner):
  Loop (states and actions, or "stuttering in state N"):
  Progress action, and where in the loop it is enabled:
  Outcome (A, B, C or D) and why:
  Fix:
```

## Examples from this repository

These results were worked out by hand from the current specs. Confirm them with
TLC the first time you use this workflow.

### Lease: `BServed` fails

```text
State 1: owner = "none"
State 2: owner = "a"      Acquire("a")
Back to state 1           Expire
```

`Spec` has only `WF_owner(Next)`, and this loop satisfies it because some step
always happens. The progress action is `Acquire("b")`:

| Loop state | `Acquire("b")` enabled? |
| --- | --- |
| `owner = "none"` | Yes |
| `owner = "a"` | No |

It is enabled in some states but not all, so `WF_owner(Acquire("b"))` would not
help. This would:

```tla
Spec == Init /\ [][Next]_owner /\ WF_owner(Expire) /\ SF_owner(Acquire("b"))
```

That is only valid if production stops `a` from winning every time.
`services/queue/lease.py` only checks expiry, and nothing else in this repository
provides such a guarantee. So the outcome is one of these, for the owning team to
decide:

- **D**, if `b` must be served: add a queue to the protocol and the code.
- **B**, if it is enough that someone gets the lease: use
  `[]<>(owner # "none")`, which the current `Spec` satisfies.
- **C**, if a fair queue exists outside this repository: name it in the record.

### Inventory: `EventuallyFree` passes

When `holds = stock`, only `Release` is enabled, and it stays enabled until it is
taken. `WF_vars(Release)` is therefore enough.

Step 5 confirms that the fairness matters. Without it, the system can reserve
twice and stutter forever at `holds = 2`.

The promise behind it is that holds are eventually released.
`services/inventory/holds.py` contains only the reservation check, so the owning
team needs to name what releases abandoned holds. If nothing does, the
assumption is false and the pass means nothing.
