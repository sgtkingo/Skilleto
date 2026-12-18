# TLA+ verification for every protocol change

The author updates the affected modules in [specs/](../specs/), runs the
checks below on the base and proposed revisions, and attaches the record at
the end of this page. The owning team reviews the trace and the assumptions
before merge. [CI](../.github/workflows/ci.yml) runs Python unit tests only.

**Keep the original guarantee and fairness assumptions fixed during diagnosis.**
If a stronger assumption makes a counterexample disappear, that tells us
which executions it excludes. We still need evidence that the deployed
protocol excludes them.

## 1. Reproduce the check

Map each requirement to a named property and its exact formula. Record which
participant needs to make progress, what triggers the obligation and what
discharges it. List the actions, failures, retries and scheduling guarantees
the model includes or omits. Record the finite bounds and every constraint
with the behavior it removes.

Use the same Java and TLC versions for both revisions. In a separate scratch
directory for each revision, copy the modules and any imports. For the current
models, create these two plain-text files next to their respective modules.

**Lease.cfg**

~~~text
SPECIFICATION Spec
PROPERTY BServed
CHECK_DEADLOCK TRUE
~~~

**Inventory.cfg**

~~~text
SPECIFICATION Spec
PROPERTY EventuallyFree
CHECK_DEADLOCK TRUE
~~~

Use `SPECIFICATION Spec` so TLC includes the fairness conjuncts.
Selecting only `INIT Init` and `NEXT Next` drops them. Add each affected temporal
property under `PROPERTY` and state invariants under `INVARIANT`. Keep symmetry
reduction off for liveness checks.

In PowerShell, set `$env:TLA2TOOLS_JAR` to the absolute path of a trusted local
`tla2tools.jar`. Run each affected model from its scratch directory. Keep both
logs and the exit codes, even when the first check fails.

~~~powershell
java -cp "$env:TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Lease.cfg Lease > Lease.log 2>&1
$LASTEXITCODE
java -cp "$env:TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Inventory.cfg Inventory > Inventory.log 2>&1
$LASTEXITCODE
~~~

Confirm that the intended property was checked, a state-changing step is
reachable and the obligation can actually arise. For a conditional guarantee,
show a reachable trigger. Distinguish tool errors, timeouts, invariant failures
and unexpected deadlocks from temporal violations. Resolve or report them
separately. An incomplete run or vacuous check leaves liveness **inconclusive**.

## 2. Read the infinite behavior

1. In the raw TLC log, mark the finite prefix and the repeating loop.
   `Back to state k` closes the last edge to state k. For `Stuttering`, draw a
   self-loop on the final state. A stuttering step can occur even when an
   action is enabled. Check for deadlock separately.
2. Locate the unmet obligation. For `<>P`, P must be absent from both prefix
   and loop for a violation. For `[]<>P`, P must be absent throughout the loop.
   For `P ~> Q`, identify an occurrence of P with no Q at or after it.
3. For each relevant action **and participant**, fill in one row per loop
   edge, including the closing edge. Use the actual subscript v from the spec.

| State and values | Action A | Is `ENABLED <<A>>_v` true here? | Next state and changes | Does this edge satisfy `<<A>>_v`? |
| --- | --- | --- | --- | --- |
| Lease, owner = "none" | Acquire("b") | Yes | owner becomes "a" | No |
| Lease, owner = "a" | Acquire("b") | No | owner returns to "none" | No |

Enabled means some successor satisfies A and changes v. Test the actual
edge against the full action predicate, including its updates. A label alone
can miss overlapping actions. A step leaving v unchanged cannot count.

## 3. Decide whether the loop satisfies fairness

Weak fairness (`WF`) requires progress when an action stays enabled.
Strong fairness (`SF`) also requires progress when the action becomes
enabled infinitely often with gaps. Apply the table to each action separately.
An edge taken once per loop occurs infinitely often. Prefix steps cannot
discharge a recurring fairness obligation.

| Occurrence of a state-changing A on the loop | Enabled on the loop | `WF_v(A)` | `SF_v(A)` |
| --- | --- | --- | --- |
| At least once | At its source | Satisfied | Satisfied |
| Never | Every state | Violated | Violated |
| Never | Some states, with gaps | Satisfied | Violated |
| Never | No state | Satisfied | Satisfied |

If a loop violates fairness already assumed in `Spec`, it cannot witness
failure under that specification. Recheck the selected configuration,
action parameters, variable tuple and closing edge. Distinguish a fairness
formula checked as a property from one assumed in the specification.

### Two checks against the current models

**[Lease](../specs/Lease.tla) — starvation despite progress.**
From `"none"`, repeat `Acquire("a")` then `Expire`. Every edge satisfies
`Next`, so `WF_owner(Next)` holds. Yet `BServed == <>(owner = "b")`
fails. The two rows above show why even `WF_owner(Acquire("b"))` permits
this loop. `SF_owner(Acquire("b"))` would exclude it. Check whether the
arbiter actually guarantees service across intermittent opportunities.
Without that evidence, keep the starvation finding open and investigate
the selection policy. The model has no pending-request variable. It checks
only that b acquires the lease at least once.

**[Inventory](../specs/Inventory.tla) — a useful negative control.**
With `stock = 2`, two `Reserve` steps reach `holds = 2`. Stuttering there
forever would violate `EventuallyFree == []<>(holds < stock)`. But
`Release` is continuously enabled and `WF_vars(Release)` excludes that loop.
Every release from full capacity restores a free slot. Expect no violation
in the current model. For a negative control, change only the scratch copy to
`Spec == Init /\ [][Next]_vars`. Expect the full-state stutter to become possible.
Restore the original assumption and rerun. Verify that the service really
guarantees release. This property says nothing about which hold is released.

The [lease expiry test](../tests/test_queue.py) checks a time boundary.
The [inventory test](../tests/test_inventory.py) checks admission at capacity.
Neither establishes a scheduling or release guarantee.

## 4. Resolve and review

- **Protocol defect.** If the execution is possible under the agreed contract,
  fix the protocol and its model. Preserve the failing case as a regression.
  An action that stays disabled needs a change to its enabling conditions or
  the path to them. Stronger fairness on that action cannot enable it.
- **Model or configuration defect.** Show the first divergence from the
  implementation or requirement. Correct the guard, transition, property or
  configuration and retain the original trace for comparison.
- **Missing environment guarantee.** Identify the component that enforces
  progress, cite its contract and implementation, and explain why it applies
  to this participant under the modeled failures. Have the owner review the
  weakest sufficient assumption. Change one assumption per diagnostic run.
  Without evidence, record the issue as unresolved.

Rerun the original case and all affected properties after the fix. Compare
the same bounds first, then increase a relevant bound where feasible. Explain
any change of scope. Report existing failures separately from regressions.
The reviewer checks the loop independently and records a disposition for
each finding. Keep unresolved failures and inconclusive runs visible. Never
mark them as passing because a diagnostic variant passed.

### Pull request record

~~~text
Base and proposed revisions, owning team, reviewer:
Requirement, module, formula, trigger and evidence of reachability:
Java/TLC versions, command, exact .cfg, bounds, constraints, omissions:
Fairness per action and participant, supporting contract or code:
Base and proposed results, exit codes, state counts, raw log links:
Failing prefix, loop entry, closing edge, enabled/taken rows:
Classification, evidence, fix or open issue and owner:
Regression case, rerun results, remaining limits, reviewer decision:
~~~

For a completed check without a violation, report “no counterexample found
within these bounds” and mark the trace fields inapplicable.

## Method and version

Under the [project policy](agent-policy.md), this procedure adapts
[younes-io/agent-skills, tla-check v0.1.8](https://github.com/younes-io/agent-skills/tree/928ac54d1dc16b3f55965fae640905f7f06a93a8/skills/tla-check)
for scope, reproducibility, vacuity checks and reruns. The source review on
2026-12-18 covered the instructions, agent metadata, reference and both
scripts. The skills.sh listing and registry audit were unavailable. No skill
installation is required.

Use the raw trace because the [v0.1.8 converter](https://github.com/younes-io/agent-skills/blob/928ac54d1dc16b3f55965fae640905f7f06a93a8/skills/tla-check/scripts/tlc_check.sh)
builds edges from consecutive state messages. [TLC reports loop returns and
stuttering separately](https://github.com/tlaplus/tlaplus/blob/7c00e6c4f31e587b17fdd8a9a619ddd150d2bd6e/tlatools/org.lamport.tlatools/src/tlc2/output/EC.java).
The loop test follows [Lamport's explanation of weak and strong fairness](https://lamport.azurewebsites.net/tla/tutorial/session9.html).
See also the [TLC configuration reference](https://docs.tlapl.us/using:tlc:config_file).
