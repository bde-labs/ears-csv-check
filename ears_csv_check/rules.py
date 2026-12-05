MAX_BYTES = 1000000
USAGE = "error: expected --layout layout.csv [--json] FILE..."
LAYOUT_COLUMNS = ("record", "position", "field_id", "type", "length", "decimals", "required")
RECORDS = ("AJR", "AUD", "TU2")
ID_ORDER = ("file-name", "text-fields", "numeric-fields", "record-structure")
NEEDED = {
    "AJR": ("AJR003", "AJR004", "AJR005", "AJR006", "AJR007", "AJR031", "AJR035"),
    "AUD": ("AUD003", "AUD004", "AUD007"),
    "TU2": ("TU203", "TU204", "TU205", "TU209"),
}
DISTRICT = {"AJR": "AJR003", "AUD": "AUD003", "TU2": "TU203"}
MAX_TU2 = 10
DISTRICT_MIN = 1
DISTRICT_MAX = 254
DISTRICT_SKIPPED = 191
NAME_LENGTH = 17
SEVERITIES = ("error", "warning")
