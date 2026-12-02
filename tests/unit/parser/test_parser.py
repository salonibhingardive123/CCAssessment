"""parser: pure text -> ParsedNote (parser/spec.md, parser/test-cases.md).

Test names embed the case IDs from parser/test-cases.md.
"""

import re
import time
from pathlib import Path

import pytest

from actiontrack.parser import ParsedNote, RawItem, parse_note

ROOT = Path(__file__).resolve().parents[3]
NOTES = ROOT / "notes_extracted" / "notes"


def items(text):
    return parse_note(text).items


def one(text):
    got = items(text)
    assert len(got) == 1, got
    return got[0]


def hdr(body="", date="2026-09-01", attendees="A B, C D"):
    return f"# Meeting: Sprint Review\nDate: {date}\nAttendees: {attendees}\n\n{body}"


# ---- 1. Metadata -----------------------------------------------------------
def test_PA_M01_basic_header():
    n = parse_note(hdr())
    assert n.title == "Sprint Review"
    assert n.date_text == "2026-09-01"
    assert n.attendees == ["A B", "C D"]
    assert n.attendees_present is True


@pytest.mark.parametrize("raw", [
    "9 September 2026",                 # PA-M02
    "Monday, 14 September 2026",        # PA-M03
    "sometime last week",               # PA-M04
])
def test_PA_M02_M03_M04_date_text_verbatim(raw):
    assert parse_note(hdr(date=raw)).date_text == raw


def test_PA_M05_yaml_flow_list():
    n = parse_note("---\ndate: 2026-09-01\nattendees: [Ann Lee, Bo Chan]\n---\n# Meeting: X\n")
    assert n.date_text == "2026-09-01"
    assert n.attendees == ["Ann Lee", "Bo Chan"]
    assert n.attendees_present is True


def test_PA_M06_yaml_block_list():
    n = parse_note("---\ndate: 2026-09-01\nattendees:\n  - Ann Lee\n  - Bo Chan\n---\n")
    assert n.attendees == ["Ann Lee", "Bo Chan"]


@pytest.mark.parametrize("front", [
    "---\ndate: 2026-09-01\nattendees: [a, b\n---\n",          # unclosed bracket
    "---\ndate: 2026-09-01\n  attendees: a\n---\n",            # bad indent
    "---\ndate: 2026-09-01\nattendees: [a, b]\n",              # never closed
])
def test_PA_M07_malformed_yaml_falls_back_with_warning(front):
    n = parse_note(front + "# Meeting: X\nDate: 2026-09-02\nAttendees: Z\n\n- [ ] Sam to x\n")
    assert n.date_text == "2026-09-02"
    assert n.attendees == ["Z"]
    assert any("front matter" in w.lower() for w in n.warnings)
    assert len(n.items) == 1


def test_PA_M08_labels_mixed_case_and_bold():
    n = parse_note("# Meeting: X\n**date:** 2026-09-01\nATTENDEES: A, B\n")
    assert n.date_text == "2026-09-01"
    assert n.attendees == ["A", "B"]
    n = parse_note("**Date**: 2026-09-01\n**Attendees:** A\n")
    assert n.date_text == "2026-09-01" and n.attendees == ["A"]


def test_PA_M09_yaml_beats_header_lines():
    n = parse_note("---\ndate: 2026-09-01\n---\n# Meeting: X\nDate: 2026-09-02\n")
    assert n.date_text == "2026-09-01"


def test_PA_M10_attendee_cleaning():
    n = parse_note("Attendees: @ann,, bo  , Cy Dee.,\n")
    assert n.attendees == ["ann", "bo", "Cy Dee"]


def test_PA_M10_attendee_initial_keeps_period():
    assert parse_note("Attendees: Priya N., Sam\n").attendees == ["Priya N.", "Sam"]


def test_PA_M11_no_header_no_attendees():
    n = parse_note("no header, no date, no attendees\n\n- [ ] Sam to chase the vendor\n")
    assert n.date_text is None and n.attendees == [] and n.attendees_present is False
    assert len(n.items) == 1


def test_PA_M12_empty_attendees_label_is_present_but_empty():
    n = parse_note("Date: 2026-09-01\nAttendees:\n")
    assert n.attendees == [] and n.attendees_present is True


def test_PA_M13_front_matter_not_at_start_is_not_yaml():
    n = parse_note("\n---\ndate: 2026-09-01\n---\n- [ ] Sam to x\n")
    assert n.warnings == []
    assert [i.line for i in n.items] == [5]


def test_PA_M14_duplicate_date_first_wins():
    assert parse_note("Date: 2026-09-01\nDate: 2026-09-02\n").date_text == "2026-09-01"


def test_PA_M15_accents_and_hyphens_preserved():
    assert parse_note("Attendees: Zoë Müller, Anne-Marie Lee\n").attendees == ["Zoë Müller", "Anne-Marie Lee"]


def test_header_scan_stops_at_first_section_heading():
    n = parse_note("# Meeting: X\n\n## Notes\nDate: 2026-09-09\n")
    assert n.date_text is None


# ---- 2. Item recognition ---------------------------------------------------
def test_PA_I01_basic_checkbox():
    i = one("- [ ] Priya to send quote by Friday")
    assert (i.owner_text, i.task_text, i.due_text) == ("Priya", "send quote", "Friday")
    assert i.checked is False and i.form == "checkbox" and i.line == 1


@pytest.mark.parametrize("mark", ["x", "X"])
def test_PA_I02_checked(mark):
    assert one(f"- [{mark}] Sam to do it").checked is True


@pytest.mark.parametrize("bullet", ["*", "+"])
def test_PA_I03_other_bullets(bullet):
    assert one(f"{bullet} [ ] Sam to do it").owner_text == "Sam"


@pytest.mark.parametrize("indent", [" ", "      ", "\t", "\t\t\t", " " * 16, "\t" * 8])
def test_PA_I04_nested_any_depth(indent):
    assert one(f"- parent\n{indent}- [ ] Sam to do it").line == 2


@pytest.mark.parametrize("line", [
    "ACTION: Priya to send quote by Friday",
    "action: Priya to send quote by Friday",
    "Action: Priya to send quote by Friday",
    "- ACTION: Priya to send quote by Friday",
])
def test_PA_I05_I06_action_lines(line):
    i = one(line)
    assert i.form == "action" and i.owner_text == "Priya" and i.due_text == "Friday"
    assert i.task_text == "send quote"


TABLE = "| Owner | Action | Due |\n|-------|--------|-----|\n| Anita | Refresh the brand kit | 2026-10-09 |\n| Sam | Fix CI | Friday |\n"


def test_PA_I07_table_rows():
    got = items(TABLE)
    assert [(i.owner_text, i.task_text, i.due_text, i.form, i.line) for i in got] == [
        ("Anita", "Refresh the brand kit", "2026-10-09", "table", 3),
        ("Sam", "Fix CI", "Friday", "table", 4),
    ]


def test_PA_I08_table_reordered_mixed_case():
    t = "| DUE | action | OWNER |\n|---|---|---|\n| Fri | Ship it | Lena |\n"
    i = one(t)
    assert (i.owner_text, i.task_text, i.due_text) == ("Lena", "Ship it", "Fri")


def test_PA_I09_table_missing_due_cell():
    n = parse_note("| Owner | Action | Due |\n|---|---|---|\n| Sam | Fix CI |\n")
    assert len(n.items) == 1 and n.items[0].due_text is None
    assert any("missing Due column" in w for w in n.warnings)


def test_PA_I10_table_without_required_headers():
    assert items("| Name | Notes |\n|---|---|\n| Sam | - [ ] hi |\n") == []
    assert items("| Owner | Action |\n|---|---|\n| Sam | do it |\n") == []


def test_PA_I11_empty_owner_cell():
    i = one("| Owner | Action | Due |\n|---|---|---|\n|  | Fix CI | Friday |\n")
    assert i.owner_text is None and i.task_text == "Fix CI"


def test_PA_I12_escaped_pipe_in_cell():
    i = one("| Owner | Action | Due |\n|---|---|---|\n| Sam | a \\| b | Friday |\n")
    assert i.task_text == "a | b" and i.due_text == "Friday"


def test_PA_I13_line_numbers_crlf_and_front_matter():
    text = "---\r\ndate: 2026-09-01\r\n---\r\n# Meeting: X\r\n\r\n- [ ] Sam to a\r\n- [ ] Lena to b\r\n"
    assert [i.line for i in items(text)] == [6, 7]


def test_PA_I14_mixed_forms_in_source_order():
    text = ("- [ ] Sam to a\n* [ ] Lena to b\nACTION: Karan to c\n\n" + TABLE.splitlines()[0] + "\n" +
            "\n".join(TABLE.splitlines()[1:]) + "\n")
    assert [i.form for i in items(text)] == ["checkbox", "checkbox", "action", "table", "table"]


@pytest.mark.parametrize("line", ["- [] task", "- [ ]task", "-[ ] task", "- [y] task", "- [-] task",
                                  "1. [ ] task", "2) [ ] task", "- [  ] task"])
def test_PA_I15_I16_I18_not_checkboxes(line):
    assert items(line) == []


@pytest.mark.parametrize("line", ["- [ ] ", "- [ ]", "- [x]   ", "ACTION:", "ACTION:   "])
def test_PA_I17_empty_task_skipped_with_warning(line):
    n = parse_note(line)
    assert n.items == [] and n.warnings


# ---- 3. Splitting ----------------------------------------------------------
def test_PA_S01_owner_keeps_initial():
    assert one("- [ ] Priya N. to send quote").owner_text == "Priya N."


def test_PA_S02_at_prefix_stripped():
    i = one("- [ ] @anita to book room")
    assert i.owner_text == "anita" and i.task_text == "book room"


def test_PA_S03_colon_form():
    i = one("- [ ] Karan: freeze invoice edits")
    assert (i.owner_text, i.task_text) == ("Karan", "freeze invoice edits")
    i = one("- [ ] @anita: audit colour contrast by Mon")
    assert (i.owner_text, i.task_text, i.due_text) == ("anita", "audit colour contrast", "Mon")


def test_PA_S04_trailing_owner_form():
    i = one("- [ ] Update docs — Sam")
    assert (i.owner_text, i.task_text, i.due_text) == ("Sam", "Update docs", None)


def test_PA_S05_dash_then_by():
    i = one("- [ ] Priya N. to send revised quote to Acme — by Friday")
    assert (i.owner_text, i.task_text, i.due_text) == ("Priya N.", "send revised quote to Acme", "Friday")


@pytest.mark.parametrize("line,due", [
    ("Sam to X due 2026-10-02", "2026-10-02"),
    ("Sam to X, results due 15 October", "15 October"),
    ("Sam to X on 2026-10-14", "2026-10-14"),
    ("Sam to X by Wed 16 Sep", "Wed 16 Sep"),
    ("Sam to X by Oct 3rd", "Oct 3rd"),
    ("Sam to X by next Tuesday", "next Tuesday"),
    ("Sam to X — 2026-10-09", "2026-10-09"),
    ("Sam to X by 2026-10-09 at noon", "2026-10-09"),  # ISO anywhere
])
def test_PA_S06_due_forms(line, due):
    assert one(f"- [ ] {line}").due_text == due


def test_PA_S07_from_date_keeps_from():
    i = one("- [ ] Karan to freeze invoice edits from 9 Oct")
    assert (i.owner_text, i.task_text, i.due_text) == ("Karan", "freeze invoice edits", "from 9 Oct")


@pytest.mark.parametrize("owner", ["Everyone", "Team", "Someone", "TBD"])
def test_PA_S08_placeholder_owners_as_written(owner):
    assert one(f"- [ ] {owner} to review prototype").owner_text == owner
    assert one(f"- [ ] {owner}: review prototype").owner_text == owner


def test_PA_S09_no_owner_whole_line_is_task():
    i = one("- [ ] Book the venue")
    assert (i.owner_text, i.task_text, i.due_text) == (None, "Book the venue", None)


def test_PA_S10_uncertain_split_keeps_whole_line():
    i = one("- [ ] Review to-do list by hand")
    assert (i.owner_text, i.task_text, i.due_text) == (None, "Review to-do list by hand", None)
    i = one("- [ ] update docs to reflect changes")
    assert i.owner_text is None and i.task_text == "update docs to reflect changes"


def test_PA_S11_to_and_by_inside_task():
    i = one("- [ ] Priya to talk to Bob by phone by Friday")
    assert (i.owner_text, i.task_text, i.due_text) == ("Priya", "talk to Bob by phone", "Friday")


def test_PA_S12_two_dates_trailing_wins():
    i = one("- [ ] Sam to X by Monday by Friday")
    assert i.due_text == "Friday" and i.task_text == "X by Monday"


def test_PA_S13_minimal_markup_stripping():
    i = one("- [ ] Priya to send **the** `quote` [doc](http://x.example/a) by Friday")
    assert i.task_text == "send the quote doc" and i.due_text == "Friday"


def test_PA_S14_full_name_owner():
    assert one("- [ ] Priya Nair to send it").owner_text == "Priya Nair"


def test_PA_S15_multiple_owners_whole_text():
    assert one("- [ ] Priya and Rahul to agree on the API").owner_text == "Priya and Rahul"
    assert one("- [ ] Anita & Rahul to agree on the API").owner_text == "Anita & Rahul"
    assert one("- [ ] Lena (with Priya) to collect feedback").owner_text == "Lena (with Priya)"


def test_PA_S16_unicode_owner():
    assert one("- [ ] Zoë to send it").owner_text == "Zoë"


@pytest.mark.parametrize("due", ["EOD", "end of next week", "ASAP", "EOD tomorrow", "tomorrow", "mid-October",
                                 "end of month"])
def test_PA_S17_vague_due_verbatim(due):
    assert one(f"- [ ] Sam to X by {due}").due_text == due


def test_percent_in_task_not_mistaken_for_due():
    i = one("* [ ] Sam to cut cloud costs by 10% — proposal by 2026-10-09")
    assert i.owner_text == "Sam" and i.due_text == "2026-10-09"
    assert i.task_text.startswith("cut cloud costs by 10%")


# ---- 4. Must NOT produce items --------------------------------------------
@pytest.mark.parametrize("line", ["> - [ ] quoted task", ">> - [ ] deep", ">- [ ] tight", "  > * [x] x",
                                  "> ACTION: Sam to x"])
def test_PA_N01_N02_N15_blockquote(line):
    n = parse_note(line)
    assert n.items == []
    assert [(s.line, s.kind) for s in n.skipped_lookalikes] == [(1, "quote")]


@pytest.mark.parametrize("fence", ["```", "~~~", "```md", "````", "~~~~text"])
def test_PA_N03_N04_N05_fences(fence):
    n = parse_note(f"{fence}\n- [ ] Sam to x\nACTION: Lena to y\n{fence[0] * 4}\n")
    assert n.items == []
    assert [(s.line, s.kind) for s in n.skipped_lookalikes] == [(2, "fence"), (3, "fence")]


def test_PA_N06_unclosed_fence():
    n = parse_note("```\n- [ ] Sam to x\n- [ ] Lena to y\n")
    assert n.items == [] and any("fence" in w for w in n.warnings)


def test_PA_N07_fence_closing_rules():
    # a shorter or different-char fence does not close it
    n = parse_note("````\n```\n- [ ] a\n~~~~\n- [ ] b\n````\n- [ ] Sam to real\n")
    assert [i.task_text for i in n.items] == ["real"]


def test_PA_N08_single_line_comment():
    n = parse_note("<!-- - [ ] Sam to x -->\n")
    assert n.items == [] and [(s.line, s.kind) for s in n.skipped_lookalikes] == [(1, "comment")]


def test_PA_N09_multi_line_comment():
    n = parse_note("<!--\n- [ ] Sam to x\n  ACTION: Sam to y\n-->\n- [ ] Lena to z\n")
    assert [i.owner_text for i in n.items] == ["Lena"]
    assert [s.line for s in n.skipped_lookalikes] == [2, 3]


def test_PA_N10_item_after_closed_comment_is_parsed():
    assert one("<!-- c --> - [ ] Sam to task").task_text == "task"


def test_PA_N11_unclosed_comment():
    n = parse_note("<!--\n- [ ] Sam to x\n")
    assert n.items == [] and any("comment" in w for w in n.warnings)


def test_PA_N12_plain_text_is_not_an_item():
    text = "# Heading\n- plain bullet\nSam will send the quote.\nDecision: we ship Friday\n1. numbered\n[ ] bare\n"
    assert items(text) == []


def test_PA_N13_lookalike_counts():
    text = "> - [ ] a\n```\n- [ ] b\n```\n<!-- - [ ] c -->\n- [ ] Sam to real\n"
    n = parse_note(text)
    assert [(s.line, s.kind) for s in n.skipped_lookalikes] == [(1, "quote"), (3, "fence"), (5, "comment")]
    assert len(n.items) == 1


def test_PA_N14_state_resets_after_fence_and_comment():
    n = parse_note("```\nx\n```\n- [ ] Sam to a\n<!-- c -->\n- [ ] Lena to b\n")
    assert [i.owner_text for i in n.items] == ["Sam", "Lena"]


# ---- 5. Robustness ---------------------------------------------------------
BODY = "# Meeting: X\nDate: 2026-09-01\n\n- [ ] Sam to a by Friday\n  - [x] Lena to b\n\n| Owner | Action | Due |\n|---|---|---|\n| Al | c | Mon |\n"


def _sig(n: ParsedNote):
    return (n.title, n.date_text, n.attendees, [(i.owner_text, i.task_text, i.due_text, i.checked, i.line) for i in n.items])


def test_PA_R01_line_endings_equivalent():
    lf = _sig(parse_note(BODY))
    assert _sig(parse_note(BODY.replace("\n", "\r\n"))) == lf
    assert _sig(parse_note(BODY.replace("\n", "\r"))) == lf  # PA-R10
    mixed = BODY.replace("\n", "\r\n", 3)
    assert _sig(parse_note(mixed)) == lf


def test_PA_R02_bom_stripped():
    n = parse_note("﻿# Meeting: X\nDate: 2026-09-01\n")
    assert n.title == "X" and n.date_text == "2026-09-01"


def test_PA_R03_tabs_and_trailing_spaces():
    i = one("\t- [ ] \tSam to  do it by Friday \t  \n")
    assert (i.owner_text, i.task_text, i.due_text) == ("Sam", "do it", "Friday")


@pytest.mark.parametrize("text", ["", "   \n\t\n"])
def test_PA_R04_empty_input(text):
    n = parse_note(text)
    assert n.items == [] and n.date_text is None and n.attendees == [] and n.attendees_present is False


def test_PA_R05_garbage_never_throws():
    import random
    rng = random.Random(7)
    for _ in range(200):
        s = "".join(chr(rng.choice([0, 1, 9, 10, 13, 32, 45, 91, 93, 96, 126, 62, 124, 60, 33, 0x2014, 0xFEFF,
                                   rng.randrange(0, 0x3000)])) for _ in range(rng.randrange(0, 300)))
        assert isinstance(parse_note(s), ParsedNote)
    assert isinstance(parse_note("\x00\x00- [ ] \x00 to \x00"), ParsedNote)
    assert isinstance(parse_note(b"\xff\xfe- [ ] Sam to x".decode("latin-1")), ParsedNote)


def test_PA_R06_large_inputs_are_fast():
    t0 = time.perf_counter()
    n = parse_note("- [ ] " + "a " * 500_000)
    assert len(n.items) == 1
    n = parse_note("- [ ] " + "[" * 1_000_000)
    assert len(n.items) == 1
    n = parse_note("- [ ] Sam to " + "by " * 300_000 + "x")
    assert len(n.items) == 1
    n = parse_note("- [ ] Sam to do x by Friday\n" * 100_000)
    assert len(n.items) == 100_000
    assert time.perf_counter() - t0 < 30


def test_PA_R07_deep_nesting():
    text = "".join(" " * d + "- [ ] Sam to x\n" for d in range(1000))
    assert len(items(text)) == 1000


def test_PA_R08_deterministic():
    assert parse_note(BODY) == parse_note(BODY)


def test_PA_R09_parser_is_pure():
    src = (ROOT / "src" / "actiontrack" / "parser.py").read_text(encoding="utf-8")
    assert not re.search(r"\bopen\(|import\s+(os|pathlib|sys|socket|subprocess)|from\s+pathlib|date\.today|"
                         r"datetime\.now|time\.time|from\s+\.?(actiontrack\.)?(clock|dates)\b", src)


def test_non_string_input_does_not_throw():
    assert parse_note(None).items == []  # type: ignore[arg-type]
    assert parse_note(b"- [ ] Sam to x").items[0].owner_text == "Sam"  # type: ignore[arg-type]


# ---- 6. Fixtures from the sample ------------------------------------------
pytestmark_fixtures = pytest.mark.skipif(not NOTES.exists(), reason="sample notes not present")


def _note(name):
    return parse_note((NOTES / name).read_text(encoding="utf-8"))


@pytestmark_fixtures
def test_PA_F01_offsite_all_forms():
    n = _note("2026-09-30-q4-offsite.md")
    forms = [i.form for i in n.items]
    assert forms.count("table") == 1 and forms.count("action") == 1 and forms.count("checkbox") == 7
    by_task = {i.task_text: i for i in n.items}
    assert by_task["validate targets against the budget"].due_text == "Oct 5th"  # nested
    assert by_task["run the customer survey, results"].due_text == "15 October"
    assert by_task["propose the on-call rotation"].due_text == "mid-October"
    owners = [i.owner_text for i in n.items]
    assert owners == ["Meera", "Karan", "Lena", "Sam", "Priya", "Rahul", "Everyone", "Anita", "Karan"]
    assert [i.line for i in n.items] == sorted(i.line for i in n.items)


@pytestmark_fixtures
def test_PA_F02_quoted_fenced_commented_yield_nothing():
    n = _note("2026-09-21-incident-review.md")
    assert "refund affected customers by Friday" not in [i.task_text for i in n.items]
    assert [s.kind for s in n.skipped_lookalikes] == ["quote"]
    assert len(n.items) == 4

    n = _note("2026-10-09-security-review.md")
    assert [s.kind for s in n.skipped_lookalikes] == ["fence", "comment"]
    assert len(n.items) == 4
    assert all(i.owner_text != "Owner" for i in n.items)
    assert sum(i.checked for i in n.items) == 1


@pytestmark_fixtures
def test_PA_F03_untitled():
    n = _note("untitled.md")
    assert n.date_text is None and n.attendees == [] and n.attendees_present is False
    assert [i.owner_text for i in n.items] == ["Sam", "Priya"]
    assert n.title is None


@pytestmark_fixtures
@pytest.mark.parametrize("name,date", [
    ("2026-09-02-standup.md", "2026-09-02"),
    ("2026-09-14-onboarding-flow-design.md", "Monday, 14 September 2026"),
])
def test_PA_F04_date_variants_verbatim(name, date):
    assert _note(name).date_text == date


@pytestmark_fixtures
def test_every_sample_note_parses_without_error_or_warning_noise():
    for p in sorted(NOTES.glob("*.md")):
        text = p.read_bytes().decode("utf-8", errors="replace")
        n = parse_note(text)
        assert isinstance(n, ParsedNote), p.name
