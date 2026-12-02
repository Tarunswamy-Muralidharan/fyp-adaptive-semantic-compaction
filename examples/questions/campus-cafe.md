# Campus Cafe questions

Upload `campus-cafe.zip`. The project calculates cafe order totals in rupees.

| Ask the agent | Expected answer |
| --- | --- |
| What does `python main.py --member` charge for the default delivery order? Show the subtotal, discount, delivery fee, and total. Cite the files you read. | Two lattes and a sandwich cost Rs 600. Membership deducts Rs 60. The Rs 540 discounted subtotal is below the Rs 600 free-delivery threshold. Delivery costs Rs 45, so the total is Rs 585. |
| **Follow-up.** What changes if I pick up the same order? | The fee is zero and the total becomes Rs 540. The 10% member discount still applies. |
| For a delivery order as a guest, does the default basket qualify for free delivery? | Yes. Its subtotal is exactly Rs 600 and the fee applies only below Rs 600. |
| What happens if my order contains an espresso or zero lattes? | Espresso is missing from the menu and raises `ValueError`. A latte quantity of zero also raises `ValueError`, with the positive whole quantity message. |
| Which file should I edit to change the free-delivery threshold to Rs 500? What would the same member delivery cost? | Change `FREE_DELIVERY_AT` in `rules.py`. The discounted subtotal of Rs 540 would qualify for free delivery, so the total would be Rs 540. |

Try the first two cases yourself with `python main.py --member` and `python main.py --member --pickup` from the source folder.
