"""Passive static analysis of a host-staged skill, independent of Guard."""
from .config import parse
from .contracts import Evidence, Refused, Verdict
from .state import snapshot


class SkillSpector:
    id, api_version = "skillspector", 1
    version = "2.13.9"
    commit = "9af01233e8f77a83c230829787e243e56d5c24e7"

    def __init__(self, *, staged, invoke):
        """The host binds invoke to a previously approved and verified NVIDIA checkout."""
        self.staged = staged
        self.invoke = invoke

    def scan(self, request):
        folder = self.staged(request)
        if folder.is_relative_to(request.project) or request.project.is_relative_to(folder):
            raise Refused("stage skills outside the project")
        digest, _ = snapshot(folder)
        code, output = self.invoke(["--version"])
        if type(code) is not int or code != 0 or output.strip() != f"SkillSpector v{self.version}":
            raise Refused("unexpected SkillSpector version")
        code, output = self.invoke(["scan", str(folder), "--no-llm", "--format", "json"])
        if type(code) is not int or code not in (0, 1) or snapshot(folder)[0] != digest:
            raise Refused("scanner failed or staged tree changed")
        data = parse(output)
        if not isinstance(data, dict):
            raise Refused("expected a scanner report")
        meta, scope, risk, skill = (data.get(key) for key in
                                    ("metadata", "analysis_completeness", "risk_assessment", "skill"))
        if (not all(isinstance(d, dict) for d in (meta, scope, risk, skill))
                or data.get("execution_successful") is not True or meta.get("llm_requested") is not False
                or meta.get("skillspector_version") != self.version
                or skill.get("source") != str(folder) or skill.get("name") != request.skill.name
                or scope.get("is_complete") is not True or scope.get("execution_successful") is not True
                or scope.get("status") != "complete" or scope.get("scope_exclusions") != []
                or scope.get("ledger_exceptions") != [] or scope.get("partially_inspected_files") != 0
                or scope.get("entirely_uninspected_files") != 0 or data.get("suppressed") != []
                or type(data.get("suppressed_count")) is not int or data["suppressed_count"] != 0
                or not isinstance(data.get("issues"), list)):
            raise Refused("incomplete or inconsistent SkillSpector report")
        levels = {"LOW": Verdict.PASS, "MEDIUM": Verdict.REVIEW, "HIGH": Verdict.BLOCK, "CRITICAL": Verdict.BLOCK}
        actions = {"SAFE": Verdict.PASS, "CAUTION": Verdict.REVIEW, "DO_NOT_INSTALL": Verdict.BLOCK}
        verdict = Verdict.BLOCK if code else Verdict.PASS
        details = []
        try:
            verdict = max(verdict, actions[risk["recommendation"]], levels[risk["severity"]])
            if risk["max_issue_severity"] != "NONE":
                verdict = max(verdict, levels[risk["max_issue_severity"]])
            for issue in data["issues"]:
                verdict = max(verdict, levels[issue["severity"]])
                details.append(f"{issue['severity']} {issue['id']} {issue['explanation']}")
        except (KeyError, TypeError) as error:
            raise Refused("invalid SkillSpector risk or finding") from error
        return Evidence(verdict, tuple(details), digest, scanners=(f"{self.id}@{self.version}@{self.commit}",))
