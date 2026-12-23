# Contributing

Thanks for helping.

## Principles
- **The total balances, always.** No status, option or flag may let a page through that hands out more than there is.
- **Evidence first.** Never present an unsourced claim as fact, and never fill in a missing number.
- **Easy to start.** Three facts have to be enough for a first page. New fields are optional or only required for a `draft`.
- **Works alone.** Links to other skills help when they are installed and are never needed.
- **Standard library only** for scripts.
- **Small SKILL.md.** Detail goes in `references/`.

## Before a pull request
```bash
cd tests && python -m unittest
```
If you change the Vertigoat example, copy it to `fund-or-not/assets/example-portfolio.json` too (a test checks they match). If you change the page, render the samples again:
```bash
python fund-or-not/scripts/render.py examples/vertigoat-next-year/portfolio.json -o docs/default-look.html
python fund-or-not/scripts/render.py examples/vertigoat-next-year/portfolio.json --brand path/to/vertigoat-brand -o docs/index.html
python fund-or-not/scripts/render.py examples/track-team-bets/portfolio.json --brand path/to/vertigoat-brand -o docs/first-version.html
```

## Test cases
`fund-or-not/evals/` uses the `claude plugin eval` layout. These are real model runs and cost tokens.
