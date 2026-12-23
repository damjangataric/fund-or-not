#!/usr/bin/env python3
"""Turn files the user already has into a first portfolio.json. Standard library only.

Takes any mix of:
  .csv .tsv .xlsx .md .txt    a table with one product per row, whatever the columns are called
  .json                       a build-or-not or ship-ai-or-not decision, or an earlier portfolio.json
Anything else (documents, slides, PDFs, emails) is listed as "read this one yourself": Claude reads it and adds the facts.

It copies numbers, never calls: every product still needs a call, and every odd number is reported instead of repaired.

Usage:
  python intake.py FILE [FILE ...] [-o portfolio.json] [--sheet NAME] [--map COLUMN=FIELD ...]
  fields for --map: name, now, asked, next, revenue, growth, stage, owner_note, skip
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import zipfile
from xml.etree import ElementTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio as P  # noqa: E402
import versioning as V  # noqa: E402

TABLES = (".csv", ".tsv", ".xlsx", ".md", ".txt")
FIELDS = ("name", "now", "asked", "next", "revenue", "growth", "stage", "owner_note", "skip")
# First match wins, so the narrow patterns come first.
HEADERS = (
    ("growth", r"growth|yoy|y/y|change|trend|%\s*(up|down)|wachstum"),
    ("asked", r"\b(asked|asks?|asking|request(s|ed)?|wanted|wish(es)?)\b"),
    ("next", r"\b(next|planned|plan|proposed|target|budget 20\d\d)\b.*|(people|headcount|fte)\s*(next|planned|proposed)"),
    ("revenue", r"revenue|\barr\b|\bmrr\b|sales|turnover|umsatz|income"),
    ("now", r"people|head ?count|\bhc\b|\bftes?\b|team size|engineers|staff|\bnow\b|current|today|budget|spend|cost|allocation|effort"),
    ("name", r"product|\bbet\b|initiative|\bname\b|portfolio|\bline\b|project|\bapp\b"),
    ("stage", r"stage|phase|status|lifecycle|type"),
    ("owner_note", r"note|comment|remark"),
)
TOTAL_ROW = re.compile(r"^\s*(grand\s+)?(total|sum|subtotal|gesamt|ukupno)\b", re.I)
SCALE = {"k": 1e3, "m": 1e6, "mio": 1e6, "mn": 1e6, "bn": 1e9, "b": 1e9}


def parse_number(text):
    """(value, scale letter, note). A figure that can be read two ways comes back with a note, never silently."""
    s = str(text).strip().replace("\u2212", "-").replace("\u00a0", " ").replace("\u202f", " ")
    if not s or s.lower() in ("-", "–", "—", "n/a", "na", "tbd", "?", "unknown", "none"):
        return None, "", ""
    neg = bool(re.match(r"^\(.*\)$", s)) or bool(re.match(r"^[^\d]*-", s))
    m = re.search(r"\d[\d.,' ]*", s)
    if not m:
        return None, "", f"{text!r} is not a number"
    digits = re.sub(r"[ ']", "", m.group(0)).rstrip(".,")
    rest = s[m.end():].strip(" )").lower()
    if re.search(r"\d", rest):
        return None, "", f"{text!r} holds more than one number"
    letter = re.match(r"^(mio|mn|bn|k|m|b)\b", rest)
    note = ""
    if "," in digits and "." in digits:
        dec = max(digits.rfind(","), digits.rfind("."))
        digits = re.sub(r"[.,]", "", digits[:dec]) + "." + digits[dec + 1:]
    elif "," in digits or "." in digits:
        sep = "," if "," in digits else "."
        tail = digits.rsplit(sep, 1)[1]
        if digits.count(sep) > 1:
            digits = digits.replace(sep, "")
        elif len(tail) == 3 and not digits.startswith("0"):
            note = f"{text!r} can mean {digits.replace(sep, '')} or {digits.replace(sep, '.')}: read as {digits.replace(sep, '')}, check it"
            digits = digits.replace(sep, "")
        else:
            digits = digits.replace(sep, ".")
    try:
        v = float(digits)
    except ValueError:
        return None, "", f"{text!r} is not a number"
    return (-v if neg else v), (letter.group(1) if letter else ""), note


# ---------- reading tables ----------

def _text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def read_text_table(path):
    text = _text(path)
    pipes = [ln for ln in text.splitlines() if ln.strip().startswith("|")]
    if len(pipes) >= 2:
        rows = [[c.strip().strip("*") for c in ln.strip().strip("|").split("|")] for ln in pipes]
        return [r for r in rows if not all(re.match(r"^:?-*:?$", c) for c in r)]
    lines = [ln for ln in text.splitlines() if ln.strip()]
    # The first lines may be a title, so look for the separator most lines share.
    delim = max("\t;,|", key=lambda c: sum(1 for ln in lines if c in ln) * 100 + sum(ln.count(c) for ln in lines[:5]))
    if sum(1 for ln in lines if delim in ln) < 2:
        return []
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO("\n".join(lines)), delimiter=delim)]


def read_xlsx(path, sheet=None):
    """(rows, sheet names). Values only: what a formula showed when the file was last saved."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        rels = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        sheets = [(s.get("name"), rels[s.get(rid)], s.get("state")) for s in
                  ElementTree.fromstring(z.read("xl/workbook.xml")).findall("m:sheets/m:sheet", ns)]
        names = [n for n, _, state in sheets if state in (None, "visible")]
        pick = next((t for n, t, _ in sheets if n == (sheet or names[0])), None)
        if pick is None:
            raise ValueError(f"no sheet called {sheet!r}; there is {', '.join(names)}")
        root = ElementTree.fromstring(z.read(pick.lstrip("/") if pick.startswith("/") else "xl/" + pick))
        rows = []
        for row in root.iter("{%s}row" % ns["m"]):
            cells = {}
            for c in row.findall("m:c", ns):
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r", "A")).group(0):
                    col = col * 26 + ord(ch) - 64
                v = c.find("m:v", ns)
                if c.get("t") == "s" and v is not None:
                    val = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
                else:
                    val = v.text if v is not None and v.text else ""
                    if c.get("t") in (None, "n") and re.match(r"^-?\d+\.\d+(E-?\d+)?$", val):
                        val = _Float(val)
                cells[col - 1] = val
            if any(str(x).strip() for x in cells.values()):
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows, names


class _Float(str):
    """A number exactly as the spreadsheet stores it: its dot is always a decimal point."""


def guess_columns(header, forced):
    out, used = {}, set()
    for i, h in enumerate(header):
        want = forced.get(str(h).strip().lower())
        if want:
            out[i] = want
            used.add(want)
    for i, h in enumerate(header):
        if i in out:
            continue
        for field, pat in HEADERS:
            if field not in used and re.search(pat, str(h), re.I):
                out[i] = field
                used.add(field)
                break
    return {i: f for i, f in out.items() if f != "skip"}


def find_header(rows, forced):
    """Real sheets often start with a title or an empty line: the header is the row that names most columns."""
    best, best_n = 0, 0
    for i, r in enumerate(rows[:10]):
        cols = guess_columns(r, forced)
        n = len(cols) if "name" in cols.values() else 0
        if n > best_n:
            best, best_n = i, n
    return best if best_n >= 2 else None


def table_products(rows, forced, notes, label):
    at = find_header(rows, forced)
    if at is None:
        notes.append(f"{label}: could not tell which column is what. First row: {rows[0] if rows else 'empty'}. Use --map, for example --map \"Team=name\"")
        return [], {}
    header = [str(h).strip() for h in rows[at]]
    cols = guess_columns(header, forced)
    left = [h for i, h in enumerate(header) if h and i not in cols]
    notes.append(f"{label}: read " + ", ".join(f"{header[i]!r} as {f}" for i, f in sorted(cols.items()))
                 + (f"; not used: {', '.join(left)}" if left else ""))
    col = {f: i for i, f in cols.items()}
    out, totals, scales = [], {}, {}

    def num(row, field, name):
        if field not in col or col[field] >= len(row):
            return None
        raw = row[col[field]]
        if isinstance(raw, _Float):
            return float(raw)
        v, scale, note = parse_number(raw)
        if note:
            notes.append(f"{label}: {name}, {header[col[field]]}: {note}")
        if v is not None and field in ("now", "asked", "next", "revenue"):
            scales.setdefault(field, set()).add(scale)
            v *= SCALE.get(scale, 1)
        return v

    for row in rows[at + 1:]:
        name = str(row[col["name"]]).strip() if col["name"] < len(row) else ""
        if not name:
            if any(str(c).strip() for c in row):
                notes.append(f"{label}: a row without a name was left out: {[str(c) for c in row]}")
            continue
        if TOTAL_ROW.match(name):
            totals = {f: num(row, f, name) for f in ("now", "asked", "next", "revenue")}
            continue
        q = {"name": name, "now": num(row, "now", name), "asked": num(row, "asked", name), "next": num(row, "next", name), "revenue": num(row, "revenue", name)}
        for f in ("growth", "stage", "owner_note"):
            if f in col and col[f] < len(row) and str(row[col[f]]).strip():
                raw = row[col[f]]
                text = str(raw).strip()
                if f == "growth" and isinstance(raw, _Float) and abs(float(raw)) < 5:
                    text = f"{float(raw) * 100:+.0f}%"   # a percent cell is stored as 0.48
                    notes.append(f"{label}: {name}, {header[col[f]]}: stored as {raw}, shown as {text}. Check it is a percentage")
                q[f] = text
        out.append(q)
    for f in ("now", "asked", "next", "revenue"):
        have = [q[f] for q in out if q[f] is not None]
        if totals.get(f) is not None and have and abs(sum(have) - totals[f]) > P.EPS:
            notes.append(f"{label}: {header[col[f]]} adds up to {sum(have):g}, but the total row says {totals[f]:g}. Ask which is right")
        if len(scales.get(f, ())) > 1:
            notes.append(f"{label}: {header[col[f]]} mixes sizes such as k and M; all were turned into plain units. Check them")
        lacks = [q["name"] for q in out if q[f] is None]
        if f in col and lacks:
            notes.append(f"{label}: no {header[col[f]]} for {', '.join(lacks)}. Ask, or leave it as an open question")
        if any(v < 0 for v in have):
            notes.append(f"{label}: {header[col[f]]} has a number below zero")
    names = [q["name"].lower() for q in out]
    for n in sorted({n for n in names if names.count(n) > 1}):
        notes.append(f"{label}: {n!r} is there {names.count(n)} times. Ask whether to add them up")
    return out, {"now_header": header[col["now"]] if "now" in col else "", "totals": totals}


# ---------- decisions made with the other skills ----------

def json_kind(d):
    if not isinstance(d, dict):
        return None
    if isinstance(d.get("products"), list) and "total" in d:
        return "fund-or-not"
    if isinstance(d.get("failure_modes"), list):
        return "ship-ai-or-not"
    if isinstance(d.get("verdict"), dict) and "level" in d:
        return "build-or-not"
    return None


CALL_WORDS = {
    "build": "Build", "build-smaller": "Build smaller, or test first", "not-yet": "Not yet", "dont-build": "Don't build",
    "ship": "Ship", "ship-limited": "Ship to a limited group", "hold": "Hold and fix", "stop": "Stop",
}


def from_decision(d, kind, path, notes):
    """(related entry, evidence, gaps) from a build-or-not or ship-ai-or-not file."""
    v = d.get("verdict") or {}
    call = CALL_WORDS.get(v.get("call"), v.get("call")) or "Quality bar set, not reviewed yet"
    conf = f" ({v['confidence']} confidence)" if v.get("confidence") else ""
    rel = {"skill": kind, "title": str(d.get("title") or os.path.basename(path)), "call": f"{call}{conf}", "file": os.path.basename(path)}
    if d.get("date"):
        rel["date"] = d["date"]
    ev = [{k: x[k] for k in ("claim", "source", "strength", "about", "url") if k in x} for x in P.dicts(d.get("evidence"))
          if x.get("claim") and x.get("source") and x.get("strength") in P.STRENGTHS]
    notes.append(f"{os.path.basename(path)}: a {kind} decision ({rel['call']}) with {len(ev)} evidence items. Say which product it belongs to")
    return rel, ev, [str(g) for g in d.get("gaps") or []]


def product_id(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", V.slug(name)).strip("-") or "product"
    pid, n = base, 2
    while pid in taken:
        pid, n = f"{base}-{n}", n + 1
    return pid


def build(paths, sheet=None, forced=None):
    """(draft portfolio, notes, files Claude has to read itself)."""
    notes, unread, found = [], [], []
    d = {"schema_version": "0.1", "status": "rough", "readers": "leadership", "unit": {"kind": "people"}, "products": [], "evidence": [], "gaps": [], "sources": []}
    decisions, unit_hint = [], ""
    for path in paths:
        name, ext = os.path.basename(path), os.path.splitext(path)[1].lower()
        if ext == ".json":
            with open(path, encoding="utf-8") as fh:
                x = json.load(fh)
            kind = json_kind(x)
            if kind == "fund-or-not":
                notes.append(f"{name}: an earlier portfolio ({x.get('period')}). Its proposed numbers are taken as today's: check that the moves really happened")
                for q in P.products(x):
                    if not q.get("next"):
                        continue
                    found.append({"name": q["name"], "now": q["next"], "next": None, "revenue": (P.revenue(q) or {}).get("value"),
                                  "kind": q.get("kind"), "promise": q.get("must_show"), "was": q.get("call"), "date": x.get("date"), "file": name})
                d["unit"] = x.get("unit") or d["unit"]
                if x.get("revenue_unit"):
                    d["revenue_unit"] = x["revenue_unit"]
            elif kind:
                decisions.append(from_decision(x, kind, path, notes))
            else:
                unread.append(name)
                continue
            d["sources"].append({"name": name, "kind": "decision", **({"as_of": x["date"]} if x.get("date") else {})})
            continue
        if ext not in TABLES:
            unread.append(name)
            continue
        if ext == ".xlsx":
            rows, sheets = read_xlsx(path, sheet)
            if len(sheets) > 1:
                notes.append(f"{name}: read the sheet {sheet or sheets[0]!r}; there is also {', '.join(s for s in sheets if s != (sheet or sheets[0]))} (--sheet)")
        else:
            rows = read_text_table(path)
        if len(rows) < 2:
            unread.append(name)
            continue
        got, info = table_products(rows, forced or {}, notes, name)
        if not got:
            unread.append(name)
            continue
        unit_hint = unit_hint or info.get("now_header", "")
        d["sources"].append({"name": name, "kind": "table"})
        found += [dict(q, file=name) for q in got]

    by_name = {}
    for q in found:
        key = q["name"].strip().lower()
        if key not in by_name:
            by_name[key] = q
            continue
        old = by_name[key]
        for f, v in q.items():
            if f in ("name", "file") or v is None:
                continue
            if old.get(f) is None:
                old[f] = v
            elif f in ("now", "asked", "next", "revenue") and abs(old[f] - v) > P.EPS and old["file"] != q["file"]:
                notes.append(f"{old['name']}: {f} is {old[f]:g} in {old['file']} and {v:g} in {q['file']}. Ask which is right; {old[f]:g} is used for now")
    for q in by_name.values():
        p = {"id": product_id(q["name"], {x["id"] for x in d["products"]}), "name": q["name"],
             "kind": q.get("kind") or ("bet" if re.search(r"pilot|beta|prototype|idea|bet|discovery|explor", str(q.get("stage", "")), re.I) else "product"),
             "call": None, "now": None if q["now"] is None else P.amount(q["now"]), "next": None if q["next"] is None else P.amount(q["next"])}
        if q.get("asked") is not None:
            p["asked"] = P.amount(q["asked"])
        if q["revenue"] is not None:
            p["revenue"] = {"value": P.amount(q["revenue"])}
            if q.get("growth"):
                p["revenue"]["growth"] = q["growth"]
        elif q.get("growth"):
            p["trend_note"] = q["growth"]
        if q.get("owner_note"):
            notes.append(f"{q['name']}: note in the sheet, not copied to the page: {q['owner_note']!r}")
        if q.get("promise"):
            p["related"] = [{"skill": "fund-or-not", "title": f"Had to show: {q['promise'].get('measure')} by {q['promise'].get('by')}",
                             "call": str(q.get("was")).capitalize(), "file": q["file"], **({"date": q["date"]} if q.get("date") else {})}]
        d["products"].append(p)
    if re.search(r"budget|spend|cost", unit_hint, re.I):
        d["unit"] = {"kind": "money"}
        notes.append(f"{unit_hint!r} looks like money, so the split is in money: add the currency to unit")
    revs = [p["revenue"]["value"] for p in d["products"] if p.get("revenue")]
    if any(0 < abs(r) < 5000 for r in revs) and revs and max(revs) >= 1e5:
        notes.append("revenue runs from very small to very large numbers: one may be in another unit. Left as written, ask")
    elif revs and max(revs) >= 1e5 and "revenue_unit" not in d:
        for p in d["products"]:
            if p.get("revenue"):
                p["revenue"]["value"] = P.amount(p["revenue"]["value"] / 1e6)
        d["revenue_unit"] = {"suffix": "M"}
        notes.append("revenue is written in millions, rounded to two decimals: add the currency to revenue_unit")
    today = [p["now"] for p in d["products"]]
    if today and all(P.is_num(v) for v in today):
        d["total_now"] = P.amount(sum(today))
        notes.append(f"today adds up to {d['total_now']:g} over {len(today)} products. Ask what the total for the next period is")
    for rel, ev, gaps in decisions:
        rel["evidence"] = []
        for x in ev:
            x = dict(id=f"E{len(d['evidence']) + 1}", **x)
            d["evidence"].append(x)
            rel["evidence"].append(x["id"])
        d["gaps"] += gaps
    if decisions:
        d["unplaced_decisions"] = [rel for rel, _, _ in decisions]
    if len(d["products"]) > P.MAX_PRODUCTS:
        notes.append(f"{len(d['products'])} rows is more than one page can hold ({P.MAX_PRODUCTS}). Ask which to group")
    return d, notes, unread


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("-o", "--out", default="portfolio.json")
    ap.add_argument("--sheet", help="which sheet of an .xlsx to read (default: the first visible one)")
    ap.add_argument("--map", action="append", default=[], metavar="COLUMN=FIELD", help="say what a column is when the guess is wrong")
    a = ap.parse_args(argv)
    if os.path.exists(a.out):
        print(f"{a.out} already exists: choose another name with -o, so nothing is overwritten", file=sys.stderr)
        return 1
    forced = {}
    for m in a.map:
        col, _, field = m.rpartition("=")
        if field not in FIELDS or not col:
            print(f"--map {m!r}: write it as \"Column name=field\", with one of {', '.join(FIELDS)}", file=sys.stderr)
            return 2
        forced[col.strip().lower()] = field
    try:
        d, notes, unread = build(a.files, a.sheet, forced)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ElementTree.ParseError) as err:
        print(f"could not read a file: {err}", file=sys.stderr)
        return 1
    V.write_json(a.out, d)
    print(f"Wrote {a.out}: {len(d['products'])} products, {len(d['evidence'])} evidence items. No calls yet: those need your judgement")
    for n in notes:
        print("  check:", n)
    for n in unread:
        print("  read this one yourself:", n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
