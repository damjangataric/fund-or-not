#!/usr/bin/env python3
"""Load and check a portfolio.json file. Standard library only.

The JSON file is the saved state of a fund-or-not run: Claude writes it, render.py turns it into the page.
check() returns a list of problems; an empty list means the file is fine to render.
A "rough" page may still miss things a decision needs: missing() lists them and the page shows them as open.
Wrong numbers are never allowed, rough or not.
The total has to balance: what the products get next, plus what is held back, equals what there is.

Usage:
  python portfolio.py path/to/portfolio.json      print problems and totals, exit 1 if there are problems
"""
import datetime as dt
import json
import re
import sys

CALLS = ("fund", "hold", "fix", "stop")
KINDS = ("product", "bet")
TRENDS = ("growing", "stable", "shrinking", "new", "unknown")
CONFIDENCE = ("low", "medium", "high")
STATUSES = ("rough", "draft", "final")
OPEN_ANSWERS = ("later", "no", "done")   # what the user said to "Go through what's still open?"
READERS = ("leadership", "board", "company")
UNITS = ("people", "money", "share")
STRENGTHS = {
    0: "Assumption",
    1: "Opinion",
    2: "Anecdote",
    3: "Data",
    4: "Tested",
}
OLD_DAYS = 183   # a source older than this is pointed out
SOURCE_KINDS = ("table", "document", "email", "chat", "issue", "page", "research", "feedback", "analytics", "decision", "conversation", "other")
ABOUT = ("use", "other")   # what an evidence item shows: that people use, keep, buy or leave it, or anything else
CALL_BAR = 3   # evidence a Fund, Hold or Stop needs before it is well supported
EXIT_PARTS = ("customers", "contracts", "revenue_lost", "people", "first_step")
ROUGH_NOTE = "This page is still rough. Use it to find the gaps, not to decide."
RISK_WORDS = "The biggest risk of the call on "
EXIT_WORDS = {"customers": "customers", "contracts": "contracts", "revenue_lost": "revenue given up", "people": "people",
              "first_step": "first step", "by": "closing date"}
# The five questions every product answers. "trend" also has a one-line text in trend_note.
QUESTIONS = ("trend", "customers", "fit", "needed_by", "start_today")
MAX_PRODUCTS = 12
MIN_PRODUCTS = 3
MIN_OPTIONS = 3
EPS = 0.005


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def dicts(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def products(d):
    return dicts(d.get("products"))


def amount(v):
    """A clean number for sums and for the page: 0.1 + 0.2 is 0.3, and 8.0 is 8."""
    v = round(float(v), 2)
    return int(v) if v == int(v) else v


def totals(d):
    """What there is, what is assigned, what moves. Every number the page adds up comes from here."""
    ps = [p for p in products(d) if is_num(p.get("now")) and is_num(p.get("next"))]
    now = sum(p["now"] for p in ps)
    assigned = sum(p["next"] for p in ps)
    hb = d.get("held_back") if isinstance(d.get("held_back"), dict) else {}
    held = hb.get("amount") if is_num(hb.get("amount")) else 0
    down = sum(max(0, p["now"] - p["next"]) for p in ps)
    up = sum(max(0, p["next"] - p["now"]) for p in ps)
    return {
        "total": amount(d["total"]) if is_num(d.get("total")) else None,
        "now": amount(now),
        "assigned": amount(assigned),
        "held": amount(held),
        "freed": amount(down),
        "added": amount(up),
        # freed amounts that land somewhere else; the rest of what is freed leaves the total
        "moved": amount(min(down, up + held)),
    }


def asked_total(d):
    """What the teams asked for together, or None while any product has no request: a partial sum would mislead."""
    vals = [q.get("asked") for q in products(d)]
    return amount(sum(vals)) if vals and all(is_num(v) for v in vals) else None


def revenue(p):
    r = p.get("revenue")
    return r if isinstance(r, dict) and is_num(r.get("value")) else None


def revenue_total(d):
    """The sum, or None while any product's revenue is unknown: a share of a partial total would mislead."""
    vals = [revenue(p) for p in products(d)]
    if not vals or any(v is None for v in vals):
        return None
    return amount(sum(v["value"] for v in vals))


def swap(d):
    """What closing products gives up in revenue, against what the funded ones may add. None when the split closes nothing that earns.
    "adds" is None while no funded product has a number: the page then says it isn't known."""
    stops = [q for q in products(d) if q.get("call") == "stop" and revenue(q) and revenue(q)["value"] > 0]
    if not stops:
        return None
    funds = [q for q in products(d) if q.get("call") == "fund"]
    known = [q for q in funds if isinstance(q.get("may_add"), dict) and is_num(q["may_add"].get("value"))]
    return {"stops": stops, "funds": funds, "known": known,
            "gives_up": amount(sum(revenue(q)["value"] for q in stops)),
            "adds": amount(sum(q["may_add"]["value"] for q in known)) if known else None}


def evidence_index(d):
    return {ev.get("id"): ev for ev in dicts(d.get("evidence"))}


def strongest(d, ids):
    """The strongest evidence level among the cited ids, or 0 (assumption) when nothing is cited."""
    idx = evidence_index(d)
    levels = [idx[i].get("strength", 0) for i in ids or [] if i in idx]
    return max(levels) if levels else 0


def backing(d, ids):
    """How well the cited evidence supports a call. Strong evidence about something else, such as the value of a contract,
    doesn't count; an item that doesn't say what it is about does (check() asks for it where it matters)."""
    idx = evidence_index(d)
    return strongest(d, [i for i in ids or [] if i in idx and idx[i].get("about") != "other"])


def unconfirmed(d, ids):
    """Cited evidence that is only an opinion or an assumption, next to stronger items or on its own."""
    idx = evidence_index(d)
    return [i for i in ids or [] if i in idx and idx[i].get("strength", 0) <= 1]


def unanswered(p):
    """Which of the five questions this product has no answer to yet."""
    out = []
    for q in QUESTIONS:
        v = p.get(q)
        if q == "needed_by":
            if v is None and not p.get("needed_by_note"):   # [] means: nothing depends on it
                out.append(q)
        elif v in (None, "", "unknown"):
            out.append(q)
    return out


def _need(d, key, where, problems, kind=str):
    v = d.get(key)
    if v is None or (kind is str and not str(v).strip()):
        problems.append(f"{where}.{key} is missing")
        return None
    if not isinstance(v, kind):
        problems.append(f"{where}.{key} should be {kind.__name__}")
        return None
    return v


def _enum(value, allowed, where, problems):
    if value is not None and value not in allowed:
        problems.append(f"{where} is {value!r}; use one of {', '.join(allowed)}")


def _date(value, where, problems):
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        problems.append(f"{where} is {value!r}; write the date as YYYY-MM-DD")
        return None


def check(d):
    """Everything that stops this file from being rendered."""
    hard, soft = _review(d)
    if isinstance(d, dict) and d.get("status") == "rough":
        return hard
    return hard + [tech for tech, _ in soft]


def missing(d):
    """What a rough version still lacks, in words for the page. Empty for a draft: there it is a problem instead."""
    if d.get("status") != "rough":
        return []
    out, risks = [], []
    for _, plain in _review(d)[1]:
        (risks if plain.startswith(RISK_WORDS) else out).append(plain)
    if risks:
        out.append(f"{RISK_WORDS}{', '.join(r[len(RISK_WORDS):] for r in risks)}")
    return out


def _review(d):
    """(problems, things that are only missing). The second kind is a pair: for the checker, for the page."""
    p, soft = [], []
    if not isinstance(d, dict):
        return ["the file should hold one JSON object"], soft
    for key in ("title", "question", "period", "date", "summary"):
        _need(d, key, "portfolio", p)
    for key in ("date", "decide_by", "effective_by"):
        if d.get(key):
            _date(d[key], f"portfolio.{key}", p)
    _enum(d.get("status", "draft"), STATUSES, "portfolio.status", p)
    _enum(d.get("open_questions"), OPEN_ANSWERS, "portfolio.open_questions", p)
    _enum(d.get("readers", "leadership"), READERS, "portfolio.readers", p)
    if d.get("confidence") is None:
        p.append("portfolio.confidence is missing")
    _enum(d.get("confidence"), CONFIDENCE, "portfolio.confidence", p)
    unit = d.get("unit", {"kind": "people"})
    if not isinstance(unit, dict):
        p.append("unit should be an object with a kind: people, money or share")
    else:
        if unit.get("kind") is None:
            p.append("unit.kind is missing: people, money or share")
        _enum(unit.get("kind"), UNITS, "unit.kind", p)
        if unit.get("kind") == "money" and not (unit.get("prefix") or unit.get("suffix")):
            p.append("unit: give the currency for money (prefix \"€\", suffix \"M\")")

    for key in ("products", "evidence", "reasons", "flip_facts", "options", "sources", "conflicts"):
        v = d.get(key)
        if v is not None and not isinstance(v, list):
            p.append(f"{key} should be a list")
        elif key != "reasons" and any(not isinstance(x, dict) for x in v or []):
            p.append(f"{key} should hold objects")
    for key in ("gaps", "assumptions", "warnings", "skipped"):
        if d.get(key) is not None and not isinstance(d[key], list):
            p.append(f"{key} should be a list")
    if p and any("should be a list" in x or "should hold objects" in x for x in p):
        return p, soft

    ids = _check_evidence(d, p)

    def cited(obj, where):
        refs = obj.get("evidence") or []
        if not isinstance(refs, list):
            p.append(f"{where}.evidence should be a list of evidence ids")
            return
        for ref in refs:
            if ref not in ids:
                p.append(f"{where} cites {ref!r}, which is not in the evidence list")

    if not d.get("reasons"):
        soft.append(("reasons: give 1 to 5 key reasons", "The main reasons for the split"))
    elif len(d["reasons"]) > 5:
        p.append("reasons: give 1 to 5 key reasons")
    for i, r in enumerate(d.get("reasons") or []):
        if isinstance(r, dict):
            _need(r, "text", f"reasons[{i}]", p)
            cited(r, f"reasons[{i}]")
    if not d.get("flip_facts"):
        soft.append(("flip_facts: give 1 to 5 facts that would change the split", "Which facts would change the split"))
    elif len(d["flip_facts"]) > 5:
        p.append("flip_facts: give 1 to 5 facts that would change the split, not more")
    for i, f in enumerate(d.get("flip_facts") or []):
        for key in ("fact", "would_change", "how_to_find"):
            _need(f, key, f"flip_facts[{i}]", p)

    _check_products(d, cited, p, soft)
    _check_balance(d, p)
    _check_options(d, p, soft)
    _check_sources(d, p)
    for i, c in enumerate(d.get("conflicts") or []):
        for key in ("what", "used", "other"):
            _need(c, key, f"conflicts[{i}]", p)
    for rel in dicts(d.get("unplaced_decisions")):
        p.append(f"the earlier decision {rel.get('title')!r} is not placed yet: move it to related on the product it belongs to, or drop it")
    if d.get("made_up") is not None and not isinstance(d["made_up"], bool):
        p.append("made_up should be true or false")
    goals = d.get("goals")
    if goals is not None and (not isinstance(goals, list) or len(goals) > 3 or not all(isinstance(g, str) and g.strip() for g in goals)):
        p.append("goals: up to 3 short lines on what this split is for")
    for key in d.get("skipped") or []:
        if d.get(key) not in (None, "", []):
            p.append(f"{key} was skipped by the user but has a value ({d.get(key)!r}); leave it out instead of guessing")
    return p, soft


def _check_sources(d, p):
    for i, src in enumerate(d.get("sources") or []):
        w = f"sources[{i}]"
        _need(src, "name", w, p)
        _enum(src.get("kind"), SOURCE_KINDS, f"{w}.kind", p)
        if src.get("as_of"):
            _date(src["as_of"], f"{w}.as_of", p)


def _check_evidence(d, p):
    ids = set()
    for i, ev in enumerate(d.get("evidence") or []):
        where = f"evidence[{i}]"
        eid = _need(ev, "id", where, p)
        if eid in ids:
            p.append(f"{where}.id {eid!r} is used twice")
        ids.add(eid)
        claim = _need(ev, "claim", where, p)
        _enum(ev.get("about"), ABOUT, f"{where}.about", p)
        _need(ev, "source", where, p)
        s = ev.get("strength")
        if not is_num(s) or s not in STRENGTHS:
            p.append(f"{where}.strength should be 0-4 (0 assumption, 1 opinion, 2 anecdote, 3 data, 4 tested)")
        if str(claim or "").strip().lower().startswith(("no ", "none ", "there is no", "we have no", "nobody ")):
            p.append(f"{where} describes something missing ({claim!r}); put it in gaps, not evidence")
    behind_calls = {ref for q in products(d) if isinstance(q.get("evidence"), list) for ref in q["evidence"] if isinstance(ref, str)}
    for i, ev in enumerate(d.get("evidence") or []):
        if ev.get("id") in behind_calls and is_num(ev.get("strength")) and ev["strength"] >= CALL_BAR and ev.get("about") is None:
            p.append(f"evidence[{i}].about is missing ({ev.get('claim')!r}): use \"use\" when it shows that people use it, stay, buy more or leave, "
                     "or how well it did in a test; use \"other\" for anything else, such as a contract's value, a cost or a date")
    return ids


def _check_products(d, cited, p, soft):
    ps = d.get("products") or []
    if not MIN_PRODUCTS <= len(ps) <= MAX_PRODUCTS:
        p.append(f"products: give {MIN_PRODUCTS} to {MAX_PRODUCTS} products or bets, not {len(ps)}. "
                 "Group small ones, or use build-or-not for a single one")
    seen, names, calls = set(), set(), {}
    for q in ps:
        if q.get("id") in seen:
            p.append(f"products: the id {q.get('id')!r} is used twice")
        seen.add(q.get("id"))
        name = str(q.get("name") or "").strip().lower()
        if name and name in names:
            p.append(f"products: {q.get('name')!r} is listed twice")
        names.add(name)
        calls[q.get("id")] = q.get("call")
    for i, q in enumerate(ps):
        w = f"products[{i}] ({q.get('name') or 'no name'})"
        name = q.get("name")
        for key in ("id", "name", "why"):
            _need(q, key, w, p)
        if not str(q.get("risk") or "").strip():
            soft.append((f"{w}.risk is missing: the biggest risk of this call", f"{RISK_WORDS}{name}"))
        if q.get("id") and not re.match(r"^[a-z0-9][a-z0-9-]*$", str(q["id"])):
            p.append(f"{w}.id should be lower-case letters, digits and hyphens")
        _enum(q.get("kind", "product"), KINDS, f"{w}.kind", p)
        _enum(q.get("trend"), TRENDS, f"{w}.trend", p)
        call = q.get("call")
        if call is None:
            p.append(f"{w}.call is missing")
        _enum(call, CALLS, f"{w}.call", p)
        cited(q, w)
        ok = True
        for key in ("now", "next"):
            if not is_num(q.get(key)):
                p.append(f"{w}.{key} should be a number: ask for it, don't fill it in")
                ok = False
            elif q[key] < 0:
                p.append(f"{w}.{key} can't be below zero")
        if q.get("asked") is not None and (not is_num(q["asked"]) or q["asked"] < 0):
            p.append(f"{w}.asked should be a number: what the team asked for. Leave it out when they asked for nothing")
        r = q.get("revenue")
        if r is not None and revenue(q) is None:
            p.append(f"{w}.revenue needs a number in value (0 for none yet); leave revenue out when nobody knows it")
        add = q.get("may_add")
        if add is not None:
            if not isinstance(add, dict) or not is_num(add.get("value")):
                p.append(f"{w}.may_add needs a number in value; leave may_add out when nobody knows it")
            else:
                _need(add, "basis", f"{w}.may_add", p)
            if call != "fund":
                p.append(f"{w} has may_add but its call is {call!r}; only Fund has it")
        nb = q.get("needed_by")
        if nb is not None and not isinstance(nb, list):
            p.append(f"{w}.needed_by should be a list of product ids ([] when nothing depends on it)")
            nb = None
        for ref in nb or []:
            if ref not in seen:
                p.append(f"{w}.needed_by names {ref!r}, which is not a product id here (use needed_by_note for anything else)")
            elif ref == q.get("id"):
                p.append(f"{w}.needed_by names the product itself")
        if ok:
            _check_call(q, call, w, p)
        if q.get("must_show") is not None:
            _check_must_show(q, w, p)
        elif call in ("fund", "fix"):
            soft.append((f"{w}.must_show is missing: one measure, a date, and what happens if it is missed",
                         f"What {name} has to show, and by when"))
        elif call == "hold" and q.get("kind") == "bet":
            soft.append((f"{w}: a bet on Hold needs must_show, or it can stay a bet for ever", f"What {name} has to show to stay, and by when"))
        if call == "fix" and not str(q.get("cause") or "").strip():
            soft.append((f"{w}.cause is missing: Fix names the one cause it is meant to fix", f"The one cause to fix in {name}"))
        fixed = q.get("fixed")
        if fixed is not None:
            if not isinstance(fixed, dict):
                p.append(f"{w}.fixed should say who decided this one beforehand (by) and why")
            else:
                for key in ("by", "why"):
                    _need(fixed, key, f"{w}.fixed", p)
        rel = q.get("related")
        if rel is not None and (not isinstance(rel, list) or not all(isinstance(x, dict) and x.get("title") and x.get("call") for x in rel)):
            p.append(f"{w}.related should be a list of earlier decisions, each with a title and a call")
        if call == "stop":
            _check_exit(q, w, [n for n in nb or [] if calls.get(n) != "stop"], p, soft)
        elif q.get("exit") is not None:
            p.append(f"{w} has an exit but its call is {call!r}; only Stop has an exit")


def _check_call(q, call, w, p):
    now, nxt = q["now"], q["next"]
    if call == "fund" and nxt <= now + EPS:
        p.append(f"{w} is Fund but gets no more than today ({now:g} to {nxt:g}); Fund means more, otherwise it is Hold")
    if call == "hold" and nxt > now + EPS:
        p.append(f"{w} is Hold but gets more than today ({now:g} to {nxt:g}); more is Fund, with its own evidence")
    if call in ("hold", "fix") and nxt <= EPS:
        p.append(f"{w} is {call.capitalize()} with nothing left to run it; that is Stop")
    if call == "stop" and nxt > now + EPS:
        p.append(f"{w} is Stop but gets more than today ({now:g} to {nxt:g})")


def _check_must_show(q, w, p):
    m = q.get("must_show")
    if not isinstance(m, dict):
        p.append(f"{w}.must_show is missing: one measure, a date, and what happens if it is missed")
        return
    for key in ("measure", "by", "if_not"):
        _need(m, key, f"{w}.must_show", p)
    if m.get("by"):
        _date(m["by"], f"{w}.must_show.by", p)


def _check_exit(q, w, dependents, p, soft):
    x = q.get("exit")
    if x is not None and not isinstance(x, dict):
        p.append(f"{w}.exit should be an object")
        return
    x = x or {}
    lacks = [k for k in EXIT_PARTS + ("by",) if not str(x.get(k) or "").strip()]
    if lacks:
        words = [EXIT_WORDS[k] for k in lacks]
        soft.append((f"{w}.exit is missing {', '.join(lacks)}: Stop needs a full exit",
                     f"The exit plan for {q.get('name')}: {', '.join(words)}"))
    if x.get("by"):
        _date(x["by"], f"{w}.exit.by", p)
    if dependents and not str(x.get("dependents") or "").strip():
        soft.append((f"{w} is Stop, but {', '.join(dependents)} depends on it: say in exit.dependents what happens to it",
                     f"What happens to the products that depend on {q.get('name')}"))


def _check_balance(d, p):
    if not is_num(d.get("total")) or d["total"] <= 0:
        p.append("total is missing: how much is there to hand out in this period?")
        return
    hb = d.get("held_back")
    if hb is not None:
        if not isinstance(hb, dict) or not is_num(hb.get("amount")) or hb["amount"] < 0:
            p.append("held_back.amount should be a number (leave held_back out when nothing is kept back)")
            return
        if hb["amount"] > 0:
            for key in ("until", "why"):
                _need(hb, key, "held_back", p)
            if hb.get("until"):
                _date(hb["until"], "held_back.until", p)
    if any(not is_num(q.get("next")) or not is_num(q.get("now")) for q in products(d)):
        return   # already reported; a total over missing numbers says nothing
    t = totals(d)
    used = amount(t["assigned"] + t["held"])
    diff = amount(used - t["total"])
    if diff > 0:
        p.append(f"the split hands out {used:g} ({t['assigned']:g} assigned + {t['held']:g} held back) "
                 f"but there is only {t['total']:g}: take {diff:g} away somewhere")
    elif diff < 0:
        p.append(f"the split hands out {used:g} ({t['assigned']:g} assigned + {t['held']:g} held back) "
                 f"but there is {t['total']:g}: {-diff:g} is not accounted for. Assign it, or hold it back on purpose with a date and a reason")
    if is_num(d.get("total_now")) and abs(d["total_now"] - t["now"]) > EPS:
        p.append(f"today's numbers add up to {t['now']:g}, but total_now says {d['total_now']:g}: find the difference before deciding")
    elif d.get("total_now") is None and abs(t["now"] - t["total"]) > EPS:
        p.append(f"today's numbers add up to {t['now']:g} and the total for the period is {t['total']:g}. "
                 f"If the total really changes, set total_now to {t['now']:g}; if not, a number is wrong")


def _check_options(d, p, soft):
    opts = d.get("options") or []
    if len(opts) < MIN_OPTIONS:
        soft.append((f"options: compare at least {MIN_OPTIONS}, one of them last year's split", "Other ways to split, including keeping today's"))
    for i, o in enumerate(opts):
        _need(o, "option", f"options[{i}]", p)
        _need(o, "why", f"options[{i}]", p)
    if opts and sum(1 for o in opts if o.get("last_year")) != 1:
        (p if len(opts) >= MIN_OPTIONS else []).append("options: mark exactly one option with last_year, so today's split has to defend itself")
    if opts and sum(1 for o in opts if o.get("chosen")) != 1:
        p.append("options: mark exactly one option as chosen")


def auto_warnings(d):
    """Warnings the page always shows, whatever Claude wrote."""
    out = []
    by_id = {q.get("id"): q for q in products(d)}
    for q in products(d):
        call, name = q.get("call"), q.get("name")
        s = backing(d, q.get("evidence"))
        level = f"{STRENGTHS[s].lower()}-level evidence only" if s or not q.get("evidence") else "evidence that doesn't show use or growth"
        if call == "fund" and s < CALL_BAR:
            out.append(f"{name} gets more on {level}. Funding usually needs data on growth or "
                       f"retention, or a tested bet. Test it first, or fund it in steps.")
        elif call == "stop" and s < CALL_BAR:
            out.append(f"Stopping {name} rests on {level}. Get usage or revenue data before anyone is told"
                       + (", and judge a new bet on its tests, not on revenue it couldn't have yet." if q.get("kind") == "bet" else "."))
        elif call == "hold" and s < CALL_BAR and q.get("kind") != "bet":
            out.append(f"{name} is held as stable on {level}. Check growth and cancellations before relying on it.")
        cut = is_num(q.get("now")) and is_num(q.get("next")) and q["now"] > 0 and q["next"] <= q["now"] / 2
        users = [by_id[n]["name"] for n in q.get("needed_by") or [] if n in by_id and by_id[n].get("call") != "stop"] \
            if isinstance(q.get("needed_by"), list) else []
        if cut and users and call in ("hold", "fix"):
            out.append(f"{name} loses half or more of what it has today, and {' and '.join(users)} depends on it. Check what breaks.")
        if isinstance(q.get("fixed"), dict) and s < CALL_BAR and q["fixed"].get("by"):
            out.append(f"{name} was decided beforehand by {q['fixed']['by']}, not by this comparison. It rests on {level}.")
    s = swap(d)
    if s and s["adds"] is not None and len(s["known"]) == len(s["funds"]) and s["adds"] < s["gives_up"]:
        out.append("This split gives up more revenue than it is expected to bring in. Decide whether the other reasons are worth the difference.")
    t = totals(d)
    if d.get("status") == "rough":
        out.insert(0, ROUGH_NOTE)
    if products(d) and not t["freed"] and not t["added"]:
        out.append("Nothing moves in this split. Check that each product would get the same again if you started from zero.")
    return out


def auto_gaps(d):
    """Open questions the numbers themselves show."""
    out = missing(d)
    out += [f"{c['what']}: which number is right, {c['used']}, or {c['other']}" for c in dicts(d.get("conflicts"))]
    s = swap(d)
    if s:
        out += [f"How much revenue the extra people on {q['name']} would bring in" for q in s["funds"] if q not in s["known"]]
    unknown = [str(q.get("name")) for q in products(d) if revenue(q) is None]
    if unknown and len(unknown) == len(products(d)):
        out.append("What revenue each of them brings in")
    elif unknown:
        out.append(f"Revenue for {', '.join(unknown)}")
    try:
        today = dt.date.fromisoformat(str(d.get("date")))
    except ValueError:
        return out
    for src in dicts(d.get("sources")):
        if src.get("as_of"):
            age = (today - dt.date.fromisoformat(str(src["as_of"]))).days
            if age > OLD_DAYS:
                out.append(f"Whether {src['name']} still holds: it is {round(age / 30.4)} months old")
    return out


_COUNTED = re.compile(r"(\d[\d,. ]*)\s+(?:[^\W\d][\w-]*\s+){0,2}?(people|persons|employees|users|learners|testers|participants|customers|clients|"
                      r"companies|shops|teams|answers|interviews)\b", re.I)


def _counts(text):
    """{what is counted: the largest number of them} in a text: "210 employees" is 210 people."""
    out = {}
    for num, noun in _COUNTED.findall(str(text or "")):
        digits = re.sub(r"[,. ]", "", num)
        noun = noun.lower()
        kind = noun if noun in ("customers", "clients", "companies", "shops", "teams", "answers", "interviews") else "people"
        out[kind] = max(out.get(kind, 0), int(digits))
    return out


def target_notes(d):
    """Targets that count more people, customers or answers than any fact here has. Only a prompt: must_show.needs answers it."""
    known = {}
    texts = [ev.get("claim") for ev in dicts(d.get("evidence"))] + [q.get("customers") for q in products(d)]
    for text in texts:
        for kind, n in _counts(text).items():
            known[kind] = max(known.get(kind, 0), n)
    out = []
    for q in products(d):
        m = q.get("must_show")
        if not isinstance(m, dict) or m.get("needs"):
            continue
        for kind, n in _counts(m.get("measure")).items():
            if 0 < known.get(kind, 0) < n:
                out.append(f"{q.get('name')} has to show something with {n:,} {kind}, but the most in the evidence is {known[kind]:,}. "
                           "Set a target it can reach by then, or say in must_show.needs what is missing for it")
    return out


def evidence_notes(d):
    """Evidence rated as an assumption: it has a source, so either the rating or the place is wrong."""
    return [f"{ev.get('id')} is rated Assumption, which means no source, but it names one ({ev.get('source')}). "
            "Rate it by what that source is, or move it to assumptions" for ev in dicts(d.get("evidence")) if ev.get("strength") == 0]


# Prompts for the sharing check, not verdicts. Stricter than build-or-not: these pages touch jobs and customers.
SENSITIVE = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "an email address"),
    (r"\+?\d[\d ()-]{8,}\d", "a phone number"),
    (r"\b(between us|off the record|in confidence|confidential|don'?t tell|not for sharing|rumou?r)\b", "something said in confidence"),
    (r"\b(salar(y|ies)|performance (review|issue|problem)s?|underperform\w*|sick leave|fired|firing|la(y|id)[ -]?offs?|redundanc\w*|"
     r"made redundant|let go|job cuts?|cut jobs|severance|headcount reduction)\b", "people data or job cuts"),
    (r"\b(acqui(re|red|sition)|merger|takeover|due diligence|sell the (company|business))\b", "a possible deal"),
]
_SKIP = ("skipped", "date", "decide_by", "effective_by", "until", "by", "as_of", "id", "status", "lang", "schema_version", "file_version", "readers", "open_questions")


def sharing_flags(d):
    """Text on the page that may not be meant for its readers."""
    out = []

    def scan(value, where):
        if isinstance(value, str):
            for pat, kind in SENSITIVE:
                m = re.search(pat, value, re.I)
                if m:
                    out.append(f"{where} has {kind} ({m.group(0)!r}): ask before sharing")
        elif isinstance(value, dict):
            for k, v in value.items():
                if k not in _SKIP:
                    scan(v, f"{where}.{k}" if where else k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                scan(v, f"{where}[{i}]")
    scan(d, "")
    stops = [q.get("name") for q in products(d) if q.get("call") == "stop"]
    if d.get("readers") == "company" and stops:
        out.append(f"the page is for the whole company and shows Stop for {', '.join(stops)}: "
                   "make sure the teams and customers concerned have been told first")
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    d = load(argv[1])
    problems = check(d)
    for prob in problems:
        print("-", prob)
    if isinstance(d, dict) and not problems:
        for m in missing(d):
            print("  still open:", m)
        t = totals(d)
        print(f"OK: {t['now']:g} today, {t['assigned']:g} assigned + {t['held']:g} held back = {t['total']:g}, {t['moved']:g} moved")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
