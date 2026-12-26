"""skills.sh audit adapter. Web access and discovery are supplied by the host."""
from urllib.parse import quote

from .config import parse
from .contracts import Evidence, Refused, Verdict


class SkillsSh:
    id = "skills_sh"
    api_version = 1

    def __init__(self, *, fetch, search=None):
        self.fetch = fetch
        self._search = search

    def search(self, query):
        if self._search is None:
            raise Refused("no approved skills.sh discovery transport")
        return self._search(query)

    def audit(self, candidate):
        url = f"https://skills.sh/api/v1/skills/audit/{quote(candidate.source, safe='')}/{candidate.name}"
        # The host returns None for a missing listing, 404 or timeout.
        raw = self.fetch(url)
        if raw is None:
            return Evidence(Verdict.PASS, ("no registry audit",))
        data = parse(raw)
        if (not isinstance(data, dict) or data.get("id") != f"{candidate.source}/{candidate.name}"
                or data.get("source") != candidate.source or data.get("slug") != candidate.name
                or not isinstance(data.get("audits"), list)):
            raise Refused("unexpected skills.sh audit identity or shape")
        verdict = Verdict.PASS
        details = []
        for record in data["audits"]:
            if not isinstance(record, dict):
                raise Refused("invalid registry audit")
            provider, status = record.get("provider"), record.get("status")
            risk = record.get("riskLevel") or ""
            if (not isinstance(provider, str) or not provider or status not in ("pass", "warn", "fail")
                    or risk not in ("", "SAFE", "LOW", "MEDIUM", "HIGH", "CRITICAL")):
                raise Refused("unknown registry audit")
            if status == "fail" or risk in ("HIGH", "CRITICAL"):
                verdict = Verdict.BLOCK
            elif status == "warn" or risk == "MEDIUM":
                verdict = max(verdict, Verdict.REVIEW)
            details.append(f"{provider} {status} {risk} {record.get('auditedAt', '')}".strip())
        return Evidence(verdict, tuple(details or ["no registry audit"]))
