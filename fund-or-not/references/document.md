# Writing the page

The reader wasn't in the conversation. They should get the split in 30 seconds and be able to check any part of it.

## Fields
- `title`: short, used in the file name ("Vertigoat next year"). `question`: under 15 words ("Where should our 60 product people work next year?").
- `summary`: two sentences. What gets more, what gets fixed or stopped, what is kept back. The big number next to it ("Move 11 people") is worked out by the script.
- `goals`: up to three lines on what this split is for.
- `reasons`: three or four, strongest first, each with a number and evidence ids. The case **against** the split has to show somewhere: in a risk, an option or an open question.
- `products[].why`: one sentence that makes sense without opening the row. `risk`: what goes wrong if this call is wrong.
- `products[].revenue`: `value`, `growth`, and `after_costs` when known. Use 0 for a bet with no revenue yet. Leave `revenue` out when nobody knows it: the page then lists it as open and drops the comparison of people and revenue, because shares of a partial total mislead.
- `products[].asked`: what the team asked for, when the user gives it. The row shows it, and page 1 shows the sum next to the total once every product has one.
- `made_up`: true when the user says the numbers are a test or an example. Page 1 then says so.
- `products[].may_add` (Fund only): the revenue the extra people may bring in, as `value` in the revenue unit and `basis` in a few words ("85 waiting companies at today's €4,800 each"). When something with revenue is closed, page 1 shows both sums side by side, and warns when the split gives up more than it may bring. Nobody has an estimate: leave it out, and the page says so.
- `conflicts`: numbers on which two sources disagree and nobody could settle it: `what`, `used` (this page's number and its source), `other` (the same for the other), `effect` (what changes if the other is right). They show on page 1 and count as open questions, so don't repeat them in `gaps`.
- `must_show` on a Stop is optional: without it the page asks for a finished exit. Give one when something else has to be proven first, such as a client confirming in writing that it can wait.
- `must_show.measure`: today's value and the target ("Shops leaving in a year fall from 17% to 10%"). It has to be **reachable by that date** with the people, customers and answers the page already counts: with 150 users, a test with 500 people isn't. Choose a smaller target, or say in `must_show.needs` what is missing ("350 testers from outside, whom we don't have yet"). A test too small to show a difference proves nothing either: then measure something else, such as whether people come back.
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
- Something nobody has confirmed reads as unconfirmed everywhere, also in `summary`, `reasons` and `why`: "Sales expects the customer can wait", not "the customer can wait". The user's own answer about someone else is an opinion (1) until that person confirms it. The page marks reasons that cite such evidence.
- Facts, not praise: "8% cancel a year, the lowest we have", not "a robust core product".
- No em dashes, no "not X but Y", no groups of three adjectives, one hedge per claim at most.
- Write about products, never about the people in them. "Connect loses shops", not "the Connect team underperforms".
- The user's language and product names. Set `lang` if it isn't English.
- **First, the user's own writing skill, if there is one.** Look through the skills available in this session for one that edits finished text so it doesn't read as machine-written. People have different ones, under different names.
  - **Go by the description, not the name.** Two skills can share a name: one called unslop edits prose, another one restyles screens. Leave out skills that change a design or a page's code, write new content, translate or optimise for search.
  - Use **one**. If the user named one, or their instructions do, take that. Otherwise take the closest fit, without asking.
  - Give it only the text fields of `portfolio.json`, to edit and not to rewrite from scratch. Never give it the finished page. Leave out quotes, names, sources and anything locked or agreed.
  - Compare before and after: every number, name, source and quote is the same, and so is the strength of each claim. Undo what isn't.
  - Say in one line which skill you used. None there: go on without a word about it, and don't suggest installing one.
- **Then run the check, always:** `python scripts/wording.py portfolio.json`, before the final render and after the writing skill. It lists stock phrases, em dashes, leftovers of the chat and unfilled placeholders, with the field and what to do instead. It changes nothing and doesn't judge the rest of the writing.
  - Rewrite each place yourself, then run it again. Keep every number, name, source and quote, and the strength of the claim: "could" stays "could".
  - The user's own words or the right term for the subject ("robust" in statistics): leave it. Don't twist a good sentence to silence the check.
  - The phrase lists are English. In another language, follow the rules above by hand.
