"""parser: pure text -> ParsedNote (parser/spec.md).

Turns one markdown note into raw, unresolved data: metadata strings and raw
action items. No file I/O, no clock, no owner matching, no date arithmetic.
``parse_note`` never raises; on internal trouble it returns what it had plus a
warning.

Decisions (parser/plan.md section 3):
- ``Attendees:`` present but empty -> ``attendees_present`` True, list empty.
- Duplicate ``Date:`` / ``Attendees:`` / title lines: the first wins.
- Header lines are only read before the first ``##`` heading (or first item).
- Only ``<bullet> [ <x|X|space> ]`` followed by whitespace or end of line is a
  checkbox. ``- []``, ``- [ ]task``, ``-[ ] task``, ``[y]``, ``1. [ ]`` are not.
- Empty checkbox / ACTION / table-action text is skipped with a warning.
- Multi-owner text ("Priya and Rahul") is returned whole as ``owner_text``.
- Two dates in a line: the trailing due phrase wins.
- Fences close CommonMark-style (same char, length >= opener).
- Text after a closed ``<!-- -->`` on the same line is parsed normally.
- Unclosed fence / comment: the rest of the file is excluded, with a warning.
- Lone ``\\r`` is a line break. Lines over MAX_LINE chars are kept whole as the
  task (no owner/due split) to keep scanning linear.
- Attendee cleaning keeps the period of a one-letter initial ("Priya N.").
- A due phrase is only split off when it looks like a date or deadline word
  (weekday, month/day, ISO, EOD, ASAP, end of week, ...); ``by hand`` is not
  one. ``from <date>`` keeps the word ``from`` in ``due_text``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

Form = Literal["checkbox", "action", "table"]
LookalikeKind = Literal["quote", "fence", "comment"]

MAX_LINE = 2000


@dataclass(frozen=True)
class RawItem:
    owner_text: str | None
    task_text: str
    due_text: str | None
    checked: bool
    line: int
    form: Form


@dataclass(frozen=True)
class Lookalike:
    line: int
    kind: LookalikeKind


@dataclass
class ParsedNote:
    title: str | None = None
    date_text: str | None = None
    attendees: list[str] = field(default_factory=list)
    attendees_present: bool = False
    items: list[RawItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    skipped_lookalikes: list[Lookalike] = field(default_factory=list)


# ---- patterns ---------------------------------------------------------------
_CHECK = re.compile(r"[ \t]*[-*+][ \t]+\[([ xX])\](?:[ \t]+(.*))?$")
_ACTION = re.compile(r"[ \t]*(?:[-*+][ \t]+)?action[ \t]*:(.*)$", re.I)
_FENCE_OPEN = re.compile(r"[ \t]*(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE = re.compile(r"[ \t]*(`{3,}|~{3,})[ \t]*$")
_SEP = re.compile(r"[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
_UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")
_TITLE = re.compile(r"#[ \t]+meeting[ \t]*:(.*)$", re.I)
_META = re.compile(
    r"[ \t]*(?:[-*][ \t]+)?(?:\*\*|__)?(date|attendees)[ \t]*(?:\*\*|__)?[ \t]*:[ \t]*(?:\*\*|__)?(.*)$", re.I)
_H2 = re.compile(r"#{2,}\s")
_YKV = re.compile(r"([A-Za-z_][\w -]*):[ \t]*(.*)$")
_YITEM = re.compile(r"[ \t]*-[ \t]+(.*)$")
_LINK = re.compile(r"\[([^\[\]]*)\]\([^()\s]*\)")
_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

_MON = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
        r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_WD = r"(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday|s)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
_ORD = r"(?:st|nd|rd|th)?"
_DATELIKE = re.compile(
    rf"(?:(?:{_WD},?\s+)?(?:[0-9]{{1,2}}{_ORD}\s+{_MON}\.?|{_MON}\.?\s+[0-9]{{1,2}}{_ORD})(?:,?\s+[0-9]{{4}})?"
    rf"|[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}"
    rf"|(?:next\s+|this\s+)?{_WD}"
    rf"|{_MON}"
    rf"|mid[\s-]+{_MON}"
    rf"|(?:next|this)\s+(?:week|month)"
    rf"|end\s+of\s+(?:the\s+)?(?:next\s+)?(?:day|week|month)"
    rf"|eod(?:\s+(?:today|tomorrow))?|eow|eom|cob|today|tomorrow|tonight|asap)",
    re.I | re.A)

_KW = re.compile(r"(?<!\S)(by|due|before|on|from)\s+", re.I)
_DUE_PREP = re.compile(r"(?:on|by)\s+", re.I)
_DASH_SEP = re.compile(r"\s[—–-]{1,2}\s+")
_TO = re.compile(r"\sto\s", re.I)
_COLON = re.compile(r":(?:\s|$)")
_CONNECTORS = {"and", "&", "with", "+", "/"}
_BAD_OWNER_CHARS = set("0123456789:;!?,\"<>[]{}|=")


# ---- public entry -----------------------------------------------------------
def parse_note(text: str) -> ParsedNote:
    note = ParsedNote()
    try:
        _parse(text, note)
    except Exception as exc:  # never throw: return partial result plus a warning
        note.warnings.append(f"internal parser error: {type(exc).__name__}")
    return note


# ---- helpers ----------------------------------------------------------------
def _is_lookalike(s: str) -> bool:
    return bool(_CHECK.match(s) or _ACTION.match(s))


def _clean_markup(s: str) -> str:
    if len(s) > MAX_LINE:
        return s
    return _LINK.sub(r"\1", s).replace("**", "").replace("__", "").replace("`", "")


def _tidy(s: str) -> str:
    return s.strip(" \t—–-,;:")


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1].strip()
    return v


def _clean_attendee(a: str) -> str:
    a = a.strip().lstrip("@").strip()
    while a and a[-1] in ".,;:":
        if a[-1] == "." and re.search(r"(?:^|\s)\w\.$", a):
            break  # one-letter initial such as "Priya N."
        a = a[:-1].rstrip()
    return a


def _split_attendees(value: str) -> list[str]:
    out = (_clean_attendee(p) for p in value.split(","))
    return [a for a in out if a]


def _is_datelike(t: str) -> bool:
    t = t.strip(" .,;!?")
    return 0 < len(t) <= 40 and _DATELIKE.fullmatch(t) is not None


# ---- front matter -----------------------------------------------------------
def _parse_yaml(block: list[str]) -> dict[str, object] | None:
    """Tolerant mini parser for date/attendees/title. None means malformed."""
    data: dict[str, object] = {}
    key: str | None = None
    for raw in block:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = _YKV.match(raw)
        if m:
            key, val = m[1].strip().lower(), m[2].strip()
            if val == "":
                data[key] = []
            elif val.startswith("["):
                if not val.endswith("]"):
                    return None
                data[key] = [_unquote(p) for p in val[1:-1].split(",")]
            else:
                data[key] = _unquote(val)
            continue
        m = _YITEM.match(raw)
        if m and key is not None and isinstance(data.get(key), list):
            data[key].append(_unquote(m[1]))  # type: ignore[union-attr]
            continue
        return None
    return data


# ---- owner / task / due splitting ------------------------------------------
def _extract_due(text: str) -> tuple[str, str | None]:
    off = max(0, len(text) - 100)
    w = text[off:]
    if off:  # do not start the window in the middle of a word
        sp = w.find(" ")
        if sp < 0:
            return text, None
        off += sp + 1
        w = w[sp + 1:]

    for m in reversed(list(_KW.finditer(w))):
        kw = m[1]
        tail = w[m.end():]
        if kw.lower() == "due":
            tail = _DUE_PREP.sub("", tail, count=1)
        tail = tail.rstrip(" .,;")
        if _is_datelike(tail):
            return text[:off + m.start()], (f"{kw} {tail}" if kw.lower() == "from" else tail)

    for m in reversed(list(_DASH_SEP.finditer(w))):
        tail = w[m.end():].rstrip(" .,;")
        if _is_datelike(tail):
            return text[:off + m.start()], tail

    isos = list(_ISO.finditer(w))
    if isos:
        m = isos[-1]
        if not w[m.end():].strip(" .,;"):
            return text[:off + m.start()], m[0]
        return text, m[0]
    return text, None


def _valid_owner(c: str) -> bool:
    c = c.strip()
    if not c or len(c) > 60:
        return False
    tokens = c.split()
    if len(tokens) > 4:
        return False
    for k, tok in enumerate(tokens):
        t = tok.strip("()")
        if not t:
            return False
        if k > 0 and t.lower() in _CONNECTORS:
            continue
        if _BAD_OWNER_CHARS & set(t):
            return False
        at = t.startswith("@")
        core = t.lstrip("@")
        if not core or not core[0].isalpha():
            return False
        if core[0].islower() and not at:
            return False
    return True


def _clean_owner(c: str) -> str:
    return c.strip().lstrip("@").strip()


def _extract_owner(core: str) -> tuple[str | None, str]:
    cands: list[tuple[int, int, str]] = []  # (position, rest_start, candidate)
    m = _COLON.search(core[:80])
    if m:
        cands.append((m.start(), m.end(), core[:m.start()]))
    m = _TO.search(core[:100])
    if m:
        cands.append((m.start(), m.end(), core[:m.start()]))
    for _, rest_at, cand in sorted(cands):
        if core[rest_at:].strip() and _valid_owner(cand):
            return _clean_owner(cand), core[rest_at:]

    p, sep = max(((core.rfind(s), s) for s in (" — ", " – ", " - ", " -- ")), key=lambda t: t[0])
    if p > 0:
        cand = core[p + len(sep):]
        if len(cand.split()) <= 3 and _valid_owner(cand) and not _is_datelike(cand):
            return _clean_owner(cand), core[:p]
    return None, core


def _split(text: str) -> tuple[str | None, str, str | None]:
    text = " ".join(_clean_markup(text).split())
    if len(text) > MAX_LINE:
        return None, text, None
    core, due = _extract_due(text)
    owner, task = _extract_owner(core)
    task = _tidy(task)
    if not task:  # splitting left nothing: keep the whole line, never drop it
        return None, text, None
    return owner, task, due


# ---- tables -----------------------------------------------------------------
def _split_row(s: str) -> list[str]:
    s = s.strip()
    cells = _UNESCAPED_PIPE.split(s)
    if s.startswith("|"):
        cells = cells[1:]
    if cells and s.endswith("|") and not s.endswith("\\|"):
        cells = cells[:-1]
    return [c.replace("\\|", "|").strip() for c in cells]


def _table_columns(header: str) -> dict[str, int] | None:
    names = [re.sub(r"[*_`]", "", c).strip().lower() for c in _split_row(header)]
    cols: dict[str, int] = {}
    for want in ("owner", "action", "due"):
        for idx, n in enumerate(names):
            if n.startswith(want) and idx not in cols.values():
                cols[want] = idx
                break
        else:
            return None
    return cols


_EMPTY_CELL = {"", "-", "—", "–"}


def _table_item(note: ParsedNote, row: str, cols: dict[str, int], lineno: int) -> None:
    cells = _split_row(row)
    if not any(cells):
        return
    ai, oi, di = cols["action"], cols["owner"], cols["due"]
    task = " ".join(_clean_markup(cells[ai]).split()) if ai < len(cells) else ""
    if not task:
        note.warnings.append(f"line {lineno}: table row has no action text; skipped")
        return
    owner = _clean_owner(cells[oi]) if oi < len(cells) else ""
    if di >= len(cells):
        note.warnings.append(f"line {lineno}: table row missing Due column")
        due = ""
    else:
        due = cells[di]
    note.items.append(RawItem(owner if owner not in _EMPTY_CELL else None, task,
                              due if due not in _EMPTY_CELL else None, False, lineno, "table"))


# ---- comments ---------------------------------------------------------------
def _strip_comments(s: str) -> tuple[str, list[str], bool]:
    """Return (visible text, hidden segments, comment_left_open)."""
    if "<!--" not in s:
        return s, [], False
    visible: list[str] = []
    hidden: list[str] = []
    pos = 0
    while True:
        a = s.find("<!--", pos)
        if a < 0:
            visible.append(s[pos:])
            return "".join(visible), hidden, False
        visible.append(s[pos:a])
        b = s.find("-->", a + 4)
        if b < 0:
            hidden.append(s[a + 4:])
            return "".join(visible), hidden, True
        hidden.append(s[a + 4:b])
        pos = b + 3


# ---- main scan --------------------------------------------------------------
def _parse(text: object, note: ParsedNote) -> None:
    if isinstance(text, (bytes, bytearray)):
        text = bytes(text).decode("utf-8", "replace")
    elif not isinstance(text, str):
        text = "" if text is None else str(text)
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    n = len(lines)

    yaml_date: str | None = None
    yaml_title: str | None = None
    yaml_att: list[str] | None = None
    hdr_date: str | None = None
    hdr_title: str | None = None
    hdr_att: list[str] | None = None

    start = 0
    hdr_from = 0
    if lines[0].rstrip() == "---":
        close = next((j for j in range(1, n) if lines[j].rstrip() in ("---", "...")), -1)
        data = _parse_yaml(lines[1:close]) if close > 0 else None
        if data is None:
            why = "not closed" if close < 0 else "could not be parsed"
            note.warnings.append(f"malformed front matter ({why}); falling back to header lines")
            # the broken block is not a header: do not read date/attendees out of it
            hdr_from = close + 1 if close > 0 else next(
                (j for j in range(1, n) if not (_YKV.match(lines[j]) or _YITEM.match(lines[j]))), n)
        else:
            start = close + 1
            d = data.get("date")
            yaml_date = d if isinstance(d, str) and d else None
            t = data.get("title")
            yaml_title = t if isinstance(t, str) and t else None
            a = data.get("attendees")
            if isinstance(a, list):
                yaml_att = [x for x in (_clean_attendee(i) for i in a) if x]
            elif isinstance(a, str):
                yaml_att = _split_attendees(a)

    in_fence: tuple[str, int, int] | None = None  # (char, length, opening line)
    in_comment: int | None = None  # opening line
    table: dict[str, int] | None = None
    header_open = True
    skipped = note.skipped_lookalikes

    i = start
    while i < n:
        lineno = i + 1
        raw = lines[i]
        i += 1

        if in_fence:
            m = _FENCE_CLOSE.match(raw)
            if m and m[1][0] == in_fence[0] and len(m[1]) >= in_fence[1]:
                in_fence = None
            elif _is_lookalike(raw):
                skipped.append(Lookalike(lineno, "fence"))
            continue

        s = raw
        if in_comment is not None:
            end = raw.find("-->")
            if end < 0:
                if _is_lookalike(raw):
                    skipped.append(Lookalike(lineno, "comment"))
                continue
            if _is_lookalike(raw[:end]):
                skipped.append(Lookalike(lineno, "comment"))
            s = raw[end + 3:]
            in_comment = None

        s, hidden, opened = _strip_comments(s)
        if hidden and any(_is_lookalike(h) for h in hidden):
            skipped.append(Lookalike(lineno, "comment"))
        if opened:
            in_comment = lineno

        if not s.strip():
            table = None
            continue

        ls = s.lstrip()
        if ls[0] == ">":
            if _is_lookalike(ls.lstrip("> \t")):
                skipped.append(Lookalike(lineno, "quote"))
            table = None
            continue

        m = _FENCE_OPEN.match(s)
        if m and not (m[1][0] == "`" and "`" in m[2]):
            in_fence = (m[1][0], len(m[1]), lineno)
            table = None
            continue

        if header_open and lineno > hdr_from:
            if _H2.match(s):
                header_open = False
            else:
                m = _TITLE.match(s)
                if m:
                    if hdr_title is None and m[1].strip():
                        hdr_title = m[1].strip()
                    continue
                m = _META.match(s)
                if m:
                    label, val = m[1].lower(), m[2].strip().removesuffix("**").removesuffix("__").strip()
                    if label == "date":
                        if hdr_date is None and val:
                            hdr_date = val
                    elif hdr_att is None:
                        hdr_att = _split_attendees(val)
                    continue

        if table is not None:
            if "|" in s:
                _table_item(note, s, table, lineno)
                continue
            table = None
        elif "|" in s and i < n and "|" in lines[i] and _SEP.match(lines[i]):
            cols = _table_columns(s)
            if cols is not None:
                table = cols
                header_open = False
                i += 1  # skip the separator row
                continue

        m = _CHECK.match(s)
        if m:
            _add_item(note, (m[2] or ""), m[1] in "xX", lineno, "checkbox")
            header_open = False
            continue
        m = _ACTION.match(s)
        if m:
            _add_item(note, m[1], False, lineno, "action")
            header_open = False

    if in_fence:
        note.warnings.append(f"unclosed code fence opened at line {in_fence[2]}; rest of file ignored")
    if in_comment is not None:
        note.warnings.append(f"unclosed HTML comment opened at line {in_comment}; rest of file ignored")

    note.title = yaml_title or hdr_title
    note.date_text = yaml_date or hdr_date
    if yaml_att is not None:
        note.attendees, note.attendees_present = yaml_att, True
    elif hdr_att is not None:
        note.attendees, note.attendees_present = hdr_att, True


def _add_item(note: ParsedNote, body: str, checked: bool, lineno: int, form: Form) -> None:
    body = body.strip()
    if not body:
        note.warnings.append(f"line {lineno}: empty {form} text; skipped")
        return
    if len(body) > MAX_LINE:
        note.warnings.append(f"line {lineno}: very long line kept whole as the task")
    owner, task, due = _split(body)
    note.items.append(RawItem(owner, task, due, checked, lineno, form))
