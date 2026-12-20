# Live review walkthrough

Start the server with `python demo/server.py` and open [Ask your codebase](http://localhost:8800). Use sample files or a project you have permission to share. The site sends questions and relevant source text to the configured model providers.

## 1. Show that the answers come from the upload

Upload [the review packet](../uploads/review-documents.zip). Look for seven readable files. Ask these questions in order.

| Question | What to check |
| --- | --- |
| Where is the Orchid workshop and how many seats are available? | Maple Hall, 48 seats. Expand the PDF evidence. |
| What time should attendees show up for it? | 10:40 AM. The follow-up inherits the event name. |
| Give the Orchid workshop seat count and the Orbit Team lanyard count. Cite the two files separately. | 48 seats from the PDF and 19 lanyards from the spreadsheet. |
| What is the finance director's bank account number? | The files do not give that information. The site should acknowledge the gap. |

## 2. Show the Jev shortcut

Upload [library loans](../uploads/library-loans.zip). Enable **Use Jev for quick facts**. Ask “What is the maximum number of open loans specified in the rules module?” The answer should be 3. Expand the source line and point out zero agent calls. Jev still makes its own request.

## 3. Show how a calculation changes

Upload [campus café](../uploads/campus-cafe.zip) with regular chat. Ask “What does python main.py --member charge for the default delivery order? List the subtotal, discount, delivery fee and total.”

The subtotal is 600. The member discount is 60, so the adjusted subtotal is 540. Delivery adds 45, giving a total of 585. Ask “What changes if I pick up the same order?” Pickup removes the delivery fee, giving 540. Check the menu prices and the decision line before trusting the result.

## 4. Explain compaction honestly

Small uploads fit in a single read. A zero compaction count is normal. Larger investigations use the ASCC agent to keep essential facts while releasing eligible pages. Open the [benchmark demo](http://localhost:8800/chat) to show a recorded or scripted task and distinguish it from the live upload page.

For a new project, check the names and skipped files in the receipt. Ask for a file, function or rule first, then change one input. If verification fails, read the message and narrow the question. A source citation tells you which lines were read. It cannot guarantee every conclusion.
