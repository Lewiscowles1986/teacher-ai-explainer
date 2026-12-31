"""Run one audit scan and annotate its findings.

    python utils/audit_scan.py bandit -- -r libs projects/backend -f json
    python utils/audit_scan.py npm -- audit --json
    python utils/audit_scan.py trufflehog -- git --json file://$PWD

The scan is chosen by name because the name selects the parser; everything after `--` is passed
to the tool untouched, so this wrapper never needs to know a tool's own flags.

This always exits 0. Severity is expressed entirely through annotations, so the step's exit
status would add nothing but noise: a non-zero exit under `continue-on-error` makes GitHub post
its own untitled "Process completed with exit code N" failure annotation, which buries the
real findings in a red ✗ that means "a scanner found something" and looks identical to "the
scanner is broken". A scanner that could not run is called out by a warning annotation instead.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import annotate
import audit_scans


@dataclass(frozen=True)
class Scan:
    """How to run and read one scanner.

    `command` is the binary when the scan name already implies it, so the workflow does not
    repeat a name the scan name determines. `clean_exit` is the set of exit codes that mean
    "the scan ran to completion" — every scanner signals findings with a non-zero code, so
    without it a scan that died would be indistinguishable from one that found nothing.
    """

    parse: Callable[[str], list | None]
    command: tuple[str, ...]
    clean_exit: frozenset[int]
    # False for a scanner whose raw output contains what it found: a workflow log on a public
    # repo is public, and echoing a matched credential is how an audit becomes the leak it was
    # meant to catch. The findings are still printed, in a form that names the place not the
    # secret.
    echo: bool = True


TOOLS = {
    "bandit": Scan(audit_scans.bandit, ("bandit",), frozenset({0, 1})),
    "npm": Scan(audit_scans.npm_audit, ("npm",), frozenset({0, 1})),
    "pip-audit": Scan(audit_scans.pip_audit, ("pip-audit",), frozenset({0, 1})),
    # 183 is truffleHog's `--fail`: findings were reported and the scan still completed.
    "trufflehog": Scan(audit_scans.trufflehog, ("trufflehog",), frozenset({0, 183}),
                       echo=False),
}


def _print_findings(findings: list) -> None:
    """A readable line per finding, for the scanners whose own output is not readable.

    Bandit, npm and pip-audit emit JSON that a person can skim. truffleHog's is one long line
    per finding full of keys nobody reads, and it is suppressed outright to keep the credential
    out of the log — so without this a local run, where annotations are off, would print
    nothing at all.
    """
    for finding in findings:
        where = finding.file or ""
        if where and finding.line:
            where = f"{where}:{finding.line}"
        print(f"  [{finding.level}] {finding.title or ''}: {finding.message}"
              + (f" ({where})" if where else ""))


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args or args[0] not in TOOLS:
        known = ", ".join(sorted(TOOLS))
        print(f"usage: audit_scan.py <{known}> -- [command...]", file=sys.stderr)
        return 2

    name = args.pop(0)
    if args and args[0] == "--":
        args.pop(0)
    scan = TOOLS[name]
    # `-- -r requirements.txt` and `-- pip-audit -r requirements.txt` must mean the same thing:
    # the scan name already determines the binary, so the caller need not repeat it.
    if scan.command and (not args or Path(args[0]).name != scan.command[0]):
        args = [*scan.command, *args]
    if not args:
        print("audit_scan.py: no command given after --", file=sys.stderr)
        return 2
    outcome = {}

    def parse(stdout: str):
        # Printed here rather than after the scan so the readable lines land before the
        # annotations that follow them: `annotate.tool` emits the returned ones next.
        findings = scan.parse(stdout)
        outcome["findings"] = findings
        if not scan.echo and findings:
            _print_findings(findings)
        return findings or []

    # A missing binary is surfaced by annotate.tool as an error annotation plus exit 127;
    # that is a misconfigured workflow, not a scan result, so it still fails the invocation.
    status = annotate.tool(args, title=name, parse=parse, echo=scan.echo)
    if status == 127:
        return 127
    findings = outcome.get("findings")

    # See the module docstring: findings are annotations, so the exit status is not the signal.
    if findings is None:
        # The tool ran but its output could not be read. That is a broken audit, and it must
        # not pass for a clean one — this is exactly how the wrong trufflehog went unnoticed.
        annotate.warning(f"{name}: could not parse the report (exit {status}); "
                         "the scan may not have run", title=name)
    elif not findings and status not in scan.clean_exit:
        # No findings from a scan that did not finish is not a clean repo. truffleHog reports
        # "0 secrets" and an empty stdout when it cannot resolve the ref it was given, so the
        # exit code is the only thing separating a clean scan from a scan of nothing.
        annotate.error(f"{name}: the scan did not complete (exit {status}); "
                       "no findings does not mean no findings", title=name)
    elif not findings:
        annotate.notice(f"{name}: no findings", title=name)
    return 0


if __name__ == "__main__":
    sys.exit(annotate.run(main))
