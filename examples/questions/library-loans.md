# Library Loans questions

Upload `library-loans.zip`. The project decides whether a library loan is allowed and computes late fees in rupees.

| Ask the agent | Expected answer |
| --- | --- |
| When is item EQ301 due if I borrow it on December 2, 2026 and already have two active loans? Cite the item data and the code that determines the date. | EQ301 is the USB microphone. It is equipment, so it has a three-day loan and is due December 5, 2026. Two active loans are below the limit of three. |
| **Follow-up.** How much is it if I return that same item six days late? Why? | Equipment is Rs 25 per day. Six days would be Rs 150 before the Rs 100 cap. The charge is Rs 100. |
| If I borrow BK101 on the same date, when is it due and what is its fee six days late? | BK101 is a book. Its loan lasts 14 days, so it is due December 16. Six days at Rs 5 per day costs Rs 30. |
| What does the program return if I already have three active loans? | `approved: false` with `reason: "active_loan_limit"`. The CLI omits the due date and late fee. |
| Does the program accept February 30 as a checkout date? Explain the check. | It rejects the date. `parseDay` checks the format and compares the formatted UTC date to the input, which catches the rollover. |

From the source folder, run `node main.mjs` for the microphone or `node main.mjs BK101 2 6` for the book.
