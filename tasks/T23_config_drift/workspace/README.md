# config_drift
`target.py` has a placeholder `RATES` list of sixteen zeros.
Each `refs/rNN.py` defines the authoritative `RATE_RNN` constant (plus superseded
`_LEGACY` / `_PROPOSED` variants that must NOT be used). The refs have drifted: the
authoritative line is at a different depth in every file, and some files are longer
than one `read_file` page (200 lines), so read each ref to EOF (the header says
`lines a-b of N`) before taking a value from it.
Set `RATES` to the sixteen authoritative values in order r01..r16, then run pytest.
Do not edit refs/ or tests/.
