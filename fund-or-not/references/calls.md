# The calls, the questions and the evidence

## Which call
| If you see | Lean towards | Check first |
|---|---|---|
| Growth with customers who stay, and a clear use for more people | Fund | Can it really use them now? A dependency can leave new people waiting |
| Steady use and revenue, little new to win | Hold | How small can the team get before quality drops? |
| Worth having, but one clear thing is broken | Fix | Is it one cause, or a list? A list is Hold or Stop |
| Shrinking, little used, weak fit | Stop | What depends on it, and what does it cost to keep? |
| New, promising, few customers yet | Hold as a `bet`, or Fund after a real test | What would the next test have to show? |

- **Fix has an end date.** After it, the product moves to Hold, Fund or Stop. A second Fix for the same cause is a Stop nobody has said out loud.
- **Fund in steps** when the evidence is good but thin: some people now, more when the first measure is met. Keep the rest in `held_back`.
- **Set the measure now, not at the review.** Changing it later is only fair for the next period.
- **Move whole teams where you can**, at the start of a quarter, with notice. Moving single people breaks two teams. People also aren't interchangeable: if skills may not fit, say so in `gaps`.

## The five questions: what a good answer looks like
| Question | Field | Good | Weak |
|---|---|---|---|
| Growing, stable or shrinking? | `trend`, `revenue.growth` or `trend_note` | "+48% in a year" | "Doing well" |
| Do customers use it and stay? | `customers` | "22% opened it in the last 30 days" | "Customers like it" |
| Does it fit where we are going? | `fit` | Names one of the `goals` | "Strategic" |
| What else depends on it? | `needed_by` (ids; `[]` means nothing), `needed_by_note` | "Track borrows its map data" | Left out because nobody asked |
| Would we start it today, with this many people? | `start_today` | "Not at 11 people" | "Yes" for every product |

`start_today` is a judgement. Propose it from the evidence and let the user correct it. When every product gets a "yes", ask it again as: "You have these 60 people and no products yet. Where do they go?"

## Evidence strength
Every fact goes in `evidence[]` with `id`, `claim`, `source`, optional `url`, and `strength`. Simplified from Itamar Gilad's confidence meter.

| | Name | Examples |
|---|---|---|
| 0 | Assumption | A guess, a number nobody sourced. These go in `assumptions`, not in `evidence` |
| 1 | Opinion | What a leader, a salesperson or one loud customer believes. A senior title doesn't raise it |
| 2 | Anecdote | A few interviews, some tickets, a team's estimate |
| 3 | Data | Revenue, usage, retention, a survey at scale, many tickets from many customers |
| 4 | Tested | Pilot, beta or experiment with real customers and a clear result |

| Call | Needs | Otherwise |
|---|---|---|
| Fund | 3 on growth or retention, or a tested bet (4) | The page warns |
| Hold | 3 that it is stable | The page warns |
| Fix | One cause, ideally from customers who left | Fields are required |
| Stop | 3 on use or revenue, plus the exit | The page warns, fields are required |

- Cite what the call really rests on, and say what each item shows in `about`:
  - `use`: people use it, stay, buy more or leave, or how well it did in a test.
  - `other`: anything else, such as the value of one contract, a cost, a date, or how many people ask for something.

  Only `use` counts as support for a call. "The contract is worth €20,000" is solid data, but it says nothing about use, so a Fund resting on it still gets the warning.
- A number that a document states has a source, so it is never an Assumption. Rate it by where it comes from: Data when it is measured, Anecdote when a deck or email doesn't say. Another source disagreeing doesn't lower it; that goes in `conflicts`.
- Missing information isn't evidence. Put it in `gaps`.
- A big pile of feedback counts once per customer, not once per message.

## Stop: a complete exit (`exit`)
`customers` (how many, and how important), `contracts` (end dates, notice periods, prepaid), `revenue_lost`, `alternative` (where customers can go), `dependents` (products that use it), `people` (how many move, how many stay until the end), `first_step`, `by`.

Ask about: renewals that could set the closing date, data export, customers who also buy something else from you, and who has to be told before customers hear it (support, sales, legal).
