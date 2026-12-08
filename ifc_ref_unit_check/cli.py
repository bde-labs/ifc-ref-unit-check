import json
import sys
from typing import Callable, List, NamedTuple, Optional, TextIO

from .model import CHECKS, MAX_FILE_BYTES, InputError, Report
from .names import check_names
from .parser import parse, tokenize
from .units import NAMES, TYPES, check_assignments, check_contexts, fmt, project_assignment, scales_of

USAGE = "expected [--json] FILE..."
Reader = Callable[[str], str]


class Options(NamedTuple):
    as_json: bool
    files: List[str]


def read_file(path: str) -> str:
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise InputError("cannot read the file")
    if len(raw) > MAX_FILE_BYTES:
        raise InputError("the file is over %d bytes" % MAX_FILE_BYTES)
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("the file is not UTF-8 text")


def parse_args(argv: List[str]) -> Options:
    as_json = False
    files: List[str] = []
    for arg in argv:
        if arg == "--json" and not as_json:
            as_json = True
        elif arg.startswith("--"):
            raise InputError(USAGE)
        else:
            files.append(arg)
    if not files:
        raise InputError(USAGE)
    return Options(as_json, files)


def analyze(text: str) -> Report:
    tokens = tokenize(text)
    if not tokens:
        raise InputError("the file is empty")
    model = parse(tokens)
    found = list(model.findings)
    found.extend(check_names(model))
    found.extend(check_assignments(model))
    found.extend(check_contexts(model))
    found.sort(key=lambda f: (f.line, CHECKS.index(f.check)))
    projects = [i for i in model.instances.values() if i.kind == "IFCPROJECT"]
    scales = scales_of(model, project_assignment(model, projects[0]) if projects else None)
    return Report(found, len(model.order), scales)


def summary(path: str, report: Report) -> str:
    errors = sum(1 for f in report.findings if f.severity == "error")
    warnings = len(report.findings) - errors
    shown = ", ".join("%s %s" % (NAMES[t], fmt(report.scales[t]) if report.scales[t] is not None else "n/a") for t in TYPES)
    return "%s: %d instances, %d errors, %d warnings; %s" % (path, report.instances, errors, warnings, shown)


def render_text(reports: List[Report], files: List[str]) -> str:
    lines = []
    for path, report in zip(files, reports):
        lines.extend("%s:%d %s %s: %s" % (path, f.line, f.check, f.severity, f.message) for f in report.findings)
        lines.append(summary(path, report))
    return "".join(line + chr(10) for line in lines)


def render_json(reports: List[Report], files: List[str]) -> str:
    items = []
    for path, report in zip(files, reports):
        rows = [{"line": f.line, "check": f.check, "severity": f.severity, "message": f.message} for f in report.findings]
        scales = {NAMES[t]: (fmt(report.scales[t]) if report.scales[t] is not None else None) for t in TYPES}
        items.append({"file": path, "summary": summary(path, report), "instances": report.instances, "scales": scales, "findings": rows})
    return json.dumps(items, indent=2) + chr(10)


def main(argv: List[str], out: Optional[TextIO] = None, err: Optional[TextIO] = None, reader: Reader = read_file) -> int:
    out = out if out is not None else sys.stdout
    err = err if err is not None else sys.stderr
    current = ""
    try:
        options = parse_args(argv)
        reports: List[Report] = []
        for path in options.files:
            current = path
            reports.append(analyze(reader(path)))
    except InputError as problem:
        prefix = "" if current == "" else current + ": "
        err.write("error: %s%s%s" % (prefix, problem, chr(10)))
        return 2
    out.write(render_json(reports, options.files) if options.as_json else render_text(reports, options.files))
    return 1 if any(f.severity == "error" for r in reports for f in r.findings) else 0


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:])
