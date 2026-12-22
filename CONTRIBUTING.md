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
If you change the Larkfield example, copy it to `fund-or-not/assets/example-portfolio.json` too (a test checks they match). If you change the page, render the samples again:
```bash
python fund-or-not/scripts/render.py examples/larkfield-2027/portfolio.json -o docs/index.html
python fund-or-not/scripts/render.py examples/larkfield-2027/portfolio.json --brand fund-or-not/evals/_shared/acme-brand -o docs/brand-pack.html
python fund-or-not/scripts/render.py examples/tideway-bets/portfolio.json -o docs/first-version.html
```

## Test cases
`fund-or-not/evals/` uses the `claude plugin eval` layout. These are real model runs and cost tokens.
