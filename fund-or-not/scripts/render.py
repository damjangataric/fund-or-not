#!/usr/bin/env python3
"""Render portfolio.json to a self-contained portfolio page (HTML that prints to PDF). Standard library only.

Usage:
  python render.py portfolio.json                                 # writes <title>-portfolio-v1.html, .pdf and .json
  python render.py portfolio.json --no-pdf                        # without the PDF
  python render.py portfolio.json --brand <pack folder or .zip>   # brand-system pack
  python render.py portfolio.json --style style.json              # style given now
  python render.py portfolio.json --look alpine                   # the look of the demo pages, with the company's initials
  python render.py portfolio.json --default-look                  # the user was asked and wants no brand
The version in the file name goes up only when the page or the data changed since the last render.
It refuses to render while portfolio.json has problems (see portfolio.py), including a split that doesn't balance.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio as P  # noqa: E402
import theme as T  # noqa: E402
import versioning as V  # noqa: E402
import wording as W  # noqa: E402
from pagekit import (chips, confidence, e, fmt_date, link_opts, meter, opt_key, save_pdf, section,  # noqa: E402
                     text_or_item)

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
CALL = {"fund": "Fund", "hold": "Hold", "fix": "Fix", "stop": "Stop"}
CALL_HINT = {"fund": "More than today", "hold": "The same or less, kept healthy",
             "fix": "Limited time, one thing to prove", "stop": "Close it, with a plan for customers"}
READERS = {"leadership": "Leadership team only", "board": "Board and leadership team", "company": "Whole company"}
TREND = {"growing": "Growing", "stable": "Stable", "shrinking": "Shrinking", "new": "Too new to say", "unknown": None}
QUESTION = {
    "trend": "Is it growing, stable or shrinking?",
    "customers": "Do customers use it and stay?",
    "fit": "Does it fit where we are going?",
    "needed_by": "What else depends on it?",
    "start_today": "If we didn't have it, would we start it today?",
}
EXIT_LABEL = (("customers", "Customers"), ("contracts", "Contracts"), ("revenue_lost", "Revenue we give up"),
              ("alternative", "Where customers can go"), ("dependents", "Products that use it"), ("people", "People"), ("first_step", "First step"))
UNKNOWN = "Not known yet"


def fmt_num(v, unit=None):
    """1234.5 -> 1,234.5, with the unit's prefix and suffix."""
    unit = unit or {}
    v = P.amount(v)
    text = f"{abs(v):,}" if isinstance(v, int) else f"{abs(v):,.2f}".rstrip("0").rstrip(".")
    return f'{"−" if v < 0 else ""}{unit.get("prefix") or ""}{text}{unit.get("suffix") or ""}'


def unit_of(d):
    """How the thing being shared out is written: a formatter, its name after a number, and its column heading."""
    u = d.get("unit") or {"kind": "people"}
    kind = u.get("kind", "people")
    if kind == "share":
        u = {"prefix": "", "suffix": "%"}
    heading = {"people": "People", "money": "Budget", "share": "Share"}[kind]
    noun = {"people": "people", "money": "", "share": ""}[kind]
    fmt = lambda v: fmt_num(v, u if kind != "people" else {})   # noqa: E731

    def words(v):
        if kind == "people":
            return f"{fmt(v)} {'person' if P.amount(v) == 1 else 'people'}"
        return fmt(v)
    return {"kind": kind, "fmt": fmt, "words": words, "heading": heading, "noun": noun}


def headline(d, u):
    """The big line in the box: how much moves, worked out from the split, never typed in."""
    t = P.totals(d)
    grows = P.amount(t["total"] - t["now"])
    by = f", by {fmt_date(d['effective_by'])}" if d.get("effective_by") else ""
    if grows:
        sub = f"{u['words'](t['now'])} today, {u['fmt'](t['total'])} in {d['period']}{by}"
    else:
        sub = f"out of {u['fmt'](t['total'])}{by}"
    asked = P.asked_total(d)
    if asked is not None:
        sub += f". Teams asked for {u['fmt'](asked)}"
    if t["moved"]:
        return f"Move {u['words'](t['moved'])}", sub
    if grows > 0:
        return f"Add {u['words'](grows)}", sub
    if grows < 0:
        return f"Cut {u['words'](-grows)}", sub
    return "Keep today's split", sub


def bar(kind, value, top):
    return f'<span class="bar {kind}" style="width:{max(0, value) / top * 100:.1f}%"></span>' if value > 0 else ""


def opinion_note(d, ids):
    """Marks a reason or a call that leans on something nobody has confirmed, so it can't read as a fact."""
    weak = P.unconfirmed(d, ids)
    return f'<span class="unsure">Not confirmed: {e(", ".join(weak))}</span>' if weak else ""


def backing_label(s, q):
    """The strength of what is known about use and growth. Strong evidence about something else must not look like support."""
    return meter(s) if s or not q.get("evidence") else '<span class="unsure">No evidence on use or growth</span>'


def stays_note(q, u):
    """Why a product that stops still has people: they are there until it is closed."""
    if q["call"] != "stop" or q["next"] <= 0:
        return ""
    verb = {True: "stays", False: "stay"}[q["next"] == 1] + " " if u["kind"] == "people" else ""
    by = (q.get("exit") or {}).get("by")
    return f'<small class="asked">{e(u["fmt"](q["next"]))} {verb}{"until " + e(fmt_date(by)) if by else "until it is closed"}</small>'


def rev_text(p, ru):
    r = P.revenue(p)
    if r is None:
        return UNKNOWN, ""
    if not r["value"]:
        return "None yet" if p.get("kind") == "bet" else fmt_num(0, ru), r.get("growth", "")
    return fmt_num(r["value"], ru), r.get("growth", "")


def summary_strip(d):
    tiles = []
    for call in P.CALLS:
        names = [q["name"] for q in P.products(d) if q["call"] == call]
        body = f'<span class="sc-list">{e(", ".join(names))}</span>' if names else '<span class="sc-list none">None</span>'
        tiles.append(f'<a class="sc" href="#split" title="{e(CALL_HINT[call])}"><span class="pill c-{call}">{CALL[call]}</span>{body}</a>')
    evs = d.get("evidence") or []
    by = {}
    for ev in evs:
        by[ev["strength"]] = by.get(ev["strength"], 0) + 1
    mix = ", ".join(f"{by[k]} {P.STRENGTHS[k].lower()}" for k in sorted(by, reverse=True))
    n_gaps = len(all_gaps(d))
    row = (f'<a class="sc-row" href="#evidence"><span class="sc-tq">Evidence</span>'
           f'<span>{len(evs)} item{"s" if len(evs) != 1 else ""}{": " + e(mix) if mix else ""}</span>'
           + (f'<span class="sc-gaps">{n_gaps} open question{"s" if n_gaps != 1 else ""}</span>' if n_gaps else "")
           + '<span class="sc-go">See sources</span></a>')
    return f'<nav class="scorecard" aria-label="The four calls">{"".join(tiles)}{row}</nav>'


def big_num(before, number, after):
    """A number set large, with its small words on either side."""
    return f'<span class="swap-w">{e(before)}</span> <b>{e(number)}</b> <span class="swap-w">{e(after)}</span>'


def swap_strip(d):
    """Page 1: the revenue the split gives up next to the revenue it may bring in. The sums come from the products."""
    s = P.swap(d)
    if not s:
        return ""
    ru = d.get("revenue_unit") or {}
    period = ru.get("period") or "a year"
    per = "a year" if re.match(r"in \d{4}$", period) else period
    names = lambda qs: " and ".join([", ".join(q["name"] for q in qs[:-1])] * (len(qs) > 1) + [qs[-1]["name"]])   # noqa: E731
    lost = f"All of today's revenue from {names(s['stops'])}"
    if s["adds"] is None:
        big, basis = e(UNKNOWN), f"Nobody has estimated it for {names(s['funds'])}" if s["funds"] else "Nothing gets more in this split"
    else:
        big = big_num("About", fmt_num(s['adds'], ru), per)
        basis = "; ".join(f"{q['name']}: {q['may_add']['basis']}" for q in s["known"])
        left = [q for q in s["funds"] if q not in s["known"]]
        if left:
            basis += f". Not known yet for {names(left)}"
    return (f'<dl class="swap"><div><dt>Revenue we give up</dt><dd>{big_num("Up to", fmt_num(s["gives_up"], ru), per)}<small>{e(lost)}</small></dd></div>'
            f'<div><dt>Revenue it may bring in</dt><dd{"" if s["adds"] is not None else " class=unknown"}>{big}<small>{e(basis)}</small></dd></div></dl>')


def conflicts_box(d):
    """Page 1: numbers on which two sources disagree, and which one this page uses."""
    items = ""
    for c in P.dicts(d.get("conflicts")):
        items += (f'<li><strong>{e(c["what"])}</strong> This page uses {e(c["used"])}. Another source says {e(c["other"])}.'
                  f'{" " + e(c["effect"]) if c.get("effect") else ""}</li>')
    return f'<div class="conflicts" role="note"><b>Numbers that disagree</b><ul>{items}</ul></div>' if items else ""


def all_gaps(d):
    return [str(g) for g in d.get("gaps") or []] + P.auto_gaps(d)


def answers(q, names):
    """The same five questions for every product. A missing answer says so instead of disappearing."""
    trend = TREND.get(q.get("trend"))
    note = q.get("trend_note") or (P.revenue(q) or {}).get("growth")
    if trend and note:
        trend = f"{trend}: {note}"
    if isinstance(q.get("needed_by"), list):
        needed = ", ".join(names[n] for n in q["needed_by"])
        if q.get("needed_by_note"):
            needed = f"{needed}. {q['needed_by_note']}" if needed else q["needed_by_note"]
        needed = needed or "Nothing here"
    else:
        needed = q.get("needed_by_note")
    vals = {"trend": trend, "customers": q.get("customers"), "fit": q.get("fit"), "needed_by": needed, "start_today": q.get("start_today")}
    cells = "".join(f'<div><dt>{e(QUESTION[k])}</dt><dd{"" if vals[k] else " class=unknown"}>{e(vals[k] or UNKNOWN)}</dd></div>' for k in P.QUESTIONS)
    more = []
    if (q.get("revenue") or {}).get("after_costs"):
        more.append(("What is left after costs", q["revenue"]["after_costs"]))
    if q.get("fixed"):
        more.append((f"Decided beforehand by {q['fixed']['by']}", q["fixed"]["why"]))
    for x in q.get("related") or []:
        when = f", {fmt_date(x['date'])}" if x.get("date") else ""
        more.append((f"Earlier decision{when}", f"{x['title']}: {x['call']}"))
    cells += "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in more)
    return cells + f'<div><dt>Biggest risk of this call</dt><dd{"" if q.get("risk") else " class=unknown"}>{e(q.get("risk") or UNKNOWN)}</dd></div>'


def split_section(d, u, idx, t_, for_print):
    ps, t = P.products(d), P.totals(d)
    names = {q["id"]: q["name"] for q in ps}
    ru = d.get("revenue_unit") or {}
    top = max([max(q["now"], q["next"]) for q in ps] + [0.01])   # never divide by zero
    with_rev = any(P.revenue(q) for q in ps)   # a column of "Not known yet" says nothing: the open questions say it once
    rows = []
    for q in ps:
        rev, sub = rev_text(q, ru)
        s = P.backing(d, q.get("evidence"))
        noun = f' {u["noun"]}' if u["noun"] else ""
        rows.append(f"""<details class="rk" id="p-{e(q['id'])}"{" open" if for_print else ""}>
  <summary class="rk-row"><span class="rk-name"><span>{e(q['name'])}{'<span class="kind">Bet</span>' if q.get("kind") == "bet" else ""}{'<span class="kind">Decided beforehand</span>' if q.get("fixed") else ""}</span></span>
  <span class="rk-rating"><span class="pill c-{q['call']}">{CALL[q['call']]}</span></span>
  <span class="ppl">{e(u['fmt'](q['now']))} → <b>{e(u['fmt'](q['next']))}</b>{noun}{bar("now", q["now"], top)}{bar("next", q["next"], top)}{f'<small class="asked">Asked for {e(u["fmt"](q["asked"]))}</small>' if P.is_num(q.get("asked")) else ""}{stays_note(q, u)}</span>
  {f'<span class="rev2"><span class="rev-l">Yearly revenue</span>{e(rev)}<small>{e(sub)}</small></span>' if with_rev else ""}
  <span class="rk-take">{t_(q['why'])}</span><span class="rk-chev" aria-hidden="true"></span></summary>
  <div class="rk-panel"><dl class="facts">{answers(q, names)}</dl><div class="rk-foot">{backing_label(s, q)}{chips(q.get("evidence"), idx)}{opinion_note(d, q.get("evidence")) if s != 1 else ""}</div></div>
</details>""")
    head = {"people": "People", "money": "Budget", "share": "Share"}[u["kind"]]
    key = (f'<div class="key"><span><i class="bar now"></i>{head} today</span><span><i class="bar next"></i>{head} proposed</span></div>')
    period = ru.get("period")
    rev_head = f'<span>{"Yearly revenue" if period in (None, "a year") else "Revenue " + e(period)}</span>' if with_rev else ""
    cols = (f'<div class="pf-h"><div class="pf-head" aria-hidden="true"><span>Product</span><span>Call</span><span>{head}</span>'
            f'{rev_head}<span>Why</span><span></span></div></div>')
    line = f'<b>{e(u["words"](t["assigned"]))} assigned</b>'
    hb = d.get("held_back") or {}
    if t["held"]:
        line += f', plus <b>{e(u["fmt"](t["held"]))} held back</b> until {e(fmt_date(hb["until"]))}, makes {e(u["fmt"](t["total"]))}'
        line = f'{line}. {e(hb["why"])}{"" if str(hb["why"]).rstrip().endswith(".") else "."}'
    rt = P.revenue_total(d)
    rev_line = f'<span>Revenue today: {e(fmt_num(rt, ru))}</span>' if rt else ""
    kicker = (f"The total stays at {u['words'](t['total'])}." if P.amount(t["now"]) == t["total"]
              else f"The total goes from {u['words'](t['now'])} to {u['fmt'](t['total'])}.")
    asked = P.asked_total(d)
    if asked is not None:
        diff = P.amount(asked - t["total"])
        kicker += f" Teams asked for {u['fmt'](asked)}" + (f", {u['fmt'](diff)} more than there {'is' if diff == 1 or u['kind'] != 'people' else 'are'}." if diff > 0 else ".")
    body = f'{key}<div class="pf-table{"" if with_rev else " no-rev"}">{cols}<div class="pf-rows">{"".join(rows)}</div></div><div class="pf-total"><span>{line}</span>{rev_line}</div>'
    if d.get("goals"):
        body = '<div class="goals"><span>What this split is for</span><ol>' + "".join(f"<li>{t_(g)}</li>" for g in d["goals"]) + "</ol></div>" + body
    # on paper every row is already open
    hint = ('<span class="on-screen">Open a row for the reasoning and sources.</span>'
            '<span class="on-paper">The reasoning and sources are under each row.</span>')
    return section("The proposed split", f'<p class="kicker">{e(kicker)} {hint}</p>{body}', "split").replace(
        "<section ", '<section class="pf" ', 1)


def share_section(d, u):
    """Where the people are against where the revenue comes from. Left out while any revenue is unknown."""
    rt, t = P.revenue_total(d), P.totals(d)
    if not rt or not t["now"]:
        return ""
    vals = [(q["name"], q["now"] / t["now"] * 100, P.revenue(q)["value"] / rt * 100) for q in P.products(d)]
    if any(r < 0 for _, _, r in vals):
        return ""
    vals.sort(key=lambda v: -v[1])
    top = max(max(a, b) for _, a, b in vals)
    rows = "".join(
        f'<div class="sh"><span class="sh-n">{e(n)}</span><span class="sh-b"><span>{bar("now", a, top)}</span><span>{a:.0f}%</span>'
        f'<span>{bar("money", b, top)}</span><span>{b:.0f}%</span></span></div>' for n, a, b in vals)
    what = {"people": "people", "money": "budget", "share": "effort"}[u["kind"]]
    key = f'<div class="key"><span><i class="bar now"></i>Share of {what}</span><span><i class="bar money"></i>Share of revenue</span></div>'
    title = {"people": "Where people work and where revenue comes from today",
             "money": "Where the budget goes and where revenue comes from today",
             "share": "Where the effort goes and where revenue comes from today"}[u["kind"]]
    return section(title, key + rows, "shares",
                   f"A gap is a question, not an answer: new products need {what} before they earn. It matters most for older products.")


def commit_section(d):
    rows, rest = [], []
    for q in P.products(d):
        m = q.get("must_show")
        if q["call"] == "stop":
            x = q.get("exit") or {}
            if not m and x.get("by"):
                earns = (P.revenue(q) or {}).get("value")   # without customers there is nobody to move
                m = {"measure": "Closed, with every customer moved or released" if earns else "Closed, with every step of the exit done", "by": x["by"],
                     "if_not": "Go back over the exit plan and agree a new date"}
        if not m and q["call"] != "hold":
            continue   # only in a rough version, where it is listed as open
        if not m:
            rest.append(q["name"])
            continue
        cause = f'<span class="cause">To fix: {e(q["cause"])}</span>' if q["call"] == "fix" and q.get("cause") else ""
        needs = f'<span class="cause">Needs first: {e(m["needs"])}</span>' if m.get("needs") else ""
        rows.append(f'<tr><th scope="row">{e(q["name"])}{cause}</th><td data-label="What it has to show">{e(m["measure"])}{needs}</td>'
                    f'<td data-label="By">{e(fmt_date(m["by"]))}</td><td data-label="If it does not">{e(m["if_not"])}</td></tr>')
    if not rows:
        return ""
    body = ('<div class="tablewrap"><table class="commit"><thead><tr><th scope="col">Product</th><th scope="col">What it has to show</th>'
            f'<th scope="col">By</th><th scope="col">If it does not</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    if rest:
        names = rest[0] if len(rest) == 1 else ", ".join(rest[:-1]) + " and " + rest[-1]
        when = f" ({d['next_review']})" if d.get("next_review") else ""
        body += f'<p class="kicker">{e(names)} {"is" if len(rest) == 1 else "are"} reviewed at the next portfolio review{e(when)}.</p>'
    return section("What each product has to show", body, "commit", "Agreed now, so the next review starts from facts.")


def exit_section(d, idx, t_):
    stops = [q for q in P.products(d) if q["call"] == "stop" and q.get("exit")]
    if not stops:
        return ""
    blocks = []
    for q in stops:
        x = q["exit"]
        cells = "".join(f"<div><dt>{lab}</dt><dd>{t_(x[k])}</dd></div>" for k, lab in EXIT_LABEL if x.get(k))
        if x.get("by"):
            cells += f'<div><dt>Closed by</dt><dd>{e(fmt_date(x["by"]))}</dd></div>'
        name = f"<h3>{e(q['name'])}</h3>" if len(stops) > 1 else ""
        src = f'<p class="cite">Evidence {chips(x["evidence"], idx)}</p>' if x.get("evidence") else ""
        blocks.append(f'<div class="exit">{name}<dl class="facts rows">{cells}</dl>{src}</div>')
    title = f"What stopping {stops[0]['name']} takes" if len(stops) == 1 else "What stopping takes"
    return section(title, "".join(blocks), "exit")


def two_rows(note):
    """The footer note as HTML, split near the middle to balance the two-row credit: at a sentence end, else at a comma."""
    ends = [m.start() for m in re.finditer(r"(?<=[.!?])\s+", note)]
    if not ends and len(note) > 60:
        ends = [m.start() for m in re.finditer(r"(?<=,)\s+", note)]
    if not ends:
        return e(note)
    i = min(ends, key=lambda x: abs(x - len(note) / 2))
    return f"{e(note[:i])} <br>{e(note[i:].strip())}"


def short(key):
    """In the document line these never take a second line; long companies, periods and readers can."""
    return ' class="short"' if key in ("Status", "Date", "Version") else ""


def says_today(title):
    """The option's own title already says it is today's split, so the label would repeat it."""
    return bool(re.search(r"\b(today|this year|current)('s)? (split|plan)\b", title.lower().replace("’", "'")))


def options_section(d, t_):
    if not d.get("options"):
        return ""
    items = []
    for i, o in enumerate(d["options"]):
        k = opt_key(i)
        tags = ('<span class="tag">Recommended</span>' if o.get("chosen") else "") + \
               ('<span class="tag">Today\'s split</span>' if o.get("last_year") and not says_today(o["option"]) else "")
        items.append(f'<li id="opt-{k.lower()}" class="{"chosen" if o.get("chosen") else ""}"><span class="opt-key" aria-label="Option {k}">{k}</span>'
                     f'<div class="opt-body"><div class="alt-h"><strong>{e(o["option"])}</strong>{tags}</div><p>{t_(o["why"])}</p></div></li>')
    return section("Options considered", f'<ol class="alts">{"".join(items)}</ol>', "options")


def appendix(d, for_print):
    rows = []
    for ev in d.get("evidence") or []:
        src = e(ev["source"])
        if str(ev.get("url") or "").startswith(("https://", "http://")):
            src = f'<a href="{e(ev["url"])}">{src}</a>'
        rows.append(f'<tr id="ev-{e(ev["id"])}"><td class="eid">{e(ev["id"])}</td><td>{e(ev["claim"])}</td>'
                    f'<td class="src">{src}</td><td class="str">{meter(ev["strength"])}</td></tr>')
    asm = d.get("assumptions") or []
    srcs = d.get("sources") or []
    if not rows and not asm and not srcs:
        return ""
    body = ""
    if rows:
        body += ('<div class="tablewrap"><table class="evidence"><thead><tr><th scope="col">#</th><th scope="col">What we know</th>'
                 f'<th scope="col">Source</th><th scope="col">Strength</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    if asm:
        body += "<div class='ap-block'><h3>Assumptions</h3><ul class='plain'>" + "".join(
            f"<li>{e(text_or_item(a)[0])}{' <span class=who>(' + e(a['by']) + ')</span>' if isinstance(a, dict) and a.get('by') else ''}</li>"
            for a in asm) + "</ul></div>"
    if srcs:
        items = []
        for x in srcs:
            bits = [str(b) for b in (x.get("used_for"), f"as of {fmt_date(x['as_of'])}" if x.get("as_of") else "") if b]
            items.append(f"<li>{e(x['name'])}{' <span class=who>(' + e(', '.join(bits)) + ')</span>' if bits else ''}</li>")
        body += "<div class='ap-block'><h3>What this is based on</h3><ul class='plain'>" + "".join(items) + "</ul></div>"
    what = f"{len(rows)} evidence item{'s' if len(rows) != 1 else ''}" + (f", {len(asm)} assumption{'s' if len(asm) != 1 else ''}" if asm else "") + (
        f", {len(srcs)} source{'s' if len(srcs) != 1 else ''}" if srcs else "")
    return (f'<div class="part part-appendix"><p class="part-h">Appendix</p><section id="evidence" class="appendix"><details{" open" if for_print else ""}>'
            f'<summary><h2>Evidence</h2><span class="sum-note">{e(what)}. <span class="open-word"></span></span></summary>'
            '<p class="kicker">Strength: assumption (no source), opinion, anecdote (a few cases), data (measured at scale), tested (prototype, beta or experiment).</p>'
            f'{body}</details></section></div>')


SCRIPT = """<script>
// Inside another page, such as an artifact in the Claude app, the print dialog is blocked: don't show a button that does nothing.
if (window.self !== window.top) document.documentElement.classList.add("framed");
// Links to an evidence item open the folded appendix first.
document.addEventListener("click", function (ev) {
  var a = ev.target.closest && ev.target.closest('a[href^="#ev-"], a[href="#evidence"]');
  var det = a && document.querySelector("#evidence details");
  if (det && !det.open) det.open = true;
});
window.addEventListener("beforeprint", function () {
  document.querySelectorAll("details").forEach(function (det) { det.open = true; });
});
</script>"""


def grid_class(*cards):
    """Side by side in the PDF, unless a card is so long that it would not fit on one page."""
    longest = max((len(re.sub(r"<[^>]+>", "", c)) for c in cards), default=0)
    return "grid2 stack" if longest > 1500 else "grid2"


def render(d, theme, for_print=False, version=None, verdict_colours=None):
    """verdict_colours: "semantic" keeps the fixed colours of calls and evidence (green, blue, amber, red) on a branded page.
    Otherwise a branded page uses only the brand's own shades and accent."""
    idx, u = P.evidence_index(d), unit_of(d)
    keys = {opt_key(i) for i in range(len(d.get("options") or []))}

    def t_(x):
        return link_opts(e(x), keys)

    logo = T.brand_mark(theme)
    label, sub = headline(d, u)
    doc = [("Company", None if theme.get("company") else d.get("company")), ("Period", d["period"]), ("Status", d.get("status", "draft").capitalize()),
           ("Date", fmt_date(d["date"])), ("Version", version), ("For", READERS[d.get("readers", "leadership")])]
    docline = "".join(f"<div{short(k)}><dt>{k}</dt><dd>{e(v)}</dd></div>" for k, v in doc if v)
    chosen = next((opt_key(i) for i, o in enumerate(d.get("options") or []) if o.get("chosen")), None)
    people = [("Recommended", f'<a class="optref" href="#opt-{chosen.lower()}">Option {chosen}</a>' if chosen else ""),
              ("Decider", e(d.get("decider") or "")), ("Prepared by", e(d.get("prepared_by") or "")),
              ("Checked by", e(d.get("checked_by") or "")),
              ("Decide by", e(fmt_date(d["decide_by"])) if d.get("decide_by") else "")]
    people = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in people if v)
    reasons = ""
    for r in d.get("reasons") or []:
        txt, ev = text_or_item(r)
        reasons += f"<li><span>{t_(txt)}</span>{chips(ev, idx) if ev else ''}{opinion_note(d, ev)}</li>"
    flips = "".join(f'<li><strong>{t_(f["fact"])}</strong><span class="flip-to">Would change: {t_(f["would_change"])}</span>'
                    f'<span class="how">How we find out: {t_(f["how_to_find"])}</span></li>' for f in d.get("flip_facts") or [])
    cards = [f'<div class="card"><h2 class="label">Why</h2><ol class="reasons">{reasons}</ol></div>'] if reasons else []
    if flips:
        cards.append(f'<div class="card flip"><h2 class="label">What would change our mind</h2><ul>{flips}</ul></div>')
    warns = "".join(f'<div class="warn" role="note"><b>{"First version" if w == P.ROUGH_NOTE else "Warning"}</b><p>{e(w)}</p></div>' for w in list(d.get("warnings") or []) + P.auto_warnings(d))
    top = f"""
<header class="top">
  <div class="brandline">{logo}{'<p class="madeup">Example page: all numbers are made up</p>' if d.get("made_up") else ""}<button type="button" class="pdf-btn" onclick="window.print()" title="Opens the print dialog: choose Save as PDF">Save as PDF</button></div>
  <dl class="docline">{docline}</dl>
  <h1>{e(d["question"])}</h1>
</header>
<div class="verdict v-move{' in-brand' if theme.get('brand') else ''}">
  <div class="v-badge"><span class="v-label">{e(label)}</span><span class="v-sub">{e(sub)}</span></div>
  <div class="v-body"><p class="v-summary">{t_(d["summary"])}</p>
    <div class="v-foot">{confidence(d["confidence"])}<dl class="people">{people}</dl></div></div>
</div>
{summary_strip(d)}
{swap_strip(d)}
{conflicts_box(d)}
{warns}
{f'<div class="{grid_class(*cards)}">' + "".join(cards) + "</div>" if cards else ""}"""
    gaps = all_gaps(d)
    parts = [top, split_section(d, u, idx, t_, for_print), share_section(d, u), commit_section(d), exit_section(d, idx, t_),
             options_section(d, t_),
             section("What we don't know yet", "<ul class='plain'>" + "".join(f"<li>{e(g)}</li>" for g in gaps) + "</ul>", "gaps") if gaps else "",
             appendix(d, for_print)]
    body_class = f' class="brand{"" if verdict_colours == "semantic" else " own-marks"}"' if theme.get("brand") else ""
    note = d.get("footnote") or "Every product answers the same five questions. Evidence strength follows Itamar Gilad's confidence meter."
    footer = f'<footer><p>{two_rows(note)}</p><p class="made">Made with fund-or-not<br>by Damjan Gataric</p></footer>'

    css = ""
    for name in ("page.css", "portfolio.css"):
        with open(os.path.join(ASSETS, name), encoding="utf-8") as fh:
            css += fh.read() + "\n"
    vars_css = ":root{" + "".join(f"--{k}:{val};" for k, val in theme["vars"].items()) + "}"
    font_links = ""
    if theme.get("font_links"):
        font_links = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
                      '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                      + "".join(f'<link rel="stylesheet" href="{e(x)}">\n' for x in theme["font_links"]))
    return f"""<!DOCTYPE html>
<html lang="{e(d.get('lang', 'en'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="fund-or-not">
<meta name="description" content="{e(label)}, {e(sub)}: {e(d['summary'])}">
<title>{e(d['title'])}: product portfolio</title>
{font_links}<style>{T.font_faces(theme)}
{vars_css}
{css}</style>
</head>
<body{body_class}>
<main class="page">
{"".join(parts)}
{footer}
</main>
{SCRIPT}
</body>
</html>
"""


def brand_offer(folder=None):
    """What to ask about the look when nobody has chosen one yet, with the brand packs installed next to this skill."""
    packs = []
    for path in T.find_brand_packs([folder or os.path.dirname(os.path.dirname(ASSETS))]):
        try:
            with open(os.path.join(path, "brand.json"), encoding="utf-8") as fh:
                name = (json.load(fh).get("brand") or {}).get("name")
        except (OSError, ValueError, AttributeError):
            continue
        packs.append(f"{name or os.path.basename(path)} ({path})")
    found = f"Installed brand packs: {'; '.join(packs)}." if packs else \
        "No brand pack found next to this skill: check the skills in this session, or let the user upload one."
    return ("this page is in the default look and nobody has chosen a style. In the message that shows it, ask \"Want another look?\" "
            f"as a clickable choice (references/brands.md). {found} "
            "Offer the Alpine look with their initials too (--look alpine). If they keep the default look, render with --default-look from then on")


def reply_note(d):
    """What the message that shows a rough page has to say, so the chat doesn't stop at the page."""
    parts = ["give the page and its PDF"]
    odd = [f"{c['what']}: {c['used']}, not {c['other']}" for c in P.dicts(d.get("conflicts"))]
    if odd:
        parts.append("say which numbers disagree (" + "; ".join(odd) + ")")
    if open_note(d) and d.get("open_questions") != "later":
        parts.append("end with what the open questions note says")
    else:
        parts.append("end with one clickable question: accept, challenge a call, or add context")
    return "in the message that shows this page, " + ", ".join(parts)


def open_note(d):
    """What to offer about the open questions in the message that shows the page, or None when there is nothing to offer."""
    answer = d.get("open_questions")
    if d.get("status") == "final" or answer in ("no", "done"):
        return None
    gaps, facts = all_gaps(d), [f["fact"] for f in P.dicts(d.get("flip_facts")) if f.get("fact")]
    if not gaps and not facts:
        return None
    listed = "Could change the split: " + ("; ".join(facts) or "none listed") + ". Open questions on the page: " + ("; ".join(gaps) or "none")
    if len(gaps) + len(facts) == 1:
        return f"one thing is still open. Ask it straight away, unless only a test can answer it. {listed}"
    counts = [f"{len(gaps)} open question{'s' if len(gaps) != 1 else ''}"] if gaps else []
    if facts:
        counts.append(f"{len(facts)} fact{'s' if len(facts) != 1 else ''} that could change the split")
    when = ("the user said \"Ask me later\". Offer once more before the page is final, or now if they just came back to it"
            if answer == "later" else "offer this in the message that shows the page")
    return (f"{when}, as a clickable choice: \"Go through what's still open? {', and '.join(counts)}.\" "
            f"Yes, one at a time / Ask me later / No (references/asking.md). {listed}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("portfolio")
    ap.add_argument("-o", "--out", help="a folder for the versioned files, or an exact file name (then without a version)")
    ap.add_argument("--brand", help="a brand-system pack: its folder (brand.json with css/brand.css or tokens.json) or a .zip of it")
    ap.add_argument("--style", help="JSON file with a style given on the spot")
    ap.add_argument("--look", choices=["alpine"], help="alpine: the look of the demo pages, with the company's initials in place of a logo. "
                                                       "The name comes from `company` in the JSON file")
    ap.add_argument("--initials", metavar="XY", help="with --look alpine: other letters than the ones the script picks (up to 3; \"\" for none)")
    ap.add_argument("--default-look", action="store_true", help="the user chose the default look: don't point out the brand question again")
    ap.add_argument("--verdict-colours", choices=["brand", "semantic"],
                    help="labels on a branded page: the brand's own shades (default) or green, blue, amber and red")
    ap.add_argument("--pdf", nargs="?", const="", metavar="FILE",
                    help="where to save the A4 PDF. Versioned pages always get one next to them; with an exact -o file name, only when asked")
    ap.add_argument("--no-pdf", action="store_true", help="leave the PDF out")
    ap.add_argument("--check", action="store_true", help="only check portfolio.json")
    a = ap.parse_args(argv)
    if sum(map(bool, (a.brand, a.style, a.look, a.default_look))) > 1:
        ap.error("choose one look: --brand, --style, --default-look or --look")

    d = P.load(a.portfolio)
    problems = P.check(d)
    if problems:
        print("portfolio.json has problems; fix them before rendering:", file=sys.stderr)
        for p in problems:
            print("-", p, file=sys.stderr)
        return 1
    if a.check:
        print("OK")
        return 0
    style = None
    if a.style:
        with open(a.style, encoding="utf-8") as fh:
            style = json.load(fh)
    th = T.resolve(brand=a.brand, style=style, base_dir=os.path.dirname(os.path.abspath(a.style)) if a.style else ".",
                   look=a.look, company=d.get("company"), letters=a.initials)
    version = None
    if a.out and a.out.endswith(("/", os.sep)):
        os.makedirs(a.out, exist_ok=True)
    if a.out and not os.path.isdir(a.out):
        out = a.out
    else:
        folder = a.out or os.path.dirname(os.path.abspath(a.portfolio))
        stem = f"{V.slug(d['title'])}-portfolio"
        before = V.number(d)
        d[V.KEY] = V.next_version(d, render(d, th, verdict_colours=a.verdict_colours), folder, stem)
        version = V.number(d)
        out = os.path.join(folder, f"{stem}-v{version}.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(render(d, th, version=version, verdict_colours=a.verdict_colours))
    print(f"Wrote {out} (theme: {th['name']})")
    if version:
        saved = os.path.splitext(out)[0] + ".json"
        V.write_json(saved, d)
        print(f"Wrote {saved} (the saved state behind this page)")
        if version == before:
            print(f"  version note: nothing changed since v{version}, so the number stays")
        if not V.is_versioned(a.portfolio):
            V.write_json(a.portfolio, d)   # the working file remembers the number
        elif os.path.abspath(saved) != os.path.abspath(a.portfolio):
            print(f"  version note: {os.path.basename(a.portfolio)} is left as it was; continue in {os.path.basename(saved)}")
    for n in th["notes"]:
        print("  theme note:", n)
    if a.look and not d.get("company"):
        print("  theme note: no company name, so the page has no initials. Ask for the name and save it as `company`")
    for q in P.products(d):
        missing = P.unanswered(q)
        if missing:
            print(f"  open question note: {q['name']} has no answer yet for: {', '.join(QUESTION[m] for m in missing)}")
    for n in P.target_notes(d):
        print(f"target note: {n}")
    for n in P.evidence_notes(d):
        print("  evidence note:", n)
    for n in P.sharing_flags(d):
        print("  sharing note:", n)
    for n in W.report(d):
        print("  writing note:", n)
    if d.get("status") == "rough":
        print("  reply note:", reply_note(d))
    if open_note(d):
        print("  open questions note:", open_note(d))
    if not (a.brand or a.style or a.look or a.default_look):
        print("  brand question:", brand_offer())
    if not a.no_pdf and (a.pdf is not None or version):
        pdf = a.pdf or os.path.splitext(out)[0] + ".pdf"
        tmp = os.path.splitext(out)[0] + ".print.html"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(render(d, th, for_print=True, version=version, verdict_colours=a.verdict_colours))
        try:
            err = save_pdf(tmp, pdf)
        finally:
            os.remove(tmp)
        print(f"Wrote {pdf}" if not err else f"  pdf note: {err}. Use the downloaded file for that: a preview or an artifact can't print")
    return 0


if __name__ == "__main__":
    sys.exit(main())
