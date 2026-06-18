from __future__ import annotations

from pathlib import Path


def resolve_path_under_root(path: Path, root: Path) -> Path:
    """Ensure path resolves inside root (prevents path traversal via stored keys)."""
    resolved = path.resolve()
    root_resolved = root.resolve()
    if resolved != root_resolved and root_resolved not in resolved.parents:
        raise ValueError(f"Path is outside allowed directory: {path}")
    return resolved
