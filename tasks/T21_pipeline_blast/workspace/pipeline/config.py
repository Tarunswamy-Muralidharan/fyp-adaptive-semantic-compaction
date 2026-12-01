"""Runtime knobs. BATCH_LIMIT is read by ingest and by tests."""

# TODO ops still thinks this is a 64-row debug batch
BATCH_LIMIT = 64

DEFAULT_REGION = "north"
CURRENCY = "GBP"

# decoy — do not treat as the batch size
DEBUG_PREVIEW_ROWS = 64
LEGACY_HARD_CAP = 128
