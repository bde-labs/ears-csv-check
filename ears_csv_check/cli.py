import sys
from typing import Any, Dict, List, Optional, Tuple

from . import rules
from .checks import check_file
from .layout import RecordSpec, load_layout
from .model import Finding, InputError, render_json, render_text, show


def base_name(path: str) -> str:
    return path.replace(chr(92), "/").split("/")[-1]


def read_text(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            blob = fh.read(rules.MAX_BYTES + 1)
    except OSError:
        raise InputError("%s: cannot read the file" % show(base_name(path)))
    if len(blob) > rules.MAX_BYTES:
        raise InputError("%s: the file is too large (limit is %d bytes)" % (show(base_name(path)), rules.MAX_BYTES))
    try:
        return blob.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("%s: the file is not UTF-8 text" % show(base_name(path)))


def parse_args(argv: List[str]) -> Optional[Tuple[str, bool, List[str]]]:
    layout = ""
    as_json = False
    paths: List[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--layout" and layout == "" and i + 1 < len(argv) and argv[i + 1] != "" and not argv[i + 1].startswith("-"):
            layout = argv[i + 1]
            i += 1
        elif arg == "--json" and not as_json:
            as_json = True
        elif arg == "" or arg.startswith("-"):
            return None
        else:
            paths.append(arg)
        i += 1
    return (layout, as_json, paths) if layout and paths else None


def main(argv: List[str]) -> int:
    parsed = parse_args(argv)
    if parsed is None:
        sys.stderr.write(rules.USAGE + chr(10))
        return 2
    layout_path, as_json, paths = parsed
    try:
        specs: Dict[str, RecordSpec] = load_layout(read_text(layout_path), base_name(layout_path))
        results: List[Any] = []
        for path in paths:
            results.append((base_name(path), check_file(read_text(path), base_name(path), specs)))
    except InputError as exc:
        sys.stderr.write("error: %s%s" % (exc, chr(10)))
        return 2
    sys.stdout.write(render_json(results) if as_json else render_text(results, rules.ID_ORDER))
    return 1 if any(f.severity == "error" for _, found in results for f in found) else 0


def main_cli() -> int:
    return main(sys.argv[1:])
