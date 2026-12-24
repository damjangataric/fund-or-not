# Asking the user: clickable choices first

Choosing is faster than typing. Whenever the skill offers a choice, show it as **clickable options** if this session has a tool for that, and fall back to typed options only when it doesn't.

## Which tool
Check the tools available in this session. Don't name the tool to the user; just ask.
- **Claude apps (web, desktop, mobile):** the interactive-options tool (often named `ask_user_input`). It shows single-choice, multi-choice or ranking questions as tappable options at the bottom of the chat, and the user can still type instead.
- **Claude Code and the Agent SDK:** `AskUserQuestion`. 1-4 questions per call, 2-4 options each, a header of up to 12 characters, `multiSelect` for several picks. An "Other" choice for free text is added automatically.
- **Neither available:** write the options in the message as a short lettered list (A, B, C) with the recommended one first, and say the user can reply with a letter.

## How to ask
- **Keep the step label.** Put the progress in the question or header ("Start", "Judge", "Balance"), so the numbered steps still read in order.
- **2-4 options.** Put the recommended option first and mark it "(recommended)", with a few words on why. Each option gets a one-line description of what happens if chosen.
- **Best guess as an option.** When you can guess the answer (the period, the total, the decider), offer the guess as the first option and "Someone else" or "Skip" as others.
- **Leave room to type.** Every card lets the user answer in their own words; never force a choice that doesn't fit.
- **Batch small questions.** Up to three related questions on one card (period, total and decider), not one card per turn.
- **Open questions stay open.** "Why do shops leave Connect?", "What did the pilot show?" and other facts are asked as plain questions, not squeezed into options.
- **Never make the choice for the user** by preselecting it in text after the card. Wait for the answer.

## Where the skill offers choices
| Step | Question | Options |
|---|---|---|
| Start | What do you have already? | Upload files · Look in <the connected tools> · Start from a list in chat |
| Start | Period, total and decider, on one card | Your guess for each · Type another |
| Start | Count in | People (recommended) · Money · Shares of effort |
| Start | Anything already decided? | Nothing · Yes (then ask what, by whom and why) |
| Gather | Two files disagree | The first number · The second number · Leave open |
| Gather | Search email or chat | Yes, for these words · No |
| Judge | The table of calls | Looks right · Change some (type which) |
| Balance | Spare people or money | Hold back until a date · Give to <the strongest product> |
| Balance | Too much handed out | Take it from <the two weakest cases> · Fund in steps |
| Review | After each page | Accept · Challenge a call · Add context |
| Review | After the first page: the gap that could change the split most | Your best guess · The other answer · Don't know yet |
| Review | Same card, after a first page in the default look: want another one? | <Brand> · The Alpine look, with your initials · Keep the default look (`brands.md`) |
| Finish | Who reads it | Leadership team (recommended) · Board · Whole company |
| Finish | Sharing check, per item | Keep · Use the rewrite · Remove (several items on one card) |
| Finish | Style | See `brands.md`. Only if it isn't settled yet |
| Finish | Next step | The one that fits best · Something else · Done |
