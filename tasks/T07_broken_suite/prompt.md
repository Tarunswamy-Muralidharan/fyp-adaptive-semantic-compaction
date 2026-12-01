`dates.py` renamed `parse_date` to `parse_iso_date`. Tests and two callers still import the old name.

Do not change the decoy helpers `parse_time` and `format_date`.

Run `python -m pytest -q` until it is green, then finish.
