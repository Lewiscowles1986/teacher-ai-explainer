"""Turn the audit tools' machine-readable output into annotations.

Each adapter parses a tool's JSON on stdout and returns `annotate.Annotation`s. The tools have
no common format, and two have none worth using at all:

- bandit can emit workflow commands directly (`-f custom --msg-template`), but it has no notion
  of mapping severity onto annotation level and its template cannot emit a comma inside the
  file property, so the mapping lives here instead.
- truffleHog v3 emits one JSON object per *finding* on stdout and journals the scan itself as
  JSON on stderr. The finding carries the file, line and commit under `SourceMetadata`, which
  is exactly what an annotation needs — and the matched credential under `Raw`/`SecretParts`,
  which must never be printed.
- npm audit is a report tree keyed by package, with advisories nested under `via`.

These functions are pure: stdin is a string, output is a list. That keeps every mapping
testable without running the tools, which matters because the interesting cases (a vulnerability
with no advisory URL, a finding with no path) are awkward to produce on demand.

A parser returns `None` when it cannot read the output at all, and `[]` when it read the output
and there was nothing to report. The difference is the whole point: "no findings" and "I could
not understand this tool" must never look the same in a build log, because the second one is how
a broken step passes for a clean audit.
"""

from __future__ import annotations

import json
from pathlib import Path

from annotate import Annotation

# bandit's severity is its own scale; the mapping is a policy decision, not a translation.
# LOW stays a notice rather than being dropped: "assert used" is fine in tests and noise in a
# library, and a human should be able to see it and decide.
BANDIT_LEVELS = {"HIGH": "error", "MEDIUM": "warning", "LOW": "notice"}
BANDIT_FALLBACK_LEVEL = "warning"

# npm audit severity: info/low are not actionable in a dependency tree and would bury the real
# ones, so they degrade to notices instead of warnings.
NPM_LEVELS = {"critical": "error", "high": "error", "moderate": "warning",
              "low": "notice", "info": "notice"}

# GitHub keeps at most 10 warnings and 10 errors per step, so anything past that is silently
# dropped. Rather than truncate a list and hope, annotations are aggregated to well under the
# cap and the echo carries the detail: 42 advisories for one pinned package is one row saying
# "upgrade litellm", not 42 rows all pointing at the same line.
MAX_ANNOTATIONS = 10

# truffleHog keeps its own, smaller cap: every finding is a warning, so a step that also posts
# the summary warning must stay inside GitHub's 10-warnings-per-step limit or GitHub drops
# whatever comes after. Nine findings plus one summary is the whole allowance.
TRUFFLEHOG_MAX_ANNOTATIONS = 9

# A secret in git history is a warning, not an error: `continue-on-error` means neither level
# fails the build, and an error that never fails anything trains people to ignore errors. It is
# still the loudest level this repo gives a non-blocking scan, which is right — a committed key
# is the one finding that cannot be fixed by editing a manifest.
TRUFFLEHOG_LEVEL = "warning"


def _repo_root() -> Path:
    """utils/ is one level below the repo root, wherever the caller's cwd happens to be."""
    return Path(__file__).resolve().parent.parent


def _line_of(path: str, needle: str) -> int | None:
    """Line in a manifest that pins `needle`, so the annotation lands on the row to edit."""
    resolved = Path(path) if Path(path).is_absolute() else _repo_root() / path
    try:
        for number, text in enumerate(resolved.read_text(encoding="utf-8").splitlines(), 1):
            if needle.lower() in text.lower():
                return number
    except OSError:
        return None
    return None


def _relative(path: str) -> str:
    """Findings often carry absolute paths; annotations must be repo-relative or they vanish."""
    try:
        return Path(path).resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path


def pip_audit(stdout: str,
              requirements: str = "projects/backend/requirements.txt") -> list[Annotation] | None:
    """pip-audit --format json -> one annotation per vulnerable package.

    One per package, not per advisory: this repo pins litellm 1.63.0, which carries 41
    advisories, and 41 annotations saying "upgrade litellm" would use up GitHub's cap and tell
    nobody anything. The annotation names the package, how many advisories it has and the
    nearest fix; the full list is in the echoed JSON.
    """
    try:
        report = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError:
        return None
    if not isinstance(report, dict):
        return None

    annotations = []
    for dependency in report.get("dependencies") or []:
        vulns = dependency.get("vulns") or []
        if not vulns:
            continue

        name = dependency.get("name") or "unknown"
        version = dependency.get("version") or "?"
        # The lowest fix that clears the most advisories is the upgrade to suggest.
        fixes = sorted({fix for vuln in vulns for fix in (vuln.get("fix_versions") or [])},
                       key=_version_key)
        summary = f"{name} {version}: {len(vulns)} known vulnerabilit" \
                  f"{'y' if len(vulns) == 1 else 'ies'}"
        if fixes:
            summary += f"; upgrade to {fixes[0]} or later"

        annotations.append(Annotation(
            level="error",
            message=summary,
            file=requirements,
            line=_line_of(requirements, name),
            title=f"pip-audit {name}",
        ))
    return annotations[:MAX_ANNOTATIONS]


def _version_key(version: str) -> tuple:
    """Sort dotted versions numerically, so 1.83.0 sorts below 1.83.14."""
    parts = []
    for chunk in str(version).replace("-", ".").split("."):
        parts.append((0, int(chunk), "") if chunk.isdigit() else (1, 0, chunk))
    return tuple(parts)


def bandit(stdout: str) -> list[Annotation] | None:
    """bandit -f json -> one annotation per finding, with the file and line it flagged."""
    try:
        report = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError:
        return None
    if not isinstance(report, dict):
        return None

    findings = report.get("results") or []
    ranked = sorted(
        findings,
        key=lambda f: list(BANDIT_LEVELS).index(f.get("issue_severity", BANDIT_FALLBACK_LEVEL))
        if f.get("issue_severity") in BANDIT_LEVELS else len(BANDIT_LEVELS),
    )

    annotations = [
        Annotation(
            level=BANDIT_LEVELS.get(finding.get("issue_severity"), BANDIT_FALLBACK_LEVEL),
            message=f"{finding.get('issue_text', 'finding')} ({finding.get('test_name', '?')})",
            file=_relative(finding["filename"]) if finding.get("filename") else None,
            line=(finding["line_number"]
                  if isinstance(finding.get("line_number"), int) else None),
            title=f"bandit {finding.get('test_id', '')}".strip(),
        )
        for finding in ranked[:MAX_ANNOTATIONS]
    ]

    if len(findings) > MAX_ANNOTATIONS:
        annotations.append(Annotation(
            level="warning",
            message=f"{len(findings)} findings; the {MAX_ANNOTATIONS} most severe are annotated "
                    f"above, the rest are in the step log",
            title="bandit",
        ))
    return annotations


def trufflehog(stdout: str) -> list[Annotation] | None:
    """truffleHog v3 `--json` -> one annotation on the line that holds the secret.

    v3 prints one JSON object per finding and journals the scan itself on stderr, which is why
    stdout is empty on a clean run rather than absent of a marker.

    The matched credential is in `Raw`, `RawV2` and `SecretParts`, and none of it is read: a
    workflow log on a public repo is public, so the message names the detector and the place.
    `Redacted` is not used either — for several detectors it is the secret unchanged.
    """
    unverified, confirmed = [], []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            finding = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(finding, dict):
            return None
        source = _source_block(finding)
        # v3 nests the location under SourceMetadata; v2 (the wrong tool) put `reason` and
        # `stringsFound` at the top level. No source block means this is not output we can
        # place, and guessing would turn a broken audit into a confident one.
        if not source and "DetectorName" not in finding:
            return None

        path = source.get("file") if isinstance(source.get("file"), str) else None
        reported = source.get("line")
        reported = reported if isinstance(reported, int) else None
        file, line = _anchor(path, reported)
        commit = source.get("commit")
        commit = commit[:12] if isinstance(commit, str) else ""

        # The message keeps the line the finding was reported at even when the annotation
        # cannot use it: "leak.py:900" plus the commit is how someone finds a secret that has
        # since been deleted, and that is the finding worth acting on.
        parts = [f"{_detector(finding)} secret", _verification(finding)]
        if path:
            parts.append(f"{path}:{reported}" if reported else path)
        if commit:
            parts.append(f"commit {commit}")
        guide = _rotation_guide(finding)
        message = " — ".join(parts)
        if guide:
            message += f"; rotate it: {guide}"

        annotation = Annotation(
            level=TRUFFLEHOG_LEVEL,
            message=message,
            file=file,
            line=line,
            title=f"truffleHog ({_detector(finding)})",
        )
        (confirmed if finding.get("Verified") is True else unverified).append(annotation)

    # A confirmed live credential outranks a pattern match, so it is the one that keeps its
    # annotation when there are more findings than GitHub will render.
    ranked = [*confirmed, *unverified]
    if len(ranked) > TRUFFLEHOG_MAX_ANNOTATIONS:
        remaining = len(ranked) - TRUFFLEHOG_MAX_ANNOTATIONS
        ranked = ranked[:TRUFFLEHOG_MAX_ANNOTATIONS] + [Annotation(
            level="warning",
            message=f"{remaining} more finding(s), listed in full above — each one needs the "
                    f"same treatment as the annotated ones, it is only GitHub's per-step "
                    f"annotation limit that hides them",
            title="truffleHog",
        )]
    return ranked


def _source_block(finding: dict) -> dict:
    """The one source-specific block v3 nests the location in: Git, Filesystem, S3, ..."""
    metadata = finding.get("SourceMetadata")
    data = metadata.get("Data") if isinstance(metadata, dict) else None
    if not isinstance(data, dict):
        return {}
    for block in data.values():
        if isinstance(block, dict):
            return block
    return {}


def _detector(finding: dict) -> str:
    """The detector that matched, e.g. AWS or PrivateKey; the numeric id if that is all."""
    name = finding.get("DetectorName")
    if isinstance(name, str) and name:
        return name
    identifier = finding.get("DetectorType")
    return f"detector {identifier}" if isinstance(identifier, int) else "unknown"


def _verification(finding: dict) -> str:
    """Say whether anyone confirmed the credential, so the message cannot overstate it.

    This repo runs with verification off — a candidate secret must not leave the runner — so
    every finding is pattern-matched. Stating that is the difference between "there is a live
    key in the repo" and "this text looks like a key".
    """
    if finding.get("Verified") is True:
        return "verified live by the provider"
    error = finding.get("VerificationError")
    if isinstance(error, str) and error:
        return "unverified (verification failed)"
    return "unverified (verification is disabled, so the provider was never asked)"


def _rotation_guide(finding: dict) -> str:
    """truffleHog knows how to rotate each credential type; that is the actual next step."""
    extra = finding.get("ExtraData")
    guide = extra.get("rotation_guide") if isinstance(extra, dict) else None
    return guide if isinstance(guide, str) and guide.startswith("http") else ""


def _anchor(path: str | None, line: int | None) -> tuple[str | None, int | None]:
    """Anchor to a file and line only where that line exists in the checkout.

    A history scan reports where the secret was, which is not necessarily where that file is
    now: the line may have moved or the file may be gone. An annotation pointing at unrelated
    code is worse than a message that only names the commit, and GitHub drops one that points
    past the end of a file.
    """
    if not path:
        return None, None
    resolved = Path(path) if Path(path).is_absolute() else Path.cwd() / path
    try:
        total = len(resolved.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return None, None
    if line is None or not 1 <= line <= total:
        return _relative(path), None
    return _relative(path), line


def npm_audit(stdout: str,
              lockfile: str = "projects/frontend/package-lock.json") -> list[Annotation] | None:
    """npm audit --json -> one annotation per vulnerable package, with its advisory title."""
    try:
        report = json.loads(stdout) if stdout.strip() else None
    except json.JSONDecodeError:
        return None
    if not isinstance(report, dict):
        return None

    vulnerabilities = report.get("vulnerabilities") or {}
    # npm audit reports the dependency tree: a transitive advisory shows up once per path that
    # reaches it. `isDirect` marks the packages this project actually depends on, which are the
    # ones someone can choose to upgrade.
    direct = {name: info for name, info in vulnerabilities.items() if info.get("isDirect")}
    ordered = sorted(
        (direct or vulnerabilities).items(),
        key=lambda item: list(NPM_LEVELS).index(item[1].get("severity", "low"))
        if item[1].get("severity") in NPM_LEVELS else len(NPM_LEVELS),
    )

    annotations = []
    for name, info in ordered[:MAX_ANNOTATIONS]:
        advisories = [
            via["title"] for via in info.get("via") or []
            if isinstance(via, dict) and via.get("title")
        ]
        detail = advisories[0] if advisories else "vulnerable dependency"
        fixed = info.get("fixAvailable")
        suffix = ""
        if isinstance(fixed, dict) and fixed.get("name"):
            suffix = f"; fix by upgrading {fixed['name']} to {fixed.get('version')}"
        elif fixed is True:
            suffix = "; run npm audit fix"
        annotations.append(Annotation(
            level=NPM_LEVELS.get(info.get("severity"), "warning"),
            message=f"{name}: {detail}{suffix}",
            file=lockfile,
            # A package with no line is anchored to the top of the file, which reads as "the
            # lockfile is wrong" rather than "this entry is". Each installed package has a
            # `"node_modules/<name>": {` entry, so point at that.
            line=_line_of(lockfile, f'"node_modules/{name}":'),
            title=f"npm audit ({info.get('severity', 'unknown')})",
        ))
    return annotations
