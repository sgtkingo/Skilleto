# Liveness and fairness counterexample triage (TLA+)

Status: shared procedure, mandatory for every team.
Applies to: every change that touches a protocol, i.e. every change to `specs/*.tla`
or to the service code those specs model (see CONTRIBUTING.md).
Owner of this document: architecture board. Changes to it need board review.

## Why this exists

Each team used to triage liveness counterexamples its own way. Last quarter the
resulting notes contradicted each other, and two real liveness bugs were closed
as "missing fairness" by adding a `WF`/`SF` conjunct until TLC went green. This
procedure replaces all team-specific triage notes. Its central rule:

> **A fairness conjunct is a claim about the implementation, not a setting of
> the model checker.** You may add or strengthen fairness only when you can point
> to the code mechanism that guarantees it. Otherwise the counterexample is a
> real bug (or the property is wrong), and it is triaged as one.

## Skill basis (required by docs/agent-policy.md)

No published skill is used as the basis of this procedure. Candidates checked on
2026-12-12 via skills.sh (web search of the listings plus read-only inspection of
source repositories; the `npx skills` CLI was not run):

| Candidate | Source | Result |
| --- | --- | --- |
| `tla-plus` | [apache/cassandra](https://www.skills.sh/apache/cassandra/tla-plus), `.claude/skills/tla-plus`, branch `trunk`, SKILL.md `version: "1.0.0"` | Rejected, fit LOW. General TLA+/PlusCal authoring and TLC runner. Its only liveness-counterexample guidance is "Check fairness settings. Add `WF_vars` or `SF_vars`", which is the exact failure mode described above. It has no way to tell real bugs from missing-fairness cases. Its runner is bash scripts plus a `tla2tools.jar` download, which is a poor fit for Windows workstations. |
| `tla-precheck` | [kingbootoshi/tla-precheck](https://www.skills.sh/kingbootoshi/tla-precheck), `skills/tla-precheck`, branch `main` | Rejected, fit LOW. TypeScript DSL that generates TLA+ ("You do NOT write `.tla` files"). It does not mention liveness, fairness or lasso traces, and it needs npm/Java tooling. |
| `tla-specification` | [melodic-software/claude-code-plugins](https://www.skills.sh/melodic-software/claude-code-plugins/tla-specification) | Dropped as a stale listing. The skill directory does not exist on `main`. The plugin now has `chart`, `setup` and `specify` skills, and its README does not cover liveness or fairness. |

Because none of these was proposed for installation, none got a full security
review. Re-check when a skill aimed at liveness/fairness diagnosis is published.
If one passes review, rebase this procedure on it and pin its version here.

## 1. Prerequisites for every spec

Before a liveness result counts as evidence, each spec under `specs/` must have:

1. **A `.cfg` file next to it** that uses `SPECIFICATION Spec` and lists each
   liveness property under `PROPERTY`. **Never use `INIT`/`NEXT` for liveness
   runs.** That form drops every fairness conjunct, so all liveness results
   become meaningless. (As of this writing, `specs/Lease.tla` and
   `specs/Inventory.tla` have no `.cfg` files yet.)
2. **A fairness justification table** in a comment directly above `Spec`. It
   needs one row per `WF`/`SF` conjunct:

   ```tla
   (* FAIRNESS JUSTIFICATION
      | Conjunct              | Mechanism in code                    | Evidence                   |
      | WF_vars(Release)      | services/inventory/<file>:<function> | tests/<test>, ops alert X  | *)
   ```

   A conjunct without a row (or with "assumed"/"TBD") fails review.
3. **A pinned TLC version.** Record the `tla2tools.jar` version in the PR, and
   use the same version in the reproduction.

## 2. Run configuration checks (before reading any trace)

A counterexample, or a passing run, is only trusted if all of these hold:

| Check | Why |
| --- | --- |
| `SPECIFICATION Spec` (not `INIT`/`NEXT`) | Otherwise the run has no fairness at all. |
| No `SYMMETRY` in liveness runs | TLC's liveness checking is not sound under symmetry. It can miss violations or report false ones. |
| No `VIEW` in liveness runs | Same reason: states are merged in a way that breaks the lasso. |
| `CONSTRAINT` / `ACTION_CONSTRAINT` used only if necessary, and stated in the record | A state constraint cuts behaviors off at the boundary. That can produce spurious lassos or hide real ones. Re-run without it (or with a larger bound) before you conclude anything. |
| Property is non-vacuous | Check that the property fails on a deliberately broken variant, for example with the progress action removed. A property that cannot fail proves nothing. |
| Deadlock reporting is on unless termination is intended | Termination is stuttering forever. If termination is intended, say so and state the liveness property in a way that accounts for it. |

## 3. Read the counterexample

TLC reports `Temporal properties were violated` and prints a behavior that ends
in one of two ways:

- **`Back to state N`**: a *lasso*. States 1..N-1 are the prefix, and states
  N..end form a cycle that repeats forever.
- **`Stuttering`**: the system stops changing forever in the last state.

Write down:

- the **cycle states** (or the single stuttering state);
- the **progress actions**: the subactions of `Next` that would make the
  violated property true, or move toward it, if they were taken;
- for each progress action `A`, where `ENABLED <<A>>_vars` holds within the
  cycle: in **all** cycle states, in **some**, or in **none**. Use the
  `<<A>>_vars` form: an action that is enabled but only stutters does not count.

## 4. Classify (decision procedure)

Apply the first matching case. Each case has a fixed outcome. Teams must not
reinterpret them.

| Case | Observation in the cycle | Can fairness fix it? | Classification |
| --- | --- | --- | --- |
| **C0** | A run-configuration check from §2 failed | n/a | `INVALID RUN`: fix the configuration and re-run. |
| **C1** | No progress action is ever enabled | No, no fairness condition can force a disabled action | `REAL BUG` (protocol cannot make progress) or `WRONG PROPERTY`. Fairness must not be touched. |
| **C2** | A progress action is enabled in **every** cycle state (or in the stuttering state) but never taken | Yes, `WF` on that action | `FAIRNESS CANDIDATE (WF)`. Go to §5. |
| **C3** | A progress action is enabled in **some** cycle states only | `WF` does **not** help. Only `SF` does. | `FAIRNESS CANDIDATE (SF)`. Go to §5, using the stricter evidence bar. |

Notes:

- Fairness is assigned per action and per process. A `WF_vars(Next)` conjunct
  only guarantees that *something* happens. It never prevents one client from
  starving, so it is never accepted as a fix for per-client starvation.
- Fairness may only be put on subactions of `Next`, which keeps the spec
  machine-closed. Fairness on an action outside `Next` fails review.
- Check the subscript: `WF_v(A)` with an `A` that never changes `v` has no
  effect.

## 5. Fairness candidate: justify or treat as a bug

For C2/C3, the fairness change is allowed **only if** the PR names the
implementation mechanism and the evidence for it:

| Needed fairness | Acceptable mechanisms (examples) | Not acceptable |
| --- | --- | --- |
| `WF` (continuously enabled ⇒ eventually taken) | Retry loop with no give-up path, timer/TTL that always fires, a dedicated worker always polling | "The scheduler usually runs it", "in practice it happens" |
| `SF` (enabled infinitely often ⇒ eventually taken) | FIFO queue, ticket/turn-based grant, aging priority, fair lock | Random backoff, "the client keeps retrying" against an unfair lock |

If the mechanism does not exist, the classification becomes `REAL BUG`. The
fix then goes into the protocol and the code (e.g. add a waiting queue), and the
spec models that mechanism. Adding the fairness conjunct alone is not a fix.
Switching from `WF` to `SF` always counts as a protocol change and needs the
same evidence.

A **passing** run whose result depends on a fairness conjunct without a
mechanism is also a finding: `UNJUSTIFIED FAIRNESS`. It blocks the change in
the same way a counterexample does.

## 6. Verify the fix

1. Re-run with the same pinned TLC version and configuration. The property
   must pass.
2. **Necessity check:** remove the new or changed fairness conjunct (or the
   protocol fix) and confirm the original counterexample comes back. This shows
   the change is what makes the property hold.
3. If fairness was added, run safety invariants again. A spec change for
   liveness must not weaken safety.

## 7. Record in the PR (required template)

```text
Spec / property:        specs/<Module>.tla / <Property>
TLC version, cfg:       <version>, <cfg file>; symmetry/view/constraints: none | <stated>
Trace shape:            lasso (back to state N) | stuttering at state N
Cycle states:           <list>
Progress actions:       <A>: enabled in all | some | none cycle states
Classification:         INVALID RUN | REAL BUG | WRONG PROPERTY | FAIRNESS CANDIDATE (WF|SF) | UNJUSTIFIED FAIRNESS
Mechanism (if fairness): <file:function> + <test/ops evidence>
Fix:                    <protocol/code change | fairness conjunct | property change + rationale>
Necessity check:        counterexample reappears without the fix: yes/no
Reviewers:              owning team + one reviewer from another team
```

Any change that adds, removes or strengthens a `WF`/`SF` conjunct, or that
weakens a liveness property, needs a reviewer from a team other than the owner.

## 8. Worked examples from this repository

These are hand-derived from the current specs and have **not been confirmed by
a TLC run yet**. Confirm them once the `.cfg` files exist.

### `specs/Lease.tla`, property `BServed == <>(owner = "b")`

- `Spec` has only `WF_owner(Next)`. `<<Next>>_owner` is enabled in every state,
  so any non-stuttering behavior satisfies it.
- Expected counterexample: the lasso `owner = "none"` → `owner = "a"` →
  back to state 1 (client `a` keeps reacquiring the lease).
- Progress action `Acquire("b")` is enabled in the `"none"` state only, so it is
  enabled in **some** cycle states → **C3**. `WF_owner(Acquire("b"))` would not
  help. Only `SF` would.
- Mechanism check: `services/queue/lease.py` implements expiry only
  (`lease_active`). It has no waiting queue or fair grant, so nothing justifies
  `SF`.
- **Classification: `REAL BUG`** (starvation of `b`). Fix it in the protocol
  (e.g. model and implement a FIFO waiter queue), or the owning team documents
  that starvation is acceptable and changes the property (`WRONG PROPERTY`).
  Adding `SF_owner(Acquire("b"))` on its own is the forbidden "fix".

### `specs/Inventory.tla`, property `EventuallyFree == []<>(holds < stock)`

- With `WF_vars(Release)` the property is expected to **pass**. In the state
  `holds = 2`, `Release` is continuously enabled, so the behavior cannot stay
  there forever.
- Necessity check: without `WF_vars(Release)`, stuttering at `holds = 2` is
  a counterexample. So the pass depends entirely on that conjunct.
- Mechanism check: `services/inventory/holds.py` has only `can_reserve`.
  No release timeout or TTL is visible.
- **Classification: `UNJUSTIFIED FAIRNESS`** until the owning team names the
  mechanism that always releases holds (and adds a test for it), or implements
  one.

## 9. Not covered yet (follow-ups)

- CI (`.github/workflows/ci.yml`) runs only the unit tests. TLC is not run on
  protocol changes. Adding a TLC job with the pinned version is recommended,
  and it needs its own decision on tooling and downloads.
- `.cfg` files for both specs (§1.1) and fairness justification tables (§1.2).
