"""End-to-end: real process, real handlers, copied sample notes, no network/mailbox."""

import re
import shutil
from pathlib import Path

NOTES = Path(__file__).resolve().parents[2] / "notes_extracted" / "notes"


def _ingest(cli, workdir):
    folder = workdir / "notes"
    shutil.copytree(NOTES, folder)
    r = cli("ingest", str(folder))
    assert r.code == 0, r.stderr
    return r


def test_wired_ingest_then_list(cli, workdir):
    r = _ingest(cli, workdir)
    assert "Traceback" not in r.stderr and r.store
    listed = cli("list")
    assert listed.code == 0 and "A-0001" in listed.stdout


def test_wired_done_and_sticky_reingest(cli, workdir):
    _ingest(cli, workdir)
    d = cli("done", "A-0001")
    assert d.code == 0 and "A-0001" in d.stdout
    again = cli("done", "A-0001")
    assert again.code == 0 and "already done" in again.stdout
    assert cli("ingest", str(workdir / "notes")).code == 0  # re-ingest: done stays done (D14)
    assert re.search(r"A-0001\s.*done", cli("list", "--status", "done").stdout)


def test_wired_unknown_id_exit_1_store_unchanged(cli, workdir):
    _ingest(cli, workdir)
    before = (workdir / "actiontrack-data.json").read_bytes()
    for args in (("done", "A-9999"), ("assign", "A-9999", "Priya Nair")):
        r = cli(*args)
        assert r.code == 1 and r.stdout == "" and "A-9999" in r.stderr
    assert (workdir / "actiontrack-data.json").read_bytes() == before


def test_wired_followup_fails_closed_without_connector(cli, workdir):
    _ingest(cli, workdir)
    r = cli("followup", "Priya")
    assert r.code == 1 and "Traceback" not in r.stderr  # ambiguous or connector-unavailable; never a draft
    assert "Draft created" not in r.stdout


def test_wired_missing_folder_is_clean_error(cli):
    r = cli("ingest", "no-such-folder")
    assert r.code == 1 and "not found" in r.stderr and "Traceback" not in r.stderr
