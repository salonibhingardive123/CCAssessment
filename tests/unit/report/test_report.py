"""report unit tests (report/test-cases.md). Hand-built IngestResults; no I/O."""

from __future__ import annotations

import builtins
import random
import re
from datetime import date
from pathlib import Path

import pytest

from actiontrack import clock, ingest, report
from actiontrack.ingest import IngestEvent as E
from actiontrack.ingest import IngestResult
from actiontrack.report import render_ingest_report

TODAY = clock.Today(date(2026, 10, 5), True)


def result(*events, **kw) -> IngestResult:
    kw.setdefault("folder", "notes")
    kw.setdefault("today", TODAY)
    return IngestResult(events=tuple(events), **kw)


def sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"(\d+)\. (.+)$", line)
        if m and not line.startswith(" "):
            cur = out.setdefault(m.group(2), [])
        elif cur is not None and line.strip():
            cur.append(line.strip())
    return out


# ---- structure ----------------------------------------------------------------
def test_RP_S01_all_sections_in_order():
    text = render_ingest_report(result())
    heads = [m.group(2) for m in re.finditer(r"^(\d+)\. (.+)$", text, re.M)]
    assert heads == list(report.TITLES) and len(heads) == 14
    assert [int(m.group(1)) for m in re.finditer(r"^(\d+)\. ", text, re.M)] == list(range(1, 15))


def test_RP_S02_S03_empty_result_all_none():
    s = sections(render_ingest_report(result()))
    for title in report.TITLES[2:]:
        assert s[title] == ["none"], title


def test_RP_S04_S05_header_override_and_no_timestamp():
    text = render_ingest_report(result())
    assert "Today: 2026-10-05 (override)" in text
    assert "Folder: notes" in text
    assert not re.search(r"\d{2}:\d{2}", text)
    plain = render_ingest_report(result(today=clock.Today(date(2026, 10, 5), False)))
    assert "Today: 2026-10-05" in plain and "override" not in plain


def test_RP_S06_S07_summary_numbers():
    r = result(files_found=5, files_processed=3, files_skipped=1, files_ignored=1, items_found=7,
               items_new=4, items_unchanged=3, items_done_on_ingest=2, lookalikes_skipped=6)
    s = sections(render_ingest_report(r))["Summary"]
    assert s[0] == "Files: found 5, processed 3, skipped 1, ignored 1"
    assert s[1] == "Items: found 7, new 4, unchanged 3, marked done on ingest 2"
    assert s[2] == "Look-alike lines skipped: 6"
    assert r.files_found == r.files_processed + r.files_skipped + r.files_ignored


def test_RP_D02_no_changes_line():
    assert "No changes since last ingest." in render_ingest_report(result(no_changes=True))
    assert "No changes" not in render_ingest_report(result())


# ---- content ------------------------------------------------------------------
def test_RP_C01_processed_one_line_per_file_with_count():
    s = sections(render_ingest_report(result(E("a.md", "processed", "3 items"), E("b.md", "processed", "0 items"))))
    assert s["Files processed"] == ["a.md  3 items", "b.md  0 items"]


def test_RP_C02_C04_skipped_and_ignored_vocabulary():
    s = sections(render_ingest_report(result(
        E("2026-09-09-notes-final-v2.md", "file_skipped", ingest.EMPTY),
        E("scratch.md", "file_skipped", ingest.UNREADABLE),
        E("bad.md", "file_skipped", "parse error: boom"),
        E("2026-09-19-offsite-draft.txt", "file_ignored", "not .md"))))
    assert s["Skipped / malformed files"] == [
        "2026-09-09-notes-final-v2.md  empty file",
        "bad.md  parse error: boom",
        "scratch.md  not readable text (binary/garbage)"]
    assert s["Ignored files"] == ["2026-09-19-offsite-draft.txt  ignored (not .md)"]


def test_RP_C03_parse_error_single_line_and_truncated():
    msg = "parse error: " + "line one\nline two " * 50
    text = render_ingest_report(result(E("x.md", "file_skipped", msg)))
    body = sections(text)["Skipped / malformed files"]
    joined = " ".join(body)
    assert joined.endswith("...") and "\n" not in joined
    assert len(joined) < len(msg)


def test_RP_C05_salvaged_lists_missing_parts_and_unresolved_dues():
    s = sections(render_ingest_report(result(
        E("untitled.md", "salvaged_unknown_meeting_date", "no meeting date, no attendee list"),
        E("untitled.md", "unparseable_date", "due 'next week' left undated (no_anchor)", 4, "A-0001"))))
    assert s["Salvaged notes"] == [
        "untitled.md  ingested with no meeting date, no attendee list",
        "A-0001  untitled.md:4  due date unresolved: due 'next week' left undated (no_anchor)"]


def test_RP_C06_lookalikes_count_file_line():
    s = sections(render_ingest_report(result(
        E("a.md", "item_skipped", "quote", 3), E("a.md", "item_skipped", "fence", 9),
        E("b.md", "item_skipped", "comment", 2), E("b.md", "item_skipped", "line 7: empty task text; skipped"))))
    body = s["Skipped items / look-alikes"]
    assert "3 look-alike line(s) excluded:" in body
    assert "a.md:3  quoted checkbox line" in body
    assert "a.md:9  code-fenced checkbox line" in body
    assert "b.md:2  HTML-commented checkbox line" in body
    assert "1 parser warning(s):" in body and "b.md  line 7: empty task text; skipped" in body


def test_RP_C07_C08_C15_ambiguous_and_unassigned():
    text = render_ingest_report(result(
        E("offsite.md", "ambiguous_owner", "'Priya': Priya Nair, Priya Shah", 5, "A-0002"),
        E("offsite.md", "ambiguous_owner", "'Zed': no known match", 6, "A-0003"),
        E("offsite.md", "unassigned_owner", "Everyone: book venue", 7, "A-0004")))
    s = sections(text)
    assert s["Ambiguous owners"] == [
        "A-0002  offsite.md:5  'Priya' -> candidates: Priya Nair, Priya Shah",
        "A-0003  offsite.md:6  'Zed' -> no known candidates"]
    assert s["Unassigned items"] == ["A-0004  offsite.md:7  Everyone: book venue"]
    assert s["Next steps"] == ['2 unresolved owner(s): run actiontrack assign A-0002 "<Full Name>"']


def test_RP_C14_next_steps_none_without_unresolved():
    assert sections(render_ingest_report(result()))["Next steps"] == ["none"]


def test_RP_C10_C11_low_confidence_and_conflicts():
    s = sections(render_ingest_report(result(
        E("a.md", "low_confidence_date", "due 'end of next week' -> 2026-09-18", 4, "A-0001"),
        E("a.md", "weekday_date_conflict", "meeting date: Mon 2026-09-02"),
        E("b.md", "header_filename_mismatch", "header 2026-09-01 vs filename 2026-09-02"))))
    assert s["Low-confidence dates"] == ["A-0001  a.md:4  due 'end of next week' -> 2026-09-18"]
    assert s["Date conflicts"] == [
        "a.md  weekday/date conflict: meeting date: Mon 2026-09-02",
        "b.md  header/filename date mismatch: header 2026-09-01 vs filename 2026-09-02"]


def test_RP_C12_C13_duplicates_and_reappeared():
    s = sections(render_ingest_report(result(
        E("a.md", "possible_duplicate", "A-0001 ~ A-0002: 'send deck' | 'send the deck'", 2, "A-0001"),
        E("a.md", "reappeared_open_after_done", "send deck", 2, "A-0001"))))
    assert s["Possible duplicates"] == ["A-0001  a.md:2  A-0001 ~ A-0002: 'send deck' | 'send the deck'"]
    assert s["Reappeared open after done"] == ["A-0001  a.md:2  send deck"]


def test_counts_only_events_do_not_appear_in_sections():
    s = sections(render_ingest_report(result(
        E("a.md", "item_found", "t", 1, "A-0001"), E("a.md", "new_item", "t", 1, "A-0001"),
        E("a.md", "unchanged_item", "t", 1, "A-0001"))))
    assert all(v == ["none"] for k, v in s.items() if k not in ("Header", "Summary"))


def test_every_ingest_event_kind_is_handled():
    """Each kind either renders in a section or is one of the count-only kinds."""
    count_only = {"item_found", "new_item", "unchanged_item"}
    for kind in ingest.EVENT_KINDS:
        if kind in count_only:
            continue
        detail = "quote" if kind == "item_skipped" else "x: y"
        text = render_ingest_report(result(E("f.md", kind, detail, 1, "A-0009")))
        assert "f.md" in text, kind


# ---- formatting ---------------------------------------------------------------
def test_RP_F01_F02_wrap_no_loss():
    task = " ".join(f"word{i}" for i in range(80))
    longname = "x" * 150 + ".md"
    text = render_ingest_report(result(E("a.md", "unassigned_owner", f"TBD: {task}", 1, "A-0001"),
                                       E(longname, "file_ignored", "not .md")))
    assert all(len(ln) <= 100 for ln in text.splitlines())
    flat = "".join(text.split())
    assert task.replace(" ", "") in flat and longname in flat  # nothing lost


def test_RP_F03_no_ansi_and_control_chars_stripped():
    text = render_ingest_report(result(E("a\x1b[31m.md", "file_skipped", "parse error: \x07bad\r\nline")))
    assert "\x1b" not in text and "\x07" not in text and "\r" not in text


def test_RP_F04_item_lines_have_id_and_file():
    r = result(
        E("a.md", "ambiguous_owner", "'P': A, B", 1, "A-0001"), E("a.md", "unassigned_owner", "TBD: t", 2, "A-0002"),
        E("a.md", "low_confidence_date", "due 'x' -> y", 3, "A-0003"))
    for title in ("Ambiguous owners", "Unassigned items", "Low-confidence dates"):
        for line in sections(render_ingest_report(r))[title]:
            assert re.match(r"A-\d{4}  a\.md:\d+  ", line)


def test_RP_F05_D01_shuffled_input_same_output():
    evs = [E(f"{n}.md", k, d, ln, i) for n in "cab" for ln, (k, d, i) in
           enumerate([("ambiguous_owner", "'P': A, B", "A-1"), ("unassigned_owner", "TBD: t", "A-2"),
                      ("processed", "2 items", None), ("file_ignored", "not .md", None)], 1)]
    base = render_ingest_report(result(*evs))
    rng = random.Random(7)
    for _ in range(5):
        rng.shuffle(evs)
        assert render_ingest_report(result(*evs)) == base
    assert base.index("a.md") < base.index("b.md") < base.index("c.md")


def test_RP_F06_F07_unicode_and_spaces_verbatim():
    s = sections(render_ingest_report(result(E("Zoë – notes (final).md", "file_skipped", ingest.EMPTY))))
    assert s["Skipped / malformed files"] == ["Zoë – notes (final).md  empty file"]


def test_RP_F08_large_result_not_truncated():
    evs = [E("big.md", "unassigned_owner", f"TBD: task {i}", i + 1, f"A-{i:04d}") for i in range(1000)]
    assert len(sections(render_ingest_report(result(*evs)))["Unassigned items"]) == 1000


def test_RP_F09_lf_only_single_trailing_newline():
    text = render_ingest_report(result(E("a.md", "processed", "1 items")))
    assert "\r" not in text and text.endswith("\n") and not text.endswith("\n\n")


def test_RP_D04_pure_no_io(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("I/O attempted")

    monkeypatch.setattr(builtins, "open", boom)
    monkeypatch.setattr(Path, "read_text", boom)
    monkeypatch.setattr(Path, "stat", boom)
    render_ingest_report(result(E("a.md", "processed", "1 items")))


def test_report_module_does_not_touch_clock_or_io():
    text = Path(report.__file__).read_text(encoding="utf-8")
    for needle in ("clock.", "date.today", "open(", "print(", "sys.std", "os."):
        assert needle not in text, needle


def test_RP_D05_mixed_summary_counts_pass_through():
    s = sections(render_ingest_report(result(items_found=5, items_new=2, items_unchanged=3)))["Summary"]
    assert "new 2, unchanged 3" in s[1]


def test_end_to_end_sample_folder(tmp_path):
    sample = Path(__file__).resolve().parents[3] / "notes_extracted" / "notes"
    if not sample.is_dir():
        pytest.skip("sample notes not present")
    r = ingest.ingest_folder(sample, tmp_path / "d.json", TODAY)
    text = render_ingest_report(r)
    s = sections(text)
    assert any("2026-09-09-notes-final-v2.md" in ln and "empty file" in ln for ln in s["Skipped / malformed files"])
    assert any("scratch.md" in ln for ln in s["Skipped / malformed files"])
    assert any("2026-09-19-offsite-draft.txt" in ln for ln in s["Ignored files"])
    assert any("untitled.md" in ln for ln in s["Salvaged notes"])
    assert s["Skipped items / look-alikes"] != ["none"]
    assert text == render_ingest_report(r)
    assert all(len(ln) <= 100 for ln in text.splitlines())
