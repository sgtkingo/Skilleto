# Bounded discovery

Read [user policy and registry selection](security-policy.md#user-security-settings)
before querying any source. Only use enabled discovery adapters. The built-in
workflow below covers `skills_sh`. Respect the shared budget across sources.
If disabled, skip the corresponding queries. Apply each enabled audit adapter
only when `security.checks.registry_audits` is true. Mark skipped checks in
the report. Full source review is always required.

Use only after the [capability check](workflow.md). The playbook comes from
[find-skills on skills.sh](https://www.skills.sh/vercel-labs/skills/find-skills)
and its [upstream source](https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md):
identify domain and task, query specific terms, inspect candidates, and propose
useful installation. An already available `find-skills` may help, but do not
install it as a bootstrap dependency.

## Tool preflight and consent

Check available shell/network permissions and local `node --version`,
`npm --version`, `npx --version` where permitted. These local version checks
do not authorize fetching packages. Do not auto-install prerequisites or
change execution policy. On Windows an approved Node installation may expose
`npm.cmd`/`npx.cmd`; use those entrypoints if allowed instead of changing
PowerShell's script policy.

Running `npx skills`, including `find`, `list` or `--help`, can download and
execute npm code. Before first use of an untrusted CLI, obtain specific consent
for that execution unless prior authorization covers it. State the upstream
package/source, purpose, network/package execution implications and scope.
This is distinct from consent to install a candidate. Do not use `-y` or
another prompt bypass to manufacture consent. If a CLI version was reviewed
and approved, keep that version for search/help/install; a changed version
requires checking the authorization again.

Without CLI execution consent or working tools, do not invoke it. Record
`DISCOVERY_UNAVAILABLE` for the CLI route. A permitted read-only inspection
of verified skills.sh listings and their source repositories can still inform
a recommendation; label it as a web fallback rather than a successful CLI
search. Never fabricate results or present remembered names as verified ones.

## Search and source evidence

Apply the limits of the mode chosen in [workflow.md](workflow.md):

| Limit | `quick` | `full` |
| --- | --- | --- |
| Queries per gap | 1 | 1–3 |
| Candidates screened by `SKILL.md`, per gap | up to 3 | up to 3 |
| Full content and security review | Best fit; the next only if it is rejected | Best fit; others only to compare close fits or after a rejection |
| Pages fetched for the whole task | about 15 | about 40 |

A page is any listing, repository view or source file fetched online. Count
fetches made by subagents too, and give each subagent its share of the limit
([delegation.md](delegation.md)).
Before reading any candidate's contents, spend one page on the source
repository's current file tree at its newest revision:

1. **Still there?** If the skill directory is gone or renamed, the listing is
   stale. Drop the candidate, or treat a clearly named successor in the same
   repository as a new candidate. Do not review the stale revision.
2. **Fits?** Count the files a full review must read. If they exceed the
   remaining pages, skip the candidate without fetching its contents and
   record it as an unreviewed lead. Never start a partial review, and never
   brief a subagent to read files "in priority order until the limit".
3. **Audited?** Fetch the registry audits once per candidate, before its
   contents (see below). A `fail` or HIGH/CRITICAL result ends the candidate
   here, as described in [security-policy.md](security-policy.md).

### Registry audits

skills.sh publishes audits by several providers (Gen Agent Trust Hub, Socket,
Snyk and others) as JSON of about 1 KB:

```text
https://skills.sh/api/v1/skills/audit/<owner>%2F<repo>/<skill>
https://skills.sh/api/v1/skills/audit/younes-io%2Fagent-skills/tla-check
```

Encode only the slash between owner and repository; the slash before the
skill stays. HTTP 400 means a malformed URL: fix it once. It says nothing
about the candidate.

It is a read-only web request, like reading a listing: it needs web access,
not CLI consent, and does not count toward the page limit. Fetch it with the
host's web tool or a plain HTTP GET; one attempt, no retries in a loop. Record
for each provider `status`, `riskLevel`, `categories`, `summary` and
`auditedAt`. A 404, timeout or empty `audits` is `no registry audit`, not an
error to work around. Do not use the `/tele/` endpoint, and do not rely on the
Skills CLI to show audits: it skips them when telemetry is disabled.

Form high-information queries, preferably with English technical terms. Use the host shell with correctly quoted literal arguments:

```text
npx skills find 'python hypothesis stateful testing'
npx skills find 'github actions cache monorepo'
```

These are command shapes, not evidence of results. Upstream `find-skills` may
suggest a leaderboard first; at most use a single relevant look as a weak
discovery hint. The PoC still uses bounded CLI queries when available. Ignore
upstream global/automatic install recipes and popularity thresholds as policy.

Retain at most three promising candidates per gap. For each, record:

- Canonical skills.sh listing URL and actual result/query evidence.
- Exact owner/repository, source URL, skill directory and `name` from the full
  `SKILL.md`; distinguish same-named skills from different sources.
- Revision/commit or tag and retrieval date when verifiable. Prefer immutable
  source links so the eventual install can match the review.
- Required capabilities/tools and relevant referenced content to inspect.

Follow source links only as evidence. Confirm the actual repository identity
and resolved revision, not a similarly named search result or redirect.
Source hosting may be GitHub or another upstream Git host; that is provenance
verification of a skills.sh candidate, not permission to search other registries.

Do not run `add`, `use`, `update`, remote setup commands or downloaded scripts
as a discovery shortcut. Non-installing inspection such as `add --list` still
requires approved CLI execution and must not replace full content review.
If no relevant candidate survives the bounded search, report that observation
and continue the original task. Do not expand into an exhaustive catalog scan.

Next: [semantic matching](semantic-matching.md), followed by
[security review](security-policy.md). The
[CLI command reference](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)
is version-sensitive; inspect help only after the CLI execution gate is met.
