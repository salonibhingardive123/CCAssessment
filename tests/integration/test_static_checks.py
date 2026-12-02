"""Static checks over the source tree (CL-I08, CL-I09, CK-B06)."""

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "actiontrack"
SOURCES = sorted(SRC.glob("*.py"))


def test_sources_exist():
    assert SOURCES


def test_CL_I08_no_send_mail_capability_referenced():
    pattern = re.compile(r"send[_\-. ]?(message|mail|email|draft)|messages\.send|drafts\.send|gmail_send", re.I)
    hits = [f"{p.name}:{n}: {line.strip()}" for p in SOURCES
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if pattern.search(line)]
    assert hits == []


def test_CL_I09_no_module_calls_back_into_cli():
    pattern = re.compile(r"^\s*(from\s+\.?(actiontrack\.)?cli\b|from\s+\.\s+import\s+.*\bcli\b|import\s+.*\bcli\b)", re.M)
    offenders = [p.name for p in SOURCES if p.name not in {"cli.py", "__main__.py"}
                 and pattern.search(p.read_text(encoding="utf-8"))]
    assert offenders == []


def test_CK_B06_only_clock_reads_the_system_date():
    pattern = re.compile(r"date\.today\(|datetime\.now\(|datetime\.today\(|time\.time\(|utcnow\(")
    allowed = {"clock.py", "cli.py"}  # cli only passes date.today as the *default* source into clock
    offenders = [p.name for p in SOURCES if p.name not in allowed and pattern.search(p.read_text(encoding="utf-8"))]
    assert offenders == []
