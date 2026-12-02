# Campus Shuttle questions

Upload `campus-shuttle.zip`. This project combines a route table, pricing rules, and seat limits. Ask the first question to test whether the agent can follow a calculation across multiple files.

| Ask the agent | Expected answer |
| --- | --- |
| Two students want the GREEN shuttle at the weekend. One seat is already taken. Can they book, what do they pay, and how many seats remain? Trace it across the route data, fares, and booking code. | GREEN is Hostel Express, 12 km with four seats and a base fare of Rs 80. The long-trip charge adds Rs 15. The student discount subtracts Rs 23 using whole-rupee rounding. The weekend charge adds Rs 10, so the fare is Rs 82 each and Rs 164 total. Both seats are confirmed and one seat remains. |
| **Follow-up.** What if the same group had four people? | The three open seats are insufficient. The whole party is waitlisted, short by one seat. The response includes no fare total. |
| Does the 10 km ORANGE route incur the long-trip charge? What is the weekday guest fare? | No. The charge applies above 10 km. The weekday guest fare is Rs 70. |
| If I type `green` in lowercase, does the lookup still work? Where is that handled? | Yes. `reserve` trims the route code and converts it to uppercase before looking it up. |
| Which files would I change to give GREEN six seats and apply the long-trip charge on exactly 10 km? | Change GREEN's capacity in `routes.csv` and change the comparison in `fare_for` in `fares.py` from `>` to `>=`. |

From the source folder, run `python main.py GREEN --party 2 --taken 1 --student --weekend`. Change the party size to 4 to reproduce the waitlist case.
