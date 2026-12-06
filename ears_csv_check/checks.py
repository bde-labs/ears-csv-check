import datetime
import decimal
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

from . import rules
from .fields import check_number, check_text
from .layout import RecordSpec
from .model import Finding, show
from .split import parse_number, split_line

NAME_MANUAL = "(manual: EARS File Submission Process)"
EXHIBIT = "(manual: Exhibit 1, Record Types and Description)"


class Rec(NamedTuple):
    line: int
    kind: str
    fields: List[str]


def check_name(name: str) -> Tuple[List[Finding], Optional[str]]:
    digits = name[:3].isascii() and name[:3].isdigit()
    shape = len(name) == rules.NAME_LENGTH and digits and name[3:7] == "EARS" and name[7:13].isascii() and name[7:13].isdigit() and name[13:] == ".csv"
    if not shape:
        return [Finding(0, "file-name", "error", "the file name %s must be XXXEARSMMDDYY.csv: three digits, EARS, six digits and .csv %s" % (show(name), NAME_MANUAL))], None
    found: List[Finding] = []
    district = int(name[:3])
    if not rules.DISTRICT_MIN <= district <= rules.DISTRICT_MAX or district == rules.DISTRICT_SKIPPED:
        found.append(Finding(0, "file-name", "error", "the district number %s must be 001 to 254 except 191 %s" % (name[:3], NAME_MANUAL)))
    month, day, year = int(name[7:9]), int(name[9:11]), 2000 + int(name[11:13])
    try:
        datetime.date(year, month, day)
    except ValueError:
        found.append(Finding(0, "file-name", "warning", "MMDDYY %s in the file name is not a real calendar date %s" % (name[7:13], NAME_MANUAL)))
    return found, name[:3]


def number_of(text: str) -> Optional[decimal.Decimal]:
    parts = parse_number(text)
    if parts is None:
        return None
    value = decimal.Decimal((parts[0] or "0") + "." + (parts[1] or "0"))
    return -value if text.startswith("-") else value


def thousands_like(text: str) -> bool:
    pieces = text.split(",")
    head = pieces[0].lstrip("-")
    tail = pieces[-1].partition(".")
    if not (head.isascii() and head.isdigit() and len(head) <= 3 and len(pieces) > 1):
        return False
    middle = all(p.isascii() and p.isdigit() and len(p) == 3 for p in pieces[1:-1])
    return middle and len(tail[0]) == 3 and tail[0].isascii() and tail[0].isdigit() and (tail[1] == "" or (tail[2].isascii() and tail[2].isdigit()))


def explain_extra(spec: RecordSpec, fields: List[str], number: int) -> Finding:
    extra = len(fields) - spec.count
    hits: List[int] = []
    for s in range(1, spec.count):
        merged = fields[:s] + [",".join(fields[s:s + extra + 1])] + fields[s + extra + 1:]
        clean = all(not [1 for sev, _ in check_number(f, i + 1, merged[i]) if sev == "error"] for i, f in enumerate(spec.fields) if f.kind == "number" and i != s)
        if clean and (spec.fields[s].kind == "text" or thousands_like(merged[s])):
            hits.append(s)
    if len(hits) == 1 and spec.fields[hits[0]].kind == "number":
        return Finding(number, "numeric-fields", "error", "%s (field %d) looks like a number split at a comma; a comma in a number causes the system to think the field ended, causing rejection of the file for bad data (manual: Field Formats, Numeric Fields)" % (spec.fields[hits[0]].field_id, hits[0] + 1))
    if len(hits) == 1:
        return Finding(number, "text-fields", "error", "%s (field %d) has an unquoted comma; a text field with a comma must be wrapped in one pair of double quote characters (manual: Field Formats, Text Fields)" % (spec.fields[hits[0]].field_id, hits[0] + 1))
    return Finding(number, "text-fields", "error", "the line has %d more fields than the layout; a comma in a text field must be wrapped in one pair of double quote characters and a number may not have one (manual: Field Formats)" % extra)


def check_text_lines(lines: List[str], name: str, specs: Dict[str, RecordSpec], district: Optional[str]) -> Tuple[List[Finding], List[Rec]]:
    found: List[Finding] = []
    records: List[Rec] = []
    for number, raw in enumerate(lines, 1):
        fields, wrapped, unclosed = split_line(raw.rstrip(chr(13)))
        kind = fields[0]
        if kind not in specs:
            found.append(Finding(number, "record-structure", "error", "the first field [%s] is not a record type (AJR, AUD or TU2) %s" % (show(kind), EXHIBIT)))
            continue
        spec = specs[kind]
        if unclosed:
            found.append(Finding(number, "record-structure", "error", "a field that starts with a double quote is never closed (manual: Field Formats, Text Fields)"))
        if len(fields) != spec.count:
            found.append(Finding(number, "record-structure", "error", "%s line has %d fields; the layout excerpt has %d" % (kind, len(fields), spec.count)))
            if len(fields) > spec.count:
                found.append(explain_extra(spec, fields, number))
            continue
        for i, field in enumerate(spec.fields):
            issues = check_text(field, i + 1, fields[i], wrapped[i]) if field.kind == "text" else check_number(field, i + 1, fields[i])
            for severity, message in issues:
                found.append(Finding(number, "text-fields" if field.kind == "text" else "numeric-fields", severity, message))
        if district is not None and fields[spec.index[rules.DISTRICT[kind]]] != district:
            found.append(Finding(number, "file-name", "error", "%s is %s but the file name says %s %s" % (rules.DISTRICT[kind], show(fields[spec.index[rules.DISTRICT[kind]]]), district, NAME_MANUAL)))
        records.append(Rec(number, kind, fields))
    return found, records


def check_structure(records: List[Rec], specs: Dict[str, RecordSpec]) -> List[Finding]:
    def get(rec: Rec, field_id: str) -> str:
        return rec.fields[specs[rec.kind].index[field_id]]

    found: List[Finding] = []
    accounts: Dict[str, List[Rec]] = {}
    audited: Set[Tuple[str, str]] = set()
    tu2_count: Dict[str, int] = {}
    for rec in records:
        if rec.kind == "AUD":
            audited.add((get(rec, "AUD007"), get(rec, "AUD004")))
        elif rec.kind == "AJR":
            accounts.setdefault(get(rec, "AJR007"), []).append(rec)
    for rec in records:
        if rec.kind == "AJR":
            if len(accounts[get(rec, "AJR007")]) == 1:
                found.append(Finding(rec.line, "record-structure", "warning", "account %s has one AJR line; the manual says at least two (county data and school district data) (manual: Account Jurisdiction Record (AJR))" % show(get(rec, "AJR007"))))
            value = number_of(get(rec, "AJR035"))
            county_fund = get(rec, "AJR005") == "00" and get(rec, "AJR006") in ("B", "C")
            if get(rec, "AJR031") == "D1" and value is not None and value > 0 and not county_fund and (get(rec, "AJR007"), get(rec, "AJR004")) not in audited:
                found.append(Finding(rec.line, "record-structure", "warning", "category D1 account %s in taxing unit %s has no AUD line %s" % (show(get(rec, "AJR007")), show(get(rec, "AJR004")), EXHIBIT)))
            unit_type = get(rec, "AJR005")
        elif rec.kind == "TU2":
            unit_type = get(rec, "TU205")
            taxable = number_of(get(rec, "TU209"))
            if taxable is not None and taxable == 0:
                found.append(Finding(rec.line, "record-structure", "warning", "TU2 line has a taxable value of 0; do not include records for taxpayers with zero taxable value (manual: Record Types, Top 10 Taxpayers (TU2))"))
            unit = get(rec, "TU204")
            tu2_count[unit] = tu2_count.get(unit, 0) + 1
            if tu2_count[unit] == rules.MAX_TU2 + 1:
                found.append(Finding(rec.line, "record-structure", "error", "taxing unit %s has more than %d TU2 lines %s" % (show(unit), rules.MAX_TU2, EXHIBIT)))
        else:
            continue
        if unit_type == "01":
            found.append(Finding(rec.line, "record-structure", "error", "taxing unit type 01 (appraisal district) is not accepted (manual: EARS File Errors, Including appraisal district records in EARS file)"))
    return found


def check_file(text: str, name: str, specs: Dict[str, RecordSpec]) -> List[Finding]:
    found, district = check_name(name)
    lines = text.split(chr(10))
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        found.append(Finding(0, "record-structure", "error", "the file has no records"))
    more, records = check_text_lines(lines, name, specs, district)
    found.extend(more)
    found.extend(check_structure(records, specs))
    order = {c: i for i, c in enumerate(rules.ID_ORDER)}
    return sorted(found, key=lambda f: (order[f.check], f.line))
