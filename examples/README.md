# ASCC demo codebases

Open [Codebase Chat](http://localhost:8800) after starting the demo from the repository root with `python demo/server.py`. Upload a ZIP from the table below or choose its source folder. Ask a question from the matching sheet, then open **Source evidence** to see which files the agent read. Ask follow-ups in the same chat and replace the upload to switch projects.

| Project | Source | Upload ZIP | Questions and answers | Run from the project folder |
| --- | --- | --- | --- | --- |
| Campus Cafe | [Python source](projects/campus-cafe) | [campus-cafe.zip](uploads/campus-cafe.zip) | [Cafe questions](questions/campus-cafe.md) | `python main.py --member` |
| Library Loans | [JavaScript source](projects/library-loans) | [library-loans.zip](uploads/library-loans.zip) | [Library questions](questions/library-loans.md) | `node main.mjs` |
| Campus Shuttle | [Python and CSV source](projects/campus-shuttle) | [campus-shuttle.zip](uploads/campus-shuttle.zip) | [Shuttle questions](questions/campus-shuttle.md) | `python main.py GREEN --party 2 --taken 1 --student --weekend` |

The sample projects use the Python and Node.js standard libraries. The question sheets are outside the archives so the agent draws its answers from the source files. Short questions may show zero compaction events even when the agent reads the right files.
