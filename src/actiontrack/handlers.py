"""handlers: thin adapters from the command modules to cli's handler signature.

No business logic lives here: each handler loads the store, calls one module
(``ingest``/``listing``/``store``/``followup``), and maps the outcome to a
``cli.Result``. Store problems become ``cli.OperationalError`` (exit 1) so the
top-level guard prints one clean line and leaves the store untouched.

The Gmail connector is not reachable from this stdlib process, so ``followup``
uses ``followup.UnavailableGmailClient`` unless a factory is injected via
``make_handlers(gmail_factory=...)``.
"""

from __future__ import annotations

from typing import Any, Callable

from . import followup, ingest, listing, owners, report, store
from .results import Kind, OperationalError, Result

# cli's ParsedArgs / RunContext / Handler are duck-typed here: modules never import cli.
ParsedArgs = RunContext = Any
Handler = Callable[[Any, Any], Result]

_KINDS = {"ok": Kind.OK, "noop": Kind.NOOP, "operational": Kind.OPERATIONAL, "usage": Kind.USAGE}


def _load(ctx: RunContext) -> store.Store:
    try:
        return store.Store.load(ctx.data_path)
    except store.StoreError as exc:
        raise OperationalError(str(exc)) from exc


def _save(st: store.Store) -> None:
    try:
        st.save()
    except store.StoreError as exc:
        raise OperationalError(str(exc)) from exc


def handle_ingest(parsed: ParsedArgs, ctx: RunContext) -> Result:
    try:
        result = ingest.ingest_folder(parsed.args[0], ctx.data_path, ctx.today)
    except ingest.IngestRunError as exc:
        raise OperationalError(str(exc)) from exc
    return Result(Kind.OK, stdout=report.render_ingest_report(result))


def handle_list(parsed: ParsedArgs, ctx: RunContext) -> Result:
    st = _load(ctx)
    text = listing.render_list(
        st.all(), ctx.today,
        owner=parsed.options.get("--owner"),
        status=parsed.options.get("--status"),
        due_before=parsed.options.get("--due-before"),
    )
    return Result(Kind.OK, stdout=text)


def handle_done(parsed: ParsedArgs, ctx: RunContext) -> Result:
    given = parsed.args[0]
    st = _load(ctx)
    before = st.get(given)
    res = st.mark_done(given)
    msg = listing.done_message(res, before.task if before else None, given) + "\n"
    if res.kind == "not_found":
        return Result(Kind.OPERATIONAL, stderr=msg)
    _save(st)
    return Result(Kind.NOOP if res.kind == "already_done" else Kind.OK, stdout=msg)


def handle_assign(parsed: ParsedArgs, ctx: RunContext) -> Result:
    given, name = parsed.args
    st = _load(ctx)
    try:
        res = st.set_owner(given, name)
    except owners.InvalidName as exc:
        return Result(Kind.OPERATIONAL, stderr=f"actiontrack: {exc}\n")
    if res.kind == "not_found" or res.item is None:
        return Result(Kind.OPERATIONAL, stderr=f"No item with id {listing._clean(given)}\n")
    _save(st)
    lines = [
        f"Assigned {res.item.id}: {listing._clean(res.item.task)}",
        f"  old owner: {listing.owner_cell(res.previous)}",
        f"  new owner: {listing.owner_cell(res.item.owner)}",
    ]
    if res.absorbed:
        lines.append(f"  merged duplicate item(s): {', '.join(res.absorbed)}")
    if res.warning:
        lines.append(f"warning: {res.warning}")
    return Result(Kind.OK, stdout="\n".join(lines) + "\n")


def make_handlers(
    gmail_factory: Callable[[], followup.GmailClient] = followup.UnavailableGmailClient,
) -> dict[str, Handler]:
    def handle_followup(parsed: ParsedArgs, ctx: RunContext) -> Result:
        st = _load(ctx)  # read-only: followup never writes the store
        run = followup.run_followup(parsed.args[0], st, ctx.today.date, gmail_factory)
        return Result(_KINDS[run.exit_kind], stdout=run.stdout, stderr=run.stderr)

    return {
        "ingest": handle_ingest,
        "list": handle_list,
        "done": handle_done,
        "assign": handle_assign,
        "followup": handle_followup,
    }
