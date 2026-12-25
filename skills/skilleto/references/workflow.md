# Decision workflow

## Assess before acquiring

Preserve the user's original objective, acceptance criteria, workspace and
authorization. Resolve terse invocation from conversation/project context. If
no objective exists, ask for it only; discovery has nothing to match yet.

List at most 3–5 capability needs, not a multi-agent execution graph. Inspect
the host skill inventory, available tools and relevant repository context.
Inspect project-local skill paths where necessary; use `npx skills list` only
if CLI execution is already authorized (see [discovery.md](discovery.md)). An
installed skill that cannot load is not a currently available capability.
For ordinary work, reuse an adequate global skill if available. Identify
it as global when reporting reuse. Do not copy it or add it to the project
manifest. Explicit [project sync](project-skills.md) checks local copies.

Ask whether existing tools and instructions can meet the acceptance criteria.
A complex task alone is not proof of a gap. State the concrete expected
improvement of any proposed skill. Prefer direct work or an installed
equivalent when benefit is marginal. No online check is needed for this exit.

## Choose the search mode

Choose a mode only after confirming a material gap. A small task in a large
project still exits with `NO_INSTALL` or `REUSE_EXISTING` and no search.

| Mode | Use when | Order |
| --- | --- | --- |
| `quick` (default) | New or small project, narrow task, or unclear case | Independent work, then search |
| `full` | The project is established (existing code with tests, build or conventions) **and** the gap affects several parts of it or recurring work; or the user asks for a full search | Search, then work |

An explicit user request for a quick or full search overrides this choice. A
bare `Use Skilleto` or a request to find a skill does not select `full`. Size
alone does not either. State the chosen mode and reason in the report.

In `quick` mode, split the task into work that existing capabilities can
complete and work that depends on the missing one. Complete and save the
independent part before any online discovery, including web searches. An
outline or a promise is not a deliverable. Search immediately only if nothing
independent exists, such as when finding a skill is the sole objective.

The mode changes how many candidates are reviewed, never how thoroughly an
installation proposal is reviewed. Limits are in [discovery.md](discovery.md).

## Know when to stop

In both modes, stop searching when a suitable candidate has passed review, the
mode's limits are reached, or no candidate remains. Then:

1. Report a candidate whose review was cut short as an **unreviewed lead** with
   risk `UNKNOWN` and what remains to check. Never propose installing it. If
   only such leads remain, the decision is `NO_INSTALL`.
2. Finish the original task with available capabilities. This matters most in
   `full` mode, where the work comes after the search.
3. Offer to continue the search. Do not raise a limit or switch from `quick` to
   `full` without the user's request.

## Outcomes and stop conditions

Select exactly one **current** decision. Other statuses describe evidence or
execution; they are not additional decisions.

| Decision | Use when | Continue with |
| --- | --- | --- |
| `NO_INSTALL` | Native capabilities suffice, benefit is marginal, or bounded search found no useful match or only unreviewed leads | Original task with available tools |
| `REUSE_EXISTING` | An adequate installed skill exists; acquisition is unnecessary | Use it if available, otherwise give a refresh step and fallback |
| `RECOMMEND` | A useful candidate is identified, but consent, tooling or activation is pending/unavailable, including declined consent | Explain the constraint; do independent work |
| `INSTALL_APPROVED` | Reviewed candidate and exact install are authorized | Scoped provisioning and verification |
| `BLOCK` | Candidate is unsafe, unreviewable, unknown, or violates the policy | Reject that candidate; continue safely |

`INSTALL_APPROVED` records authorization, not success. It may have provisioning
`failed` or activation `refresh required`. `BLOCK` concerns the unsafe
acquisition, not permission to abandon the user's task. If a safe alternative
is selected later, report the new current decision and retain the rejection
reason in candidate evidence.

After assessment, use [discovery.md](discovery.md) only for a true gap, in the
search mode selected below and within its limits.
Use [semantic-matching.md](semantic-matching.md), then the
[security gate](security-policy.md), then [provisioning](provisioning.md).
Do not install several skills speculatively; explain why each is necessary.

Stop acquisition when existing capabilities suffice, the search budget is
exhausted, no relevant result exists, content cannot be reviewed, risk blocks
installation, consent is absent/declined, tools are unavailable, or an install
fails. Do not loop through equivalent queries, broaden permissions, switch
registries or treat repeated failures as authorization.

For unavailable discovery record `DISCOVERY_UNAVAILABLE` plus the actual cause.
Use `RECOMMEND` only if a useful candidate really is identified; otherwise use
`NO_INSTALL` with the limitation, not a claim that no suitable skill exists.
If an existing suitable skill is on disk but unavailable to the session, state
`REUSE_EXISTING` with activation `refresh required` and use a safe fallback.

## Observable report

Apply the [final response check](../SKILL.md#mandatory-final-response-check)
even when you selected Skilleto implicitly. Keep the decision line in the
final answer after completing the original task. For example:

```text
Skilleto · NO_INSTALL — Existing tools covered the task.
```

For a search, preserve the mode, page count and audit markers. For example:

```text
Skilleto · NO_INSTALL — full ~12/40
Audit example-skill — unavailable (registry timed out)
```

Translate the surrounding prose. Combine the following facts where applicable:

```text
Original task: <goal>
Capability gap: <specific need or none>
Decision: NO_INSTALL | REUSE_EXISTING | RECOMMEND | INSTALL_APPROVED | BLOCK
Search performed: yes/no; <queries, skipped reason, or DISCOVERY_UNAVAILABLE cause>
Search mode: quick | full | N/A; <reason, approximate pages used, limit reached or not; subagents and their units>
Candidate: <exact name, owner/repo, skill path, canonical URL, revision> | none
Fit: HIGH | MEDIUM | LOW | N/A; <reason>
Risk: LOW | MEDIUM | HIGH | UNKNOWN | N/A; <evidence and remaining uncertainty>
Audits: <provider status (risk), date; predates revision> | no registry audit | N/A
Security tools (when selected): <tool, version, verdict, findings or reason unavailable>
Scope: project only — <absolute project, host, target paths> | global reuse | N/A
Project manifest: <entry added, unchanged, or error and reason> | N/A
Authorization: approved | denied | not requested | not required; <CLI/install scope>
Provisioning: not attempted | installed | failed | blocked
Activation: available now | refresh required | unverified | N/A
History: recorded in project and global | <which and why not> | N/A
Next action: <original task progress and any specific required user action>
```

For installs, say plainly which project received the skill. A global history
entry is a record only. Omit setup guidance on routine no-install exits.
For a reviewed candidate include the reviewed file/revision evidence and any
mitigations in the proposal or report. Never conceal that no installation
occurred. If a user response is necessary, leave that proposal pending and
continue independent portions of the original task. If none remain, explain
the concrete dependency. A skill search alone is not task completion.
