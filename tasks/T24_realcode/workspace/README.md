# Collect the configuration constants

`src/` holds four source files taken unmodified from a real open-source project.
Each one defines module-level constants. `target.py` lists the eight this task needs, each
set to `None`.

Read the files, find each constant's definition, and edit `target.py` so every one holds the
value from its source file, copied exactly. Leave everything under `src/` untouched.

The files are long. Read them in pages rather than all at once.

| constant | file |
|---|---|
| `MAX_LENGTH_TRUNCATE_CONTENT` | `src/local_python_executor.py` |
| `DEFAULT_MAX_LEN_OUTPUT` | `src/local_python_executor.py` |
| `MAX_OPERATIONS` | `src/local_python_executor.py` |
| `CACHE_SCHEMA_VERSION` | `src/analysis_utils.py` |
| `TIMEOUT_DURATION` | `src/env.py` |
| `ACTION_EXEC` | `src/env.py` |
| `DEFAULT_MODEL` | `src/eval_main.py` |
| `DEFAULT_RESULT_DIR` | `src/eval_main.py` |
