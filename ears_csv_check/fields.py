from typing import List, Tuple

from .layout import Field
from .model import show
from .split import QUOTE, parse_number

MANUAL_TEXT = "(manual: Field Formats, Text Fields)"
MANUAL_NUMBER = "(manual: Field Formats, Numeric Fields)"
Issue = Tuple[str, str]


def check_text(field: Field, position: int, value: str, wrapped: bool) -> List[Issue]:
    who = "%s (field %d)" % (field.field_id, position)
    found: List[Issue] = []
    if value == "":
        if field.required:
            found.append(("error", "%s is empty but the layout says it is required" % who))
        if wrapped:
            found.append(("warning", "%s is an empty field wrapped in double quote characters; do not place them around an empty field %s" % (who, MANUAL_TEXT)))
        return found
    if field.required and value.strip(" ") == "":
        found.append(("error", "%s is empty but the layout says it is required" % who))
    if QUOTE in value:
        found.append(("error", "%s contains a double quote character; text fields may not include double quote marks %s" % (who, MANUAL_TEXT)))
    if len(value) > field.length:
        found.append(("warning", "%s is %d characters, longer than the length %d; the manual says to truncate it %s" % (who, len(value), field.length, MANUAL_TEXT)))
    if value != value.strip(" "):
        found.append(("warning", "%s has leading or trailing spaces; do not fill a field with spaces %s" % (who, MANUAL_TEXT)))
    return found


def check_number(field: Field, position: int, value: str) -> List[Issue]:
    who = "%s (field %d)" % (field.field_id, position)
    if value == "":
        return [("error", "%s is empty but the layout says it is required" % who)] if field.required else []
    if "," in value:
        return [("error", "%s contains a comma; a comma in a number causes the system to think the field ended, causing rejection of the file for bad data %s" % (who, MANUAL_NUMBER))]
    bad = [c for i, c in enumerate(value) if not (c.isascii() and c.isdigit()) and c != "." and not (c == "-" and i == 0)]
    if bad:
        return [("error", "%s contains the character [%s]; numeric fields hold digits, a decimal point and a minus sign only %s" % (who, show(bad[0]), MANUAL_NUMBER))]
    parts = parse_number(value)
    if parts is None:
        return [("error", "%s is not a valid number: use digits, at most one decimal point and a leading minus sign %s" % (who, MANUAL_NUMBER))]
    left, right = parts
    found: List[Issue] = []
    if len(left) > field.length - field.decimals:
        found.append(("error", "%s has %d digits left of the decimal point; the length %d with %d decimals allows %d %s" % (who, len(left), field.length, field.decimals, field.length - field.decimals, MANUAL_NUMBER)))
    if len(right) > field.decimals:
        found.append(("error", "%s has %d digits right of the decimal point; the layout allows %d %s" % (who, len(right), field.decimals, MANUAL_NUMBER)))
    if len(left) > 1 and left[0] == "0":
        found.append(("warning", "%s has leading zeros; do not fill a numeric field with leading zeros %s" % (who, MANUAL_NUMBER)))
    return found
