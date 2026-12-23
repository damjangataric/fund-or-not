# Writing the page

The reader wasn't in the conversation. They should get the split in 30 seconds and be able to check any part of it.

## Fields
- `title`: short, used in the file name ("Vertigoat next year"). `question`: under 15 words ("Where should our 60 product people work next year?").
- `summary`: two sentences. What gets more, what gets fixed or stopped, what is kept back. The big number next to it ("Move 11 people") is worked out by the script.
- `goals`: up to three lines on what this split is for.
- `reasons`: three or four, strongest first, each with a number and evidence ids. The case **against** the split has to show somewhere: in a risk, an option or an open question.
- `products[].why`: one sentence that makes sense without opening the row. `risk`: what goes wrong if this call is wrong.
- `products[].revenue`: `value`, `growth`, and `after_costs` when known. Use 0 for a bet with no revenue yet. Leave `revenue` out when nobody knows it: the page then lists it as open and drops the comparison of people and revenue, because shares of a partial total mislead.
- `must_show.measure`: today's value and the target ("Shops leaving in a year fall from 17% to 10%").
- `held_back`: `amount`, `until`, `why` as a full sentence.
- `decider`, `prepared_by`, `checked_by`: roles, not names, unless the user wants names. Skipped: leave out and add to `skipped`.
- `sources`: `name`, `kind`, `as_of`, `used_for`. Describe the file ("Finance: revenue by product"), don't paste a path.
- Options are lettered in order, the recommended one first. Write "option B" anywhere and it becomes a link.

## Status
- `rough`: a first version. Missing parts are listed on the page, and a note says not to decide on it. Wrong totals are still refused.
- `draft`: complete enough to discuss. `final`: only when the user says so.

## Writing
- Plain words and full sentences. "Close it" beats "sunset"; "fewer people" beats "optimise capacity".
- Numbers as digits with unit and date. Check every ratio you write against the numbers in the split.
- Facts, not praise: "8% cancel a year, the lowest we have", not "a robust core product".
- No em dashes, no "not X but Y", no groups of three adjectives, one hedge per claim at most.
- Write about products, never about the people in them. "Connect loses shops", not "the Connect team underperforms".
- The user's language and product names. Set `lang` if it isn't English.
- If the unslop skill is installed, run it over the text fields before the final page. Keep every number, name and source.
