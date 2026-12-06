import csv
import io
from typing import Dict, List, NamedTuple, Set

from . import rules
from .model import InputError, show


class Field(NamedTuple):
    field_id: str
    kind: str
    length: int
    decimals: int
    required: bool


class RecordSpec(NamedTuple):
    count: int
    fields: List[Field]
    index: Dict[str, int]


def whole(text: str, name: str, line: int, column: str) -> int:
    if not (text.isascii() and text.isdigit()) or len(text) > 4:
        raise InputError("%s:%d: %s: must be a whole number" % (name, line, column))
    return int(text)


def load_layout(text: str, name: str) -> Dict[str, RecordSpec]:
    reader = csv.reader(io.StringIO(text))
    rows: Dict[str, List[Field]] = {}
    seen: Dict[str, Set[str]] = {}
    counts: Dict[str, int] = {}
    try:
        header = next(reader, None)
        if header is None or tuple(header) != rules.LAYOUT_COLUMNS:
            raise InputError("%s: the header must be %s" % (name, ",".join(rules.LAYOUT_COLUMNS)))
        for row in reader:
            line = reader.line_num
            if len(row) != len(rules.LAYOUT_COLUMNS):
                raise InputError("%s:%d: expected %d fields, found %d" % (name, line, len(rules.LAYOUT_COLUMNS), len(row)))
            record, position, field_id, kind, length, decimals, required = row
            if record not in rules.RECORDS:
                raise InputError("%s:%d: record must be AJR, AUD or TU2" % (name, line))
            if field_id == "field_count":
                if record in counts or kind != "count":
                    raise InputError("%s:%d: a field_count row must be unique and have type count" % (name, line))
                counts[record] = whole(length, name, line, "length")
                continue
            if kind not in ("text", "number") or required not in ("y", "n"):
                raise InputError("%s:%d: type must be text or number and required must be y or n" % (name, line))
            if not field_id:
                raise InputError("%s:%d: field_id must not be empty" % (name, line))
            record_seen = seen.setdefault(record, set())
            if field_id in record_seen:
                raise InputError("%s:%d: duplicate field_id %s in %s" % (name, line, show(field_id), record))
            fields = rows.setdefault(record, [])
            if whole(position, name, line, "position") != len(fields) + 1:
                raise InputError("%s:%d: position must be %d" % (name, line, len(fields) + 1))
            size = whole(length, name, line, "length")
            places = whole(decimals, name, line, "decimals") if kind == "number" else 0
            if size < 1 or places > size or (kind == "text" and decimals != ""):
                raise InputError("%s:%d: length or decimals is not usable" % (name, line))
            record_seen.add(field_id)
            fields.append(Field(field_id, kind, size, places, required == "y"))
    except csv.Error:
        raise InputError("%s: not readable as CSV" % name)
    specs: Dict[str, RecordSpec] = {}
    for record in rules.RECORDS:
        fields = rows.get(record, [])
        if record not in counts or counts[record] != len(fields):
            raise InputError("%s: %s needs a field_count row equal to its number of fields" % (name, record))
        index = {f.field_id: i for i, f in enumerate(fields)}
        for needed in rules.NEEDED[record]:
            if needed not in index:
                raise InputError("%s: %s needs the field %s" % (name, record, needed))
        for numeric in ("AJR035", "TU209"):
            if numeric in index and fields[index[numeric]].kind != "number":
                raise InputError("%s: %s must be a number field" % (name, numeric))
        specs[record] = RecordSpec(len(fields), fields, index)
    return specs
