import json
from typing import Any, Dict, List, NamedTuple


class Finding(NamedTuple):
    line: int
    check: str
    severity: str
    message: str


class InputError(Exception):
    pass


def show(text: str, limit: int = 40) -> str:
    out = "".join(c if " " <= c <= "~" else "?" for c in text)
    return out if len(out) <= limit else out[:limit] + "..."


def tally(results: List[Any]) -> Dict[str, int]:
    counts = {"errors": 0, "warnings": 0}
    for _, found in results:
        for f in found:
            counts[f.severity + "s"] += 1
    return counts


def render_text(results: List[Any], order: tuple) -> str:
    lines: List[str] = []
    per_check: Dict[str, int] = {}
    for name, found in results:
        for f in found:
            lines.append("%s:%d %s %s: %s" % (name, f.line, f.check, f.severity, f.message))
            per_check[f.check] = per_check.get(f.check, 0) + 1
    counts = tally(results)
    detail = ", ".join("%s %d" % (c, per_check[c]) for c in order if c in per_check)
    lines.append("findings: %d errors, %d warnings%s" % (counts["errors"], counts["warnings"], " (" + detail + ")" if detail else ""))
    return chr(10).join(lines) + chr(10)


def render_json(results: List[Any]) -> str:
    doc = {
        "files": [{"file": name, "findings": [{"line": f.line, "check": f.check, "severity": f.severity, "message": f.message} for f in found]} for name, found in results],
        "summary": tally(results),
    }
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + chr(10)
