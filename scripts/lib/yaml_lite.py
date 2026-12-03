"""Minimal YAML subset parser (stdlib only).

Supported: block mappings, block sequences, flow sequences, quoted/plain
scalars, booleans, null, numbers and comments. Anything else raises
YamlError instead of being guessed, so config typos fail loudly.

Deliberately unsupported: anchors, aliases, multi-line scalars, tags,
merge keys, non-ASCII keys.
"""

from __future__ import annotations

import re

__all__ = ["YamlError", "load", "loads"]

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*\s*:")


class YamlError(ValueError):
    pass


def load(path: str | bytes | object) -> object:
    with open(path, "r", encoding="utf-8") as fh:
        return loads(fh.read(), origin=str(path))


def loads(text: str, origin: str = "<string>") -> object:
    lines: list[tuple[int, str, int]] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        leading = line[: len(line) - len(line.lstrip())]
        if "\t" in leading:
            raise YamlError(f"{origin}:{number}: tab indentation is not supported")
        indent = len(leading)
        lines.append((indent, line.strip(), number))
    if not lines:
        return {}
    value, index = _parse_node(lines, 0, lines[0][0], origin)
    if index != len(lines):
        raise YamlError(f"{origin}:{lines[index][2]}: unexpected indentation")
    return value


def _parse_node(lines, index, indent, origin):
    if lines[index][0] != indent:
        raise YamlError(f"{origin}:{lines[index][2]}: unexpected indentation")
    if lines[index][1].startswith("-"):
        return _parse_list(lines, index, indent, origin)
    return _parse_map(lines, index, indent, origin)


def _parse_map(lines, index, indent, origin):
    result: dict[str, object] = {}
    while index < len(lines):
        line_indent, body, number = lines[index]
        if line_indent < indent or body.startswith("-"):
            break
        if line_indent > indent:
            raise YamlError(f"{origin}:{number}: unexpected indentation")
        if not _KEY_RE.match(body):
            raise YamlError(f"{origin}:{number}: expected 'key: value'")
        key, _, rest = body.partition(":")
        key = key.strip()
        rest = rest.strip()
        index += 1
        if rest:
            result[key] = _scalar(rest, origin, number)
        elif index < len(lines) and lines[index][0] > indent:
            result[key], index = _parse_node(lines, index, lines[index][0], origin)
        else:
            result[key] = None
    return result, index


def _parse_list(lines, index, indent, origin):
    result: list[object] = []
    while index < len(lines):
        line_indent, body, number = lines[index]
        if line_indent != indent or not body.startswith("-"):
            break
        item = body[1:].strip()
        index += 1
        if not item:
            if index < len(lines) and lines[index][0] > indent:
                value, index = _parse_node(lines, index, lines[index][0], origin)
            else:
                value = None
            result.append(value)
            continue
        if _KEY_RE.match(item):
            block = [(indent + 2, item, number)]
            while index < len(lines) and lines[index][0] > indent:
                block.append(lines[index])
                index += 1
            value, consumed = _parse_map(block, 0, indent + 2, origin)
            if consumed != len(block):
                raise YamlError(f"{origin}:{block[consumed][2]}: unexpected indentation")
            result.append(value)
        else:
            result.append(_scalar(item, origin, number))
    return result, index


def _strip_comment(line: str) -> str:
    quote = None
    for pos, char in enumerate(line):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char == "#" and (pos == 0 or line[pos - 1].isspace()):
            return line[:pos]
    return line


def _scalar(text: str, origin: str = "<string>", number: int = 0):
    value = text.strip()
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part, origin, number) for part in _split_flow(inner, origin, number)]
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    lowered = value.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    if lowered in ("null", "~"):
        return None
    for cast in (int, float):
        try:
            return cast(value)
        except ValueError:
            pass
    return value


def _split_flow(text: str, origin: str, number: int) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    quote = None
    depth = 0
    for char in text:
        if quote:
            buf.append(char)
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
            buf.append(char)
        elif char in "[{":
            depth += 1
            buf.append(char)
        elif char in "]}":
            depth -= 1
            buf.append(char)
        elif char == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(char)
    if quote or depth:
        raise YamlError(f"{origin}:{number}: unterminated flow collection")
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts
