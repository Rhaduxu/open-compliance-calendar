"""Open Compliance Calendar: load, validate and build the dataset.

Usage:
  python scripts/occal.py validate          # check every data/*.yaml file
  python scripts/occal.py build [--out dist] # write JSON, ICS feeds and TABLE.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

REQUIRED = ["id", "title", "jurisdiction", "regulation", "status", "applies_to",
            "obligation", "source_url", "last_verified"]
OPTIONAL = ["date", "recurring", "tags", "notes"]
STATUSES = {"in_force", "delayed", "suspended", "vacated", "proposed"}
NEEDS_DATE = {"in_force", "proposed"}
RECURRING = {"annual", "quarterly", "monthly"}
ID_RE = re.compile(r"^[a-z]{2}(-[a-z0-9]+)+$")
JUR_RE = re.compile(r"^(EU|[A-Z]{2})(-[A-Z0-9]{1,3})?$")
# Tags become file names and links; URLs go into the feeds and the pages as they are.
TAG_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
URL_RE = re.compile(r"https://[^\s<>\"'`\\\x00-\x1f\x7f]+")
STALE_DAYS = 180


def _as_date(value):
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        return dt.date.fromisoformat(value)
    raise ValueError(f"not a date: {value!r}")


def load_entries(data_dir: Path = DATA) -> list[tuple[str, dict]]:
    entries = []
    for path in sorted(data_dir.glob("*.yaml")):
        content = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        if not isinstance(content, list):
            raise ValueError(f"{path.name}: top level must be a list of entries")
        entries.extend((path.name, e) for e in content)
    return entries


def validate(entries, today: dt.date | None = None) -> tuple[list[str], list[str]]:
    today = today or dt.date.today()
    errors, warnings, seen = [], [], {}
    for fname, e in entries:
        where = f"{fname}:{e.get('id', '?') if isinstance(e, dict) else '?'}"
        if not isinstance(e, dict):
            errors.append(f"{where}: entry must be a mapping")
            continue
        for key in REQUIRED:
            if not e.get(key):
                errors.append(f"{where}: missing required field '{key}'")
        unknown = set(e) - set(REQUIRED) - set(OPTIONAL)
        if unknown:
            errors.append(f"{where}: unknown field(s) {sorted(unknown)}")
        eid = str(e.get("id", ""))
        if eid and not ID_RE.match(eid):
            errors.append(f"{where}: id must be lowercase kebab-case starting with a 2-letter code")
        if eid in seen:
            errors.append(f"{where}: duplicate id (also in {seen[eid]})")
        seen[eid] = fname
        if e.get("jurisdiction") and not JUR_RE.match(str(e["jurisdiction"])):
            errors.append(f"{where}: jurisdiction must be EU or ISO 3166 code like US, CA, US-CA, CA-ON")
        status = e.get("status")
        if status and status not in STATUSES:
            errors.append(f"{where}: status must be one of {sorted(STATUSES)}")
        if "date" in e:
            try:
                _as_date(e["date"])
            except (ValueError, TypeError):
                errors.append(f"{where}: date must be YYYY-MM-DD")
        elif status in NEEDS_DATE:
            errors.append(f"{where}: status '{status}' requires a date")
        if e.get("recurring") and e["recurring"] not in RECURRING:
            errors.append(f"{where}: recurring must be one of {sorted(RECURRING)}")
        url = str(e.get("source_url", ""))
        if url and not URL_RE.fullmatch(url):
            errors.append(f"{where}: source_url must be one https:// address without spaces, quotes or line breaks")
        if e.get("tags") is not None and not (
                isinstance(e["tags"], list) and all(isinstance(t, str) for t in e["tags"])):
            errors.append(f"{where}: tags must be a list of strings")
        elif any(not TAG_RE.fullmatch(t) for t in e.get("tags") or []):
            errors.append(f"{where}: tags may use only lowercase letters, digits and single hyphens")
        if e.get("last_verified"):
            try:
                lv = _as_date(e["last_verified"])
                if lv > today:
                    errors.append(f"{where}: last_verified is in the future")
                elif (today - lv).days > STALE_DAYS:
                    warnings.append(f"{where}: last verified {lv}, older than {STALE_DAYS} days")
            except (ValueError, TypeError):
                errors.append(f"{where}: last_verified must be YYYY-MM-DD")
    return errors, warnings


# ------------------------------------------------------------------ build

def _ics_escape(text: str) -> str:
    text = str(text).replace("\r\n", "\n").replace("\r", "\n")
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _fold(line: str) -> str:
    out, raw = [], line.encode("utf-8")
    while len(raw) > 73:
        cut = 73
        while (raw[cut] & 0xC0) == 0x80:  # do not split a UTF-8 character
            cut -= 1
        out.append(raw[:cut].decode("utf-8"))
        raw = raw[cut:]
    out.append(raw.decode("utf-8"))
    return "\r\n ".join(out)


def to_ics(entries: list[dict], name: str, stamp: dt.datetime) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//open-compliance-calendar//EN", "CALSCALE:GREGORIAN",
             f"X-WR-CALNAME:{_ics_escape(name)}"]
    for e in entries:
        if "date" not in e or e["status"] in {"vacated", "suspended"}:
            continue
        d = _as_date(e["date"])
        desc = (f"{e['obligation']}\n\nApplies to: {e['applies_to']}\n"
                f"Regulation: {e['regulation']}\nStatus: {e['status']}\n"
                f"Source: {e['source_url']}\nLast verified: {e['last_verified']}")
        event = ["BEGIN:VEVENT",
                 f"UID:{e['id']}@open-compliance-calendar",
                 f"DTSTAMP:{stamp:%Y%m%dT%H%M%SZ}",
                 f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
                 f"DTEND;VALUE=DATE:{d + dt.timedelta(days=1):%Y%m%d}",
                 f"SUMMARY:{_ics_escape('[' + e['jurisdiction'] + '] ' + e['title'])}",
                 f"DESCRIPTION:{_ics_escape(desc)}",
                 f"URL:{e['source_url']}"]
        if e.get("tags"):
            event.append(f"CATEGORIES:{','.join(_ics_escape(t) for t in e['tags'])}")
        rec = e.get("recurring")
        if rec:
            event.append(f"RRULE:FREQ={ {'annual': 'YEARLY', 'quarterly': 'MONTHLY;INTERVAL=3', 'monthly': 'MONTHLY'}[rec] }".replace(" ", ""))
        event += ["BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P30D",
                  f"DESCRIPTION:{_ics_escape('30 days to: ' + e['title'])}", "END:VALARM",
                  "END:VEVENT"]
        lines += event
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def _sort_key(e):
    return (_as_date(e["date"]) if "date" in e else dt.date.max, e["id"])


def to_table(entries: list[dict]) -> str:
    rows = ["| Date | Jurisdiction | Obligation | Status | Source |",
            "|---|---|---|---|---|"]
    for e in sorted(entries, key=_sort_key):
        date = str(e.get("date", "TBD")) + (f" ({e['recurring']})" if e.get("recurring") else "")
        title = e["title"].replace("|", "/")
        rows.append(f"| {date} | {e['jurisdiction']} | {title} | {e['status']} | [link]({e['source_url']}) |")
    return "# All deadlines\n\nGenerated from `data/*.yaml` by `scripts/occal.py build`. Do not edit by hand.\n\n" + "\n".join(rows) + "\n"


def _jsonable(e: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in e.items()}


def build(out: Path, entries: list[dict], stamp: dt.datetime | None = None) -> list[Path]:
    stamp = stamp or dt.datetime.now(dt.timezone.utc)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    ordered = sorted(entries, key=_sort_key)
    (out / "deadlines.json").write_text(
        json.dumps({"generated": stamp.isoformat(timespec="seconds"),
                    "count": len(ordered), "deadlines": [_jsonable(e) for e in ordered]},
                   indent=2, ensure_ascii=False), encoding="utf-8")
    written.append(out / "deadlines.json")
    (out / "all.ics").write_text(to_ics(ordered, "Open Compliance Calendar", stamp), encoding="utf-8")
    written.append(out / "all.ics")
    for jur in sorted({e["jurisdiction"].split("-")[0] for e in ordered}):
        subset = [e for e in ordered if e["jurisdiction"].split("-")[0] == jur]
        p = out / f"{jur.lower()}.ics"
        p.write_text(to_ics(subset, f"Open Compliance Calendar - {jur}", stamp), encoding="utf-8")
        written.append(p)
    for tag in sorted({t for e in ordered for t in e.get("tags", [])}):
        subset = [e for e in ordered if tag in e.get("tags", [])]
        p = out / "tags" / f"{tag}.ics"
        p.parent.mkdir(exist_ok=True)
        p.write_text(to_ics(subset, f"Open Compliance Calendar - {tag}", stamp), encoding="utf-8")
        written.append(p)
    (ROOT / "TABLE.md").write_text(to_table(ordered), encoding="utf-8")
    written.append(ROOT / "TABLE.md")
    (out / "index.html").write_text(to_index(out, written, len(ordered), stamp), encoding="utf-8")
    written.append(out / "index.html")
    return written


def to_index(out: Path, files: list[Path], count: int, stamp: dt.datetime) -> str:
    feeds = sorted(str(f.relative_to(out)) for f in files if f.suffix == ".ics")
    items = "\n".join(f'<li><a href="{html.escape(f)}">{html.escape(f)}</a></li>' for f in feeds)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Open Compliance Calendar</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
code{{background:#f2f2f2;padding:.1rem .3rem;border-radius:4px}}</style></head>
<body><h1>Open Compliance Calendar</h1>
<p>{count} regulatory deadlines across the EU, US, Canada, UK, Australia and more. Updated {stamp:%Y-%m-%d}.</p>
<p>Subscribe: copy a feed link and add it in Google Calendar (Other calendars &rarr; From URL), Outlook (Add calendar &rarr; Subscribe from web) or Apple Calendar (File &rarr; New Calendar Subscription).</p>
<p>Data: <a href="deadlines.json">deadlines.json</a></p>
<ul>
{items}
</ul>
<p>Not legal advice. Every entry links to its source. Found an error or a missing deadline? Open a pull request on GitHub.</p>
</body></html>
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    b = sub.add_parser("build")
    b.add_argument("--out", default=str(ROOT / "dist"))
    args = ap.parse_args(argv)

    pairs = load_entries()
    errors, warnings = validate(pairs)
    for w in warnings:
        print(f"WARNING {w}")
    for e in errors:
        print(f"ERROR   {e}")
    if errors:
        print(f"{len(errors)} error(s) in {len(pairs)} entries")
        return 1
    print(f"OK: {len(pairs)} entries valid, {len(warnings)} warning(s)")
    if args.cmd == "build":
        files = build(Path(args.out), [e for _, e in pairs])
        print(f"Built {len(files)} files into {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
