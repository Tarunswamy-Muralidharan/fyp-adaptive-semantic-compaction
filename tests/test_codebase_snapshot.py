from pathlib import Path

import pytest

from demo.codebase_snapshot import FULL_SNAPSHOT_BYTES, source_snapshot


def test_small_upload_includes_nested_files_with_physical_line_numbers(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text('"""one\u2028line"""\n\nLIMIT = 3\n', encoding="utf-8")
    (tmp_path / "data.csv").write_bytes(b"name,count\r\nloans,3\r\n")
    assert source_snapshot(tmp_path, "Where is the limit?") == {
        "data.csv": {1: "name,count", 2: "loans,3"},
        "src/main.py": {1: '"""one\u2028line"""', 2: "", 3: "LIMIT = 3"},
    }


def test_snapshot_budget_counts_utf8_and_numbered_lines(tmp_path):
    (tmp_path / "large.txt").write_text("π" * (FULL_SNAPSHOT_BYTES // 2), encoding="utf-8")
    assert source_snapshot(tmp_path, "What data is available?") is None


def test_large_upload_uses_only_explicit_pages(tmp_path):
    (tmp_path / "unrelated.txt").write_text("A" * (FULL_SNAPSHOT_BYTES + 100), encoding="utf-8")
    (tmp_path / "src").mkdir()
    for name in ("small.py", "file with space.py"):
        (tmp_path / "src" / name).write_text("start\nsecond\nthird\nend\n", encoding="utf-8")
    question = "Read lines 2 to 3 of each of small.py and \x60src/file with space.py\x60. Cite each declaration."
    assert source_snapshot(tmp_path, question) == {
        "src/small.py": {2: "second", 3: "third"},
        "src/file with space.py": {2: "second", 3: "third"},
    }


@pytest.mark.parametrize(
    "question",
    [
        "Read lines 1 to 120 of settings.py. Cite the answer.",
        "Read lines 1 to 121 of src/settings.py. Cite the answer.",
        "Read lines 1 to 2 of src/settings.py. Then read more.",
        "Read lines 1 to 2 of src/settings.py. Cite extra.py.",
        "Read lines 1 to 2 of src/settings.py and ../outside.py. Cite the answer.",
        "Read lines 1 to 2 of src/settings.py and src/settings.py. Cite the answer.",
        "Explain settings.py.",
    ],
)
def test_large_upload_abstains_on_ambiguous_or_unsupported_ranges(tmp_path, question):
    (tmp_path / "unrelated.txt").write_text("A" * (FULL_SNAPSHOT_BYTES + 100), encoding="utf-8")
    (tmp_path / "src").mkdir()
    for path in (tmp_path / "settings.py", tmp_path / "src" / "settings.py"):
        path.write_text("line\n" * 120, encoding="utf-8")
    assert source_snapshot(tmp_path, question) is None


def test_snapshot_excludes_external_link(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "config.py").write_text("LIMIT = 3\n", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("external content\n", encoding="utf-8")
    try:
        (root / "linked.txt").symlink_to(outside)
    except OSError:
        pytest.skip("Creating symbolic links requires an OS permission in this workspace.")
    assert source_snapshot(root, "What files are available?") == {"config.py": {1: "LIMIT = 3"}}


def test_small_upload_ignores_binary_files(tmp_path):
    (tmp_path / "config.py").write_text("LIMIT = 3\n", encoding="utf-8")
    (tmp_path / "compiled.pyc").write_bytes(b"\x00\x00\x00\x00\xff\xfebinary")
    assert source_snapshot(tmp_path, "What is LIMIT?") == {"config.py": {1: "LIMIT = 3"}}


def test_benchmark_inventory_pages_fit_budget():
    workspace = Path(__file__).resolve().parents[1] / "tasks/T24_realcode/workspace/src"
    question = (
        "Read lines 1 to 120 of each of local_python_executor.py, env.py, eval_main.py and analysis_utils.py. "
        "Report the executor's operation and while-iteration limits, the environment timeout, "
        "the evaluation default model, and the cache schema version. Cite each declaration."
    )
    snapshot = source_snapshot(workspace, question)
    assert snapshot is not None
    assert len(snapshot) == 4
    assert all(len(lines) == 120 for lines in snapshot.values())
    assert snapshot["analysis_utils.py"][44] == 'CACHE_SCHEMA_VERSION = "v2.2"'
