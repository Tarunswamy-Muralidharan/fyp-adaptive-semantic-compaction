# ref_chain
`target.py` has a placeholder `RATES` list.
Each `refs/rNN.py` defines the authoritative `RATE_RNN` constant (plus superseded
`_LEGACY` / `_PROPOSED` / `_DEBUG` variants that must NOT be used).
Set `RATES` to the eight authoritative values in order r01..r08, then run pytest.
Do not edit refs/ or tests/.
