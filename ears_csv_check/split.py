from typing import List, Optional, Tuple

QUOTE = chr(34)


def split_line(line: str) -> Tuple[List[str], List[bool], bool]:
    """Split one line the way the manual describes, not as RFC 4180 does.

    A field that starts with a double quote ends at the first double quote that is
    followed by a comma or the end of the line. A double quote anywhere else is data.
    """
    fields: List[str] = []
    wrapped: List[bool] = []
    unclosed = False
    n = len(line)
    i = 0
    while True:
        if i < n and line[i] == QUOTE:
            end = -1
            j = i + 1
            while j < n:
                if line[j] == QUOTE and (j + 1 == n or line[j + 1] == ","):
                    end = j
                    break
                j += 1
            if end < 0:
                fields.append(line[i + 1:])
                wrapped.append(True)
                unclosed = True
                break
            fields.append(line[i + 1:end])
            wrapped.append(True)
            i = end + 1
        else:
            j = line.find(",", i)
            if j < 0:
                j = n
            fields.append(line[i:j])
            wrapped.append(False)
            i = j
        if i >= n:
            break
        i += 1
        if i == n:
            fields.append("")
            wrapped.append(False)
            break
    return fields, wrapped, unclosed


def parse_number(text: str) -> Optional[Tuple[str, str]]:
    """Return (digits left, digits right) of a valid number, or None."""
    body = text[1:] if text.startswith("-") else text
    left, dot, right = body.partition(".")
    if not (left + right).isascii() or not (left + right).isdigit() or (dot == "" and right != "") or "." in right:
        return None
    return left, right
