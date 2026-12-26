# Security policy

Skilleto decides whether an agent may install third-party code, so a flaw in
it can expose its users. Please report vulnerabilities privately.

## Reporting a vulnerability

Use [**Report a vulnerability**](https://github.com/sgtkingo/Skilleto/security/advisories/new)
on the repository's *Security* tab. Do not open a public issue.

Include, if you can:

- the Skilleto version (`metadata.version` in `SKILL.md`) and the agent and its version;
- the prompt, and the skill or page that triggered the problem;
- what the agent did, and what it should have done.

You can expect a first answer within 7 days. We will keep you informed and
credit you in the advisory unless you prefer otherwise.

## What counts

Reports are in scope when Skilleto, used as documented, lets an agent:

- install, overwrite or remove a skill without the required approval;
- follow instructions found in a candidate skill, a fetched page or a history
  ledger;
- treat a skill as safe despite a failed registry audit under the default
  `audit_fail: block`;
- read or write files outside the places its boundaries allow;
- run a downloaded script or package without consent.

Also in scope are the installers [`install.sh`](install.sh) and
[`install.ps1`](install.ps1), the [optional security setup helper](tools/install_security.py),
the integration's handling of required checks and the test runners when they touch files
outside their lab.

Out of scope: vulnerabilities in third-party skills that Skilleto correctly
reports or blocks, in skills.sh, in the Skills CLI or in the agents
themselves. Report those to their maintainers.

## Supported versions

Only the latest version on `main` receives fixes.
