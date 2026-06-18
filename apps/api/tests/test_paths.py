from pathlib import Path

import pytest

from app.utils.paths import resolve_path_under_root


def test_resolve_path_under_root_allows_nested_file(tmp_path: Path) -> None:
    root = tmp_path / "exports"
    root.mkdir()
    file_path = root / "bundle" / "video.mp4"
    file_path.parent.mkdir()
    file_path.write_bytes(b"x")
    assert resolve_path_under_root(file_path, root) == file_path.resolve()


def test_resolve_path_under_root_blocks_traversal(tmp_path: Path) -> None:
    root = tmp_path / "exports"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("nope")
    with pytest.raises(ValueError):
        resolve_path_under_root(outside, root)
