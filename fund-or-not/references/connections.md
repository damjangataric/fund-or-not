# Working with other skills

fund-or-not works on its own. When one of these is installed, or the user has its files, use it. When it isn't, say nothing about it unless it would clearly help, and never stop because it is missing.

## What comes in
| From | What you get | What to do with it |
|---|---|---|
| **build-or-not** `.json` | A decision about one bet, with evidence | `intake.py` reads it. Ask which product it belongs to, move it from `unplaced_decisions` to that product's `related`, and cite its evidence. Don't decide it again |
| **ship-ai-or-not** `.json` | Whether an AI feature is good enough, or the bar it has to pass | The same. An open bar makes a good `must_show` for an AI bet |
| **Earlier `portfolio.json`** | Last split and what each product promised | Start with the promises: met, missed, or not known. A missed one needs an answer before the product gets more |
| **A brand pack** (`<name>-brand`) | Colours, fonts, logo | `references/brands.md` |
| Research, feedback, metrics, competitor or finance skills | A summary or report | Use it as a source. Rate the evidence behind it, not the summary |
| A PM or OKR tool's scores (RICE, a 2x2) | Somebody's ranking | Input, with its strength. Ask what it was based on |

## What goes out
Offer one, the most useful, after the page is done:
| Situation | Offer |
|---|---|
| A big Fund or a bet that has never had its own decision | **build-or-not** for that one. Give it the product's row, its evidence and the open questions, so the user doesn't repeat anything |
| An AI bet waiting on quality | **ship-ai-or-not**, to agree on the bar or review the results |
| A Stop | A draft of the exit plan or the message to customers, with whichever writing or document skill is there |
| A board or all-hands meeting | Slides from the page, with whichever slide skill is there. Run the sharing check again: the readers changed |
| Dates to follow up | The list from "What each product has to show", ready to paste into a calendar or Jira. Don't create anything there yourself |

If the skill isn't installed, offer to do a short version here, or name it once. build-or-not is at https://github.com/damjangataric/build-or-not; ship-ai-or-not isn't released yet, so don't link to it.

## Which skill is it?
- One feature or product, build it or not: build-or-not.
- Is this AI feature ready for users: ship-ai-or-not.
- Several things competing for the same people or money: this one.
If the user asks for the wrong one, say so in one line and switch.
