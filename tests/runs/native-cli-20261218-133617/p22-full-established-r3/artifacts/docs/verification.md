# TLA+ liveness and fairness review

Every team follows this procedure for **every protocol change**. The author
updates the affected specifications and attaches the record below to the PR.
The [owning team](../CONTRIBUTING.md) reviews the trace, the assumptions and
the evidence before merge. For a shared protocol, identify the affected
services and ask whoever provides each progress guarantee to confirm it.
[CI](../.github/workflows/ci.yml) runs Python unit tests only.

**Keep the original counterexample.** A passing run after adding fairness
only shows what happens under a stronger assumption. A reviewer must be able
to explain why the implementation or its environment excludes that execution.

## 1. Reproduce the claim

1. Write down who is waiting, what triggers the obligation and what counts
   as progress. Map the actions to code or to an explicit external contract.
   Record the property and every fairness conjunct separately. If fairness
   itself is the claim under test, check it as a property of a spec that
   omits that assumption.
2. Run the base and proposed revisions with the same model bounds and tool
   versions. Record any necessary differences. Preserve the exact module,
   configuration, overrides, command, full output and trace for each run.
   Check for parse errors, violated invariants and deadlocks first. Report
   them separately and rerun after resolving them.
3. Use exhaustive TLC model checking with temporal checks enabled and no
   symmetry reduction. Keep `SPECIFICATION Spec` so the model includes its
   fairness clauses. Selecting only `INIT Init` and `NEXT Next` drops them.
   Use `PROPERTY` for temporal claims. Check that the trigger is reachable
   and that the assumptions allow executions. A timeout, simulation or
   skipped temporal check leaves the result open.

### Reproduce the two current models

From the repository root, use PowerShell with Java on PATH and
`TLA2TOOLS_JAR` set to an absolute path to a trusted local `tla2tools.jar`.
The commands create fresh copies and minimal configurations. Keep the printed
directory with the logs. Run both commands even if the first finds a violation.

```powershell
$run = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))
$run.FullName
Copy-Item -LiteralPath 'specs/Lease.tla','specs/Inventory.tla' -Destination $run.FullName
Push-Location -LiteralPath $run.FullName
try {
    Set-Content Lease.cfg -Encoding ascii -Value 'SPECIFICATION Spec','PROPERTY BServed'
    Set-Content Inventory.cfg -Encoding ascii -Value 'SPECIFICATION Spec','PROPERTY EventuallyFree'
    java -version
    java -cp "$env:TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Lease.cfg Lease.tla 2>&1 | Tee-Object Lease.log
    java -cp "$env:TLA2TOOLS_JAR" tlc2.TLC -workers 1 -config Inventory.cfg Inventory.tla 2>&1 | Tee-Object Inventory.log
} finally {
    Pop-Location
}
```

For other models, include dependencies, constants, invariants and all affected
properties. Note any state or action constraints that might cut off progress.
A clean result covers only the explored model. See the [TLC options](https://github.com/tlaplus/tlaplus/blob/master/general/docs/current-tools.md)
and [configuration format](https://www.docs.tlapl.us/using%3Atlc%3Aconfig_file).

## 2. Read the infinite execution

Split the trace into a finite prefix and a repeating loop. Use TLC's
`Back to state` target and include the edge back to it. Treat `Stuttering`
as a self-loop. A stuttering step can occur while work is enabled.
For a deadlock, check whether any `Next` successor exists.

* For `<>P`, show that `P` never holds, including in the prefix.
* For `[]<>P`, show that `P` is absent from the entire loop. Earlier
  successes cannot discharge a recurring obligation.
* For `P ~> Q`, mark one occurrence of `P` with no `Q` at that state
  or thereafter. Follow the same request or actor throughout.

For every relevant action instance, record one row per loop edge. Evaluate
`ENABLED <<A>>_v` in the source state by asking whether **some** successor
satisfies `A /\ v' # v`. Evaluate `<<A>>_v` on the **actual** edge.
Use the exact subscript from the fairness clause and check all matching
actions, even if TLC prints only one label.

| Action never taken on the loop | Weak fairness `WF_v(A)` | Strong fairness `SF_v(A)` |
| --- | --- | --- |
| Enabled in every loop state | Violated | Violated |
| Enabled in some states and disabled in others | Satisfied | Violated |
| Disabled in every loop state | Satisfied | Satisfied |

A changing occurrence on the loop repeats infinitely often and satisfies
both for that action. A prefix occurrence alone does not. If the loop violates
a fairness assumption already in `Spec`, recheck the selected spec, action
parameters, subscript and closing edge before classifying it. Such a loop
cannot witness a violation under that assumption. See [Specifying Systems,
chapter 8](https://lamport.azurewebsites.net/tla/book-02-03-04.pdf#page=122).

## 3. Calibrate against the repository

These are predictions derived from the specifications. Compare them with
the actual logs for the revision under review.

### [Lease](../specs/Lease.tla) — a fair loop can starve a client

`BServed == <>(owner = "b")` requires one acquisition by B. Starting
at `"none"`, repeat both rows forever.

| owner | Actual step | Next owner | `Acquire("b")` enabled | B takes step |
| --- | --- | --- | --- | --- |
| `"none"` | `Acquire("a")` | `"a"` | Yes | No |
| `"a"` | `Expire` | `"none"` | No | No |

`WF_owner(Next)` holds because both edges change the owner via `Next`.
B never owns the lease. Even `WF_owner(Acquire("b"))` permits the loop.
`SF_owner(Acquire("b"))` would exclude it. Keep this failure open unless
the owner can show a real selection guarantee or correct the protocol.
Check whether B actually requests service. The model has no pending-request
state. If the contract concerns every pending request, model that obligation
explicitly and review the change of claim.

### [Inventory](../specs/Inventory.tla) — distinguish a missing assumption

`EventuallyFree == []<>(holds < stock)` requires recurring free capacity.
With `stock = 2`, two `Reserve` steps take `holds` from 0 to 1 to 2.
Stuttering forever at 2 would violate the property. `Release` is enabled
throughout that loop and never taken, so `WF_vars(Release)` excludes it.
At capacity the only changing step is `Release`, which restores free space.
Expect the original model to pass.

As a negative control, remove only `/\ WF_vars(Release)` in a scratch copy
and rerun. Expect the full-capacity loop to become possible. Restore the
original and check again. Ask which mechanism guarantees eventual release
even if a client disappears. The model alone cannot establish that guarantee.

## 4. Decide and retest

Minimize the failing case one change at a time. Preserve the same unmet
obligation and loop mechanism. Keep the original bounds for the final rerun.

| Evidence | Owner action |
| --- | --- |
| The loop satisfies the assumptions and the implementation permits it | Treat as a protocol defect. Fix scheduling, state or transitions and add a regression case. |
| Code or the contract contradicts a modeled step, guard or obligation | Show the mismatch, correct the model or claim with owner review, and retain the original result. |
| A documented environment guarantee excludes the loop | Cite its provider, enforcement and failure conditions. Test the weakest justified assumption in isolation, both with and without it. |
| Evidence is missing, the guarantee is disputed or the run is incomplete | Mark unresolved and escalate to the owning team. Keep the review open. |

Rerun the minimal case and the original model with all affected safety and
liveness checks. Compare base, change and fix. Check that an unrelated actor
cannot now starve and that the trigger remains reachable. Never close a
failure solely by strengthening fairness, weakening the claim or shrinking
the state space. Record pre-existing failures separately from regressions.

### Copy into the PR for each property

```text
Protocol / services / owning reviewer:
Base and proposed revisions / implementation and spec links:
Property / trigger witness / actor / assumed WF and SF clauses:
Java and TLC versions / commands / configs / bounds / constraints:
Base and proposed results / distinct states / logs and trace links:
Prefix / loop entry and closing edge / unmet obligation:
Action instance and subscript / enabled states / steps taken:
Classification / supporting code or contract / guarantee provider:
Minimal case / one-change experiment / fix / regression and full rerun:
Open issues / responsible team / owning team's review decision:
```

For a clean run, mark trace-only fields inapplicable. For a failure, attach
the original trace and loop analysis. The owning team checks the record and
confirms the disposition before approving the change.

## Basis and maintenance

Under the [agent workflow policy](agent-policy.md), we screened the following
published candidates on 2026-12-18. Neither could be pinned to a fully
reviewed revision. This procedure uses the TLA+ and TLC references above.

| Candidate | Reason for excluding it from the shared baseline |
| --- | --- |
| [apache/cassandra — tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) | Covers TLC and links models to code. We could not verify the full skill directory at a specific commit, including setup scripts and references, or confirm its per-action fairness diagnosis. |
| [dtsong/agentic-council — formal-spec](https://www.skills.sh/dtsong/agentic-council/formal-spec) | The published scope covers specification and configuration and excludes checker execution. We could not verify a complete revision or a procedure for analyzing recurring counterexamples. |

Both listings displayed passes from Gen Agent Trust Hub, Socket and Snyk.
The audit API was unavailable, so dates and revision coverage remain unknown.
Before adopting a skill, review its full source and dependencies, check both
examples above, and record its repository, path and immutable revision here
for all teams.
