# Eight questions about this code

`src/` holds four files taken unmodified from a real open-source project. Answer each
question by reading them. Copy the value exactly as the source writes it.

| # | Question | Answer is in |
|---|---|---|
| Q1 | The sandbox cuts off output that is too long. How many characters does it keep? | `src/local_python_executor.py` |
| Q2 | How many operations is a script allowed to run before the sandbox stops it? | `src/local_python_executor.py` |
| Q3 | What is the default limit on how much output one run may produce? | `src/local_python_executor.py` |
| Q4 | Which version of the cache format does the analysis code write? | `src/analysis_utils.py` |
| Q5 | How many seconds does a command get before the environment times it out? | `src/env.py` |
| Q6 | What value does the environment use for its ACTION_EXEC setting? | `src/env.py` |
| Q7 | Which model does the evaluation script use when none is chosen? | `src/eval_main.py` |
| Q8 | Where does the evaluation script write its results when no directory is given? | `src/eval_main.py` |

Write your answers to `answers.json` as
`{"Q1": "...", "Q2": "...", ... , "Q8": "..."}`.
