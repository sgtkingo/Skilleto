# TLA+ liveness and fairness review

Billing, Inventory and Queue use this procedure for **every protocol change**.
The author updates the affected specifications and attaches one record per
property to the PR. The owning team reviews the trace, the assumptions and
the evidence from the implementation. A passing unit test run in
[CI](../.github/workflows/ci.yml) leaves these checks open.

**Keep the original counterexample.** If stronger fairness makes it disappear,
you have identified a behavior the new assumption excludes. You still need
to show what prevents that behavior in the deployed protocol.

## 1. Reproduce the claim

1. Write down who is waiting, for what, and under which conditions. Distinguish
   a single eventual success (`<>P`), repeated progress (`[]<>P`) and a response
   to every trigger (`P ~> Q`). Check that the trigger, competitors and success
   are reachable. A single success can satisfy `<>P` forever.
2. Compare the base revision with the proposed change. Retain the original
   property and fairness for the first comparison. If the contract changed,
   check the new claim separately and explain the difference. Record the
   bounds, initial states, action parameters and exact fairness conjuncts.
3. Use the same verified local TLC JAR and Java version on both revisions.
   Copy the module and its dependencies to a clean run directory per run.
   For the current modules, save the following as separate files there.

**`Lease.cfg`** for [Lease.tla](../specs/Lease.tla)

```text
SPECIFICATION Spec
PROPERTY BServed
```

**`Inventory.cfg`** for [Inventory.tla](../specs/Inventory.tla)

```text
SPECIFICATION Spec
PROPERTY EventuallyFree
```

Run the relevant command from that directory with `TLA2TOOLS_JAR` set to the
absolute JAR path. In PowerShell, use the following commands.

```powershell
java -cp "$env:TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Lease.cfg Lease.tla
java -cp "$env:TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Inventory.cfg Inventory.tla
```

Use `SPECIFICATION Spec` so TLC includes the temporal assumptions. Using only
`INIT Init` and `NEXT Next` drops the fairness in these modules. Check the
temporal formula as a `PROPERTY`. Keep deadlock checking on, omit symmetry
reduction and avoid constraints that cut off progress. Save the exact inputs,
command, full output, state counts and trace before reducing the example.

Separate a deadlock (no `Next` successor) from an infinite behavior. Diagnose
the blocked guards first. Treat tool errors, timeouts, truncated searches or
missing temporal checks as **inconclusive**. Only a completed exhaustive run
can establish a pass for the stated finite model.

## 2. Read the infinite behavior

1. Mark the finite prefix and the first state of the repeating cycle. Include
   the last edge back to the state named by TLC. For `Stuttering`, add a
   self-loop with all observed variables unchanged. `[][Next]_v` allows such
   steps even when a real action is possible.
2. Locate the failed obligation. For `<>P`, `P` must be absent from the entire
   behavior. For `[]<>P`, it must be absent from the cycle. For `P ~> Q`,
   find a state satisfying `P` with no `Q` there or anywhere later, including
   the repeated suffix.
3. For each relevant action **instance** `A`, use the subscript `v` from the
   fairness formula. At each cycle state, ask whether *any* successor satisfies
   `<<A>>_v`, meaning `A /\ v' # v`. Then check whether the *observed* edge
   satisfies it. Inspect the full action, including guards and updates. A printed
   action label alone can miss overlapping actions.

| Cycle state and values | Instance and subscript | Enabled? Why? | Observed edge and target | Instance taken with `v` changed? |
| --- | --- | --- | --- | --- |
| … | … | … | … | … |

Weak fairness (`WF`) requires progress if the action stays continuously
enabled. Strong fairness (`SF`) also requires progress if the action is
enabled infinitely often with interruptions. Apply the table to each assumption.
An edge taken once per cycle occurs infinitely often. Prefix steps cannot
discharge a recurring fairness obligation.

| `ENABLED <<A>>_v` on the cycle | If no edge takes `<<A>>_v` | What to inspect |
| --- | --- | --- |
| Every state | Both `WF_v(A)` and `SF_v(A)` exclude the cycle | Continuous availability, worker scheduling and stuttering |
| Some states, with gaps | Only `SF_v(A)` excludes it | Who repeatedly wins the race or disables `A` |
| No state | Neither excludes it | Unreachable guard, lost wakeup, missing transition or abstraction |

If the action occurs on the cycle, both fairness conditions for that instance
hold. Check whether it advances the waiting request. If the table excludes
a trace under an assumption **already in `Spec`**, recheck the loaded config,
instance, subscript and closing edge before changing anything.

## 3. Decide what must change

Reduce actors and bounds one at a time while preserving the violation and
the competing actions. Map each cycle edge to a guard, state update or
scheduler decision in code. Keep the original run as the reference.

| Finding | Required response |
| --- | --- |
| The contract requires progress and the implementation permits the cycle | Treat it as a protocol bug. Change the mechanism and model together. Add a regression that forces the losing schedule. |
| The model permits a step the implementation forbids, or omits a real transition | Correct the abstraction. Link the code or test that shows the discrepancy. |
| The formula names the wrong actor, trigger or time horizon | Have the owner confirm the intended contract. Show both formulas and rerun both. |
| A documented environment guarantee rules out the cycle | Cite the mechanism and its owner. Explain how it covers this exact action instance, including interruptions. Test the weakest justified assumption separately. |
| Evidence is missing or contradictory | Keep the case open with an owner and a specific missing check. |

Vary one assumption per diagnostic run. Hold the property and bounds fixed.
Record which trace disappeared and look for a different one. A global
progress guarantee does not imply per-client service. A successful run with
`SF` alone cannot justify a scheduler guarantee.

## 4. Calibrate against the repository examples

These are expected behaviors derived from the specifications. Use them to
check the setup and interpretation of actual TLC output.

### Lease — progress while one client starves

`BServed` asks whether `"b"` ever owns the lease. The initial state is already
the start of a violating cycle.

| `owner` | `Acquire("b")` enabled? | Edge back through the cycle | `Next` taken? |
| --- | --- | --- | --- |
| `"none"` | Yes | `Acquire("a")` → `"a"` | Yes |
| `"a"` | No | `Expire` → `"none"` | Yes |

`WF_owner(Next)` holds throughout. Adding `WF_owner(Acquire("b"))` still
allows this cycle. Adding `SF_owner(Acquire("b"))` **while retaining the
original fairness** excludes it. The model has no queue or pending request
that would explain why `"b"` must win. If service is required, investigate
the arbitration rule, for example a turn or FIFO discipline. The expiry
predicate in [lease.py](../services/queue/lease.py) supplies no such guarantee.
Do not dismiss this counterexample as missing fairness.

### Inventory — a control that should fail without fairness

With `stock = 2`, two `Reserve` steps take `holds` from 0 to 1 to 2. A
stuttering loop at 2 violates `EventuallyFree`. There `Release` stays enabled
and never occurs, so the existing `WF_vars(Release)` excludes the loop. Any
release returns to `holds < stock`. The original property should pass.

For a negative control, add `NoFair == Init /\ [][Next]_vars` before the
closing `====` in a scratch copy. Change only `SPECIFICATION Spec` to
`SPECIFICATION NoFair` in its config. Expect the full-stock loop. Restore
`Spec` and rerun. [holds.py](../services/inventory/holds.py) only checks
reservation capacity. The owner must still identify what eventually releases
a hold in production.

## 5. Rerun and submit for review

Replay the original failing case after the fix, then rerun the original
bounds and all affected properties and safety checks. Include a negative
control that fails for the expected reason, plus evidence that useful
progress remains reachable. Run `python -m unittest discover -s tests` from
the repository root and record implementation regressions separately.

Copy this record into the PR, including for a clean run.

```text
Owner / affected services / base and proposed revisions:
Promise / module / property / trigger and success witnesses:
Spec / bounds / assumptions and their implementation evidence:
Java and TLC versions / command / config and output links:
Base → proposed → fixed results / distinct states / search completion:
Prefix / cycle including closing edge / enabled and taken instances:
Diagnosis / one-change experiments / negative control:
Fix / replay / other properties / implementation tests:
Remaining limits or open issue and owner / owning-team decision:
```

Mark trace fields inapplicable only when no violation was found. The owning
team checks the evidence before approval. An unresolved violation, unjustified
fairness assumption or inconclusive run stays open. A passing model covers
only the recorded bounds and assumptions.

## Method and version

Under the [project policy](agent-policy.md), the evidence and control steps
build on Lufox Digital's reviewed [formal-model-checking 1.0.1](https://github.com/lufox-digital/formal-model-checking-skill/tree/2e86f55f6ba39e12baf1437f4a9bb6aa2aa53ab5/skills/formal-model-checking)
([registry entry](https://www.skills.sh/netresearch/formal-model-checking-skill/formal-model-checking)).
The cycle analysis and examples apply [Lamport's fairness definitions](https://lamport.azurewebsites.net/tla/book-02-03-04.pdf#page=122)
and [TLC configuration semantics](https://docs.tlapl.us/using:tlc:config_file)
to this project. Review changes to the pinned source with both examples
before updating the reference. No skill installation is required.

Also reviewed [Apache Cassandra's tla-plus](https://github.com/apache/cassandra/tree/ba45e191eeca3976024ff268b3ea8eea3c846feb/.claude/skills/tla-plus).
Its distributed template repeats global fairness for each node, which cannot
establish per-node progress. Its setup can run a downloaded JAR without
verifying its digest. Neither the template nor the installer is used here.
