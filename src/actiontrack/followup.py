"""followup: build one follow-up draft per owner and hand it to a Gmail client
(followup/spec.md). Draft creation only: the client interface has a single
operation, ``create_draft``; nothing else is ever called.

Decisions (followup/plan.md section 3):
- ``build_followup`` is pure (no client call, no store write, no clock read);
  ``create_draft`` is the only side effect and takes an injected client.
- Address: NFKD fold, marks stripped, a few non-decomposable letters transliterated
  (Ł->l, Ø->o, Æ->ae, ß->ss ...), lowercase, first token + last token (middle names
  dropped), hyphens kept, every other character removed. Each part must end up
  ``[a-z0-9]+(-[a-z0-9]+)*``; otherwise (single token, non-Latin script) we cannot
  derive an address and fail closed.
- Collisions are checked across every known person; the target is blocked only
  when its own address is shared.
- An assigned name that is not in the known-names registry still gets a draft but
  the plan carries a warning that the address is unverified.
- A first-name query fails closed (D5) when it matches several people or any open
  item with an unresolved owner of that first name.
- The no-op / error outcomes come back as ``FollowupError`` values with a ``kind``;
  ``run_followup`` renders everything and names the exit class for ``cli``.
- The real connector adapter is not part of this stdlib module; the default
  client reports the connector as unavailable.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Literal, Mapping, Protocol

from . import listing, owners
from .store import ItemView, Store

DOMAIN = "coditas.com"
INTRO = "Hi {first}, here are your outstanding action items from recent meetings."
CONNECTOR_MSG = "Gmail connector not available/authorised; no draft created"
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_PART = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_TRANSLIT = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ħ": "h", "ı": "i", "æ": "ae", "œ": "oe", "þ": "th"})
_UNASSIGNED_WORDS = owners.PLACEHOLDERS | {"unassigned"}

ErrorKind = Literal["usage", "unassigned", "unknown", "ambiguous", "nothing", "no_address", "collision"]


# ---- result types -------------------------------------------------------------
@dataclass(frozen=True)
class FollowupPlan:
    owner: str
    recipient: str
    subject: str
    body: str
    open_count: int
    overdue_count: int
    unassigned_report: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class FollowupError:
    kind: ErrorKind
    message: str
    unassigned_report: tuple[str, ...] = ()

    @property
    def is_noop(self) -> bool:
        return self.kind == "nothing"


@dataclass(frozen=True)
class DraftReceipt:
    draft_id: str | None = None


class GmailClient(Protocol):
    """The whole Gmail surface this module may use."""

    def create_draft(self, to: str, subject: str, body: str) -> object: ...


class DraftError(Exception):
    def __init__(self, message: str, ambiguous: bool = False):
        super().__init__(message)
        self.ambiguous = ambiguous


class ConnectorUnavailable(Exception):
    """Raised by a client when the connector is missing or not authorised."""


class UnavailableGmailClient:
    """Default client: no connector is wired into the CLI process."""

    def create_draft(self, to: str, subject: str, body: str) -> object:
        raise ConnectorUnavailable("no Gmail connector is configured")


# ---- address ------------------------------------------------------------------
def _address_part(token: str) -> str | None:
    s = unicodedata.normalize("NFKD", token.casefold().translate(_TRANSLIT))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9-]", "", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s if _PART.fullmatch(s) else None


def derive_address(full_name: str) -> str | None:
    """``firstname.lastname@coditas.com`` or None when it cannot be derived reliably."""
    tokens = full_name.split()
    if len(tokens) < 2:
        return None
    first, last = _address_part(tokens[0]), _address_part(tokens[-1])
    if not first or not last:
        return None
    return f"{first}.{last}@{DOMAIN}"


# ---- helpers ------------------------------------------------------------------
def _clean(text: object) -> str:
    return " ".join(_CONTROL.sub(" ", str(text)).split())


def _known_people(store: Store, items: list[ItemView]) -> list[str]:
    assigned = [i.owner.full_name for i in items if i.owner.state == "resolved" and i.owner.full_name]
    return owners.register_names(store.known_names(), assigned)


def _unassigned_report(items: list[ItemView]) -> tuple[str, ...]:
    rows = [i for i in items if i.status == "open" and i.owner.state == "unassigned"]
    rows.sort(key=lambda i: int(i.id[2:]))
    return tuple(f"{i.id} {_clean(i.task)} (owner text: {_clean(i.owner.raw_text or 'none')})" for i in rows)


def _unresolved_lines(items: list[ItemView]) -> list[str]:
    return [f"  {i.id} {_clean(i.task)} (owner text: {_clean(i.owner.raw_text or i.owner.first_name or '?')})"
            for i in items]


def _fail(kind: ErrorKind, message: str, unassigned: tuple[str, ...] = ()) -> FollowupError:
    return FollowupError(kind, message, unassigned)


def _due_text(it: ItemView) -> str:
    raw = _clean(it.due_raw) if it.due_raw else ""
    if it.due_date is None:
        return f"no due date (from '{raw}')" if raw else "no due date"
    iso = it.due_date.isoformat()
    if it.due_confidence == "low" and raw and raw != iso:
        return f"due {iso} (from '{raw}')"
    return f"due {iso}"


def _source_text(it: ItemView) -> str:
    latest = it.occurrences[-1]
    label = latest.meeting_date.isoformat() if latest.meeting_date else "meeting"
    return f"{label} ({_clean(latest.source_file)})"


def _item_line(it: ItemView, store: Store) -> str:
    parts = [f"- {_clean(it.task)} - {_due_text(it)}; source: {_source_text(it)}"]
    for rid in it.related:
        other = store.get(rid)
        if other is not None and "possible_duplicate" in it.flags:
            parts.append(f"possibly the same as: {_clean(other.task)}")
    if "weekday_date_conflict" in it.flags:
        parts.append("note: weekday and date in the notes disagree")
    return "; ".join(parts)


def _compose(first: str, overdue: list[ItemView], open_: list[ItemView], store: Store) -> str:
    lines = [INTRO.format(first=first)]
    if overdue:
        lines += ["", "Overdue"] + [_item_line(i, store) for i in overdue]
    if open_:
        lines += ["", "Open"] + [_item_line(i, store) for i in open_]
    return "\n".join(lines)


# ---- target resolution --------------------------------------------------------
def _resolve_target(query: str, people: list[str], items: list[ItemView]) -> str | FollowupError:
    q = owners.fold(query)
    unassigned = _unassigned_report(items)
    if not q:
        return _fail("usage", "owner must not be blank")
    if q in _UNASSIGNED_WORDS:
        text = "no draft: unassigned items are never emailed"
        if unassigned:
            text += "; assign them first with: actiontrack assign <id> \"<Full Name>\""
        else:
            text += "; there are no unassigned open items"
        return _fail("unassigned", text, unassigned)

    if " " in q:
        for name in people:
            if owners.fold(name) == q:
                return name
        same_first = owners.candidates_for_first_name(q.split()[0], people)
        hint = f" Known people named {q.split()[0]!r}: {', '.join(same_first)}." if same_first else ""
        return _fail("unknown", f"No known person named {_clean(query)!r}; no draft created.{hint}")

    candidates = owners.candidates_for_first_name(q, people)
    unresolved = [i for i in items if i.status == "open" and i.owner.state == "unresolved"
                  and owners.fold(i.owner.first_name or i.owner.raw_text) == q]
    if len(candidates) == 1 and not unresolved:
        return candidates[0]
    if not candidates and not unresolved:
        return _fail("unknown", f"No known person named {_clean(query)!r}; no draft created.")
    lines = [f"Cannot create a draft for {_clean(query)!r}: the name is ambiguous or has unresolved items."]
    if candidates:
        lines.append("Candidates: " + ", ".join(candidates))
    if unresolved:
        lines.append("Unresolved items:")
        lines += _unresolved_lines(unresolved)
    lines.append('Fix with: actiontrack assign <id> "<Full Name>", or re-run with the full name.')
    return _fail("ambiguous", "\n".join(lines))


# ---- build --------------------------------------------------------------------
def build_followup(owner_query: str, store: Store, today: date) -> FollowupPlan | FollowupError:
    """Pure: reads the store, never writes it, never calls a client."""
    items = store.all()
    people = _known_people(store, items)
    target = _resolve_target(owner_query, people, items)
    if isinstance(target, FollowupError):
        return target
    unassigned = _unassigned_report(items)

    mine = [i for i in items if i.status == "open" and i.owner.state == "resolved"
            and owners.same_person(i.owner.full_name, target)]
    if not mine:
        return _fail("nothing", f"{target} has no open or overdue items; no draft created.", unassigned)

    address = derive_address(target)
    if address is None:
        return _fail("no_address", f"Cannot derive an email address from {target!r}; no draft created.", unassigned)
    clashes = [p for p in people if owners.fold(p) != owners.fold(target) and derive_address(p) == address]
    if clashes:
        return _fail("collision", f"Address collision: {', '.join([target, *clashes])} all map to {address}; "
                     "no draft created for any of them.", unassigned)

    ordered = sorted(mine, key=lambda i: listing.sort_key(i, today))
    overdue = [i for i in ordered if listing.is_overdue(i, today)]
    rest = [i for i in ordered if not listing.is_overdue(i, today)]
    subject = f"Action items — {len(ordered)} open ({len(overdue)} overdue)"
    warnings = ()
    if not any(owners.fold(n) == owners.fold(target) for n in store.known_names()):
        warnings = (f"{target} is not in the known-people registry; the address {address} is unverified.",)
    return FollowupPlan(target, address, subject, _compose(target.split()[0], overdue, rest, store),
                        len(ordered), len(overdue), unassigned, warnings)


# ---- side effect ----------------------------------------------------------------
def create_draft(plan: FollowupPlan, client: GmailClient) -> DraftReceipt:
    """Create exactly one draft. Any failure -> DraftError; nothing else is touched."""
    try:
        raw = client.create_draft(plan.recipient, plan.subject, plan.body)
    except TimeoutError:
        raise DraftError(f"{CONNECTOR_MSG}. The request timed out, so a draft may already exist: "
                         "check Drafts before retrying.", ambiguous=True) from None
    except Exception:
        raise DraftError(CONNECTOR_MSG) from None
    if isinstance(raw, Mapping):
        raw = raw.get("id") or raw.get("draft_id")
    return DraftReceipt(raw if isinstance(raw, str) and raw.strip() else None)


# ---- orchestration + rendering ---------------------------------------------------
@dataclass(frozen=True)
class FollowupRun:
    exit_kind: Literal["ok", "noop", "operational", "usage"]
    stdout: str = ""
    stderr: str = ""


def _unassigned_block(report: tuple[str, ...]) -> str:
    if not report:
        return ""
    lines = ["", "Unassigned items (never emailed; see `actiontrack list --owner unassigned`):"]
    return "\n".join(lines + [f"  {r}" for r in report]) + "\n"


def run_followup(owner_query: str, store: Store, today: date,
                 client_factory: Callable[[], GmailClient] = UnavailableGmailClient) -> FollowupRun:
    """Build, create the draft and render the report. The store is never written."""
    plan = build_followup(owner_query, store, today)
    if isinstance(plan, FollowupError):
        if plan.kind == "usage":
            return FollowupRun("usage", stderr=plan.message + "\n")
        text = plan.message + "\n" + _unassigned_block(plan.unassigned_report)
        if plan.is_noop:
            return FollowupRun("noop", stdout=text)
        return FollowupRun("operational", stderr=text)
    try:
        receipt = create_draft(plan, client_factory())
    except DraftError as exc:
        return FollowupRun("operational", stderr=f"{exc}\n")
    where = f"draft id {receipt.draft_id}" if receipt.draft_id else "check your Gmail Drafts folder"
    lines = [
        f"Draft created for {plan.owner} <{plan.recipient}>",
        f"  items: {plan.open_count} open ({plan.overdue_count} overdue)",
        f"  where: {where}",
        "Nothing was sent. Review the draft in Gmail and send it yourself.",
    ]
    lines += [f"warning: {w}" for w in plan.warnings]
    return FollowupRun("ok", stdout="\n".join(lines) + "\n" + _unassigned_block(plan.unassigned_report))
