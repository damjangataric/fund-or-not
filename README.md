# fund-or-not

[![CI](https://github.com/damjangataric/fund-or-not/actions/workflows/ci.yml/badge.svg)](https://github.com/damjangataric/fund-or-not/actions/workflows/ci.yml)

**A Claude skill that helps product leaders decide where people or money should go across their products, and what to stop.**

[![The top of a sample page in Vertigoat's night blue and orange: "Move 11 people", four calls, the reasons and what would change our mind](docs/images/portfolio-sample.png)](https://damjangataric.github.io/fund-or-not/)

*A sample for Vertigoat, a made-up company that gets parcels to places vans give up on, in Vertigoat's own brand. [Open the full sample page](https://damjangataric.github.io/fund-or-not/), [a rough first version](https://damjangataric.github.io/fund-or-not/first-version.html), or [the same page in the default look](https://damjangataric.github.io/fund-or-not/default-look.html), which is what you get without a brand pack.*

Created by [Damjan Gataric](https://github.com/damjangataric). For CPOs, heads of product, and CEOs who do that job.

---

## Why

Next year's split usually looks like last year's. Weak products stay because stopping them is awkward, and the strongest one gets whatever is left. The facts sit in five different places, and the loudest voice fills the gaps.

fund-or-not gives every product the same five questions and one of four calls:

| Call | Means | Has to include |
|---|---|---|
| **Fund** | More than today | What it has to show, and by when |
| **Hold** | The same or less, kept healthy | Evidence that it is stable |
| **Fix** | Limited time to solve one problem | One cause, one measure, one date |
| **Stop** | Close it | A full exit: customers, contracts, revenue, people, first step |

## What it does
- **Starts from what you have.** A headcount sheet, a half-finished list, slides, a research report, customer feedback, email, Jira or Confluence. It matches the numbers by product and tells you where they disagree.
- **Makes the total balance.** It refuses a split that hands out more people or money than you have.
- **Rates the evidence.** The page warns when a product is funded on an opinion, whoever holds it.
- **Argues with the draft.** What is kept out of habit? Which small product does a big one depend on?
- **Shows a page early.** Three facts are enough for a rough version: your products, the people on each, and the total.
- **Goes through the open questions with you.** It offers after the first page: yes, ask me later, or no. Yes means one question at a time, with likely answers to tap, and then an updated page.
- **Ends in a page you can share**, with the split, the reasons, the options, what each product has to show and what is still unknown. It prints to PDF and can use your brand, or the [Alpine look](https://damjangataric.github.io/fund-or-not/alpine-look.html) from the demos with your company's initials on top.

## Install

**Claude apps:** download `fund-or-not.skill` from the [latest release](https://github.com/damjangataric/fund-or-not/releases/latest) and upload it as a skill in your Claude settings.

**Claude Code:**
```bash
claude plugin marketplace add damjangataric/fund-or-not
claude plugin install fund-or-not@fund-or-not
```
Requirements: Python 3.8+ (Claude's code environment has it). Standard library only.

## Use

- *"Here's our headcount sheet and revenue by product. Where should our 60 people work next year?"*
- *"I started this list last week. Help me finish it."*
- *"I need five people for the new app. Where can they come from?"*
- *"Which of our products should we stop, and what would that take?"*
- *"Here's last year's portfolio file. What did each product promise, and did it happen?"*

You get `<title>-portfolio-v1.html`, a PDF, and a `.json` with the saved state. The number goes up when something changes.

## Works with other skills, needs none

| Skill | Together |
|---|---|
| [build-or-not](https://github.com/damjangataric/build-or-not) | Its decisions come in as evidence. A big bet can go out for its own decision |
| [ship-ai-or-not](https://github.com/damjangataric/ship-ai-or-not) | Whether an AI bet is good enough to launch |
| [brand-system](https://github.com/damjangataric/brand-system) | Your colours, fonts and logo on the page |

**Optional: a writing skill.** If you have a skill that edits text so it doesn't sound machine-written, the page's texts go through it first, whatever it is called. One example is [unslop](https://github.com/jlwin/unslop_ai) by Jean-Luc Winkler (MIT, English and German).

## Honest limits
- **Not compared yet.** So far it was tried by hand in real chats with made-up data. The [test cases](fund-or-not/evals) are written but haven't been run with and without the skill. See [RESULTS.md](fund-or-not/evals/RESULTS.md).
- **People aren't interchangeable.** The page can move eight people on paper. Whether their skills fit is your call.
- **It reads, it doesn't write.** Nothing is changed in Jira, Confluence, email or anywhere else.
- **It isn't a finance model** and doesn't plan layoffs.
- **The page's labels are in English.** The text can be in any language.

## Credits
Evidence strength after Itamar Gilad's confidence meter. The habit of making last year's split defend itself draws on McKinsey's work on moving resources between businesses, and the exit rules on its articles about stopping projects. None of their text is reproduced.

Page design shared with build-or-not and polished with the floor rules of [Hallmark](https://github.com/Nutlope/hallmark) (MIT). Default fonts: [Piazzolla](https://github.com/huertatipografica/piazzolla) and [IBM Plex Sans](https://github.com/IBM/plex), plus [Archivo](https://github.com/Omnibus-Type/Archivo) by Omnibus-Type in the Alpine look, all under the SIL Open Font License 1.1.

## Licence
MIT. See [LICENSE](LICENSE). If you build on it, a credit is appreciated: see [CITATION.cff](CITATION.cff).
