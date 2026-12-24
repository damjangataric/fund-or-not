# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/): patch releases are fixes only.

## [0.5.0] - 2026-12-24

### Changed
- **It uses the writing skill you have.** If you have a skill that edits text so it doesn't sound machine-written, the page's texts go through it first, whatever it is called. It is found by what it does, so a skill with a similar name that restyles screens is left out. Claude says which one it used. Without one, everything works as before.
- **The whole summary is on page 1 of the PDF.** The two cards under the call print side by side. With very long texts, they move to page 2 together. No box is cut in half between two pages, also with long texts, and a title stays with what follows it.
- **What stopping a product takes reads as a list of rows**, with the label on the left and the answer on the right.
- **On phones, the yearly revenue in each row has its label.**
- **An example says so.** The example pages say "all numbers are made up" next to the logo. Set `made_up` for your own test page to get the same label.
- **More white space in the two boxes with the reasons and what would change the call**, at the sides and between the rows.
- **The proposed split is easier to read in the PDF.** The answers for each product are one list, question on the left and answer on the right, instead of three small columns.
- "What each product has to show" has more space between its columns.

## [0.4.0] - 2026-12-24

### Added
- **A writing check on every page.** A script looks through the page's texts for wording that reads as machine-written: stock phrases, vague praise, "not only X but Y", em dashes, leftovers of the chat and unfilled placeholders. Claude gets the place and the reason, rewrites it, and keeps your numbers, names, sources and quotes. It works without the unslop skill, which still runs first if you have it. The phrase lists are English; leftovers and placeholders are found in every language.

### Changed
- The background around the page is a step deeper, so the page and its appendix stand out from it. The PDF still prints on white.

## [0.3.0] - 2026-12-24

### Added
- **It offers to go through the open questions with you.** When a page still has something open, you get three buttons: yes, ask me later, or no. Yes asks one question at a time, starting with the ones that could change the split, with likely answers to tap, and then updates the page. "Don't know yet" and "Stop here" always work. After "ask me later" it offers again before you finish, or when you come back to the page; after "no" it doesn't.

## [0.2.0] - 2026-12-24

### Added
- **The Alpine look.** Like the demo pages? Your own page can have the same colours, font and layout, with your company's name and its initials in a square where a logo would be. Blue Lantern becomes BL, Paperkite becomes P, ECS stays ECS, and you can choose other letters. Without a company name the page has no initials. Say "Use the Alpine look" in your Claude instructions to make it your default.

### Changed
- The two revenue numbers on page 1, what the split gives up and what it may bring in, are much larger.

## [0.1.0] - 2026-12-23

First version.

### Added
- Four calls for every product or big bet: fund, hold, fix and stop. Each has to include something: what it must show and by when, the one cause to fix, or the full exit plan.
- A total that must balance. The checker refuses a split that hands out more or less than there is; people or money can be held back on purpose, with a date and a reason.
- The same five questions for every product. Unanswered ones show as "Not known yet".
- Evidence strength from 0 (assumption) to 4 (tested), with warnings when money or people follow an opinion, when a stop rests on weak evidence, when a deep cut hits something another product needs, and when nothing moves.
- `intake.py` reads the files people already have: Excel, CSV and Markdown tables with any column names, saved decisions from build-or-not and ship-ai-or-not, and the last portfolio. It reports totals that don't add up, files that disagree and numbers that can be read two ways.
- Guidance for searching documents, slides, email, Jira, Confluence, feedback and research, read only.
- A rough first version from three facts: the products, what each has today, and the total. Missing parts are listed on the page.
- Decisions made beforehand stay visible with who made them and why.
- A shareable page and PDF, versioned file names, brand packs, and a stricter sharing check for job and customer information.
- Samples for Vertigoat, the made-up company the skills share: next year's split, which builds on its earlier build-or-not decisions, and a rough first version for one team's bets.
- Page 1 puts the revenue the split gives up next to what it may bring in, and shows numbers on which two sources disagree.
- Only evidence on use, growth or tests supports a call. Solid data about something else, such as a contract's value, no longer hides the warning.
- Targets that need more people than the page has are pointed out, and a target can say what it needs first.
- A product that stops but keeps people for a while says until when.
- What each team asked for shows next to what it gets, with the sum against the total. Reasons that rest on something unconfirmed say so, and a test with made-up numbers says it on page 1.
- The first quick page comes without a question about style, and comes with the numbers that didn't add up, the next question, and whether you want it in your brand.
- Every page comes with its PDF, the first one included. The Save as PDF button hides where printing is blocked, such as in an artifact.
- Pages in a brand's colours keep a 60-30-10 balance: a light page, then the primary colour and a pale shade of it, then the accent. The PDF stays white. Fund, Hold, Fix, Stop and the evidence labels use the brand's own shades and accent; `--verdict-colours semantic` keeps green, blue, amber and red.
