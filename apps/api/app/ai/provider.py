from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

PROMPTS_ROOT = next(
    (parent / "packages" / "prompts" for parent in Path(__file__).resolve().parents if (parent / "packages" / "prompts").exists()),
    Path(__file__).resolve().parents[4] / "packages" / "prompts",
)


def load_prompt(prompt_id: str, version: str = "v1") -> dict[str, Any]:
    path = PROMPTS_ROOT / prompt_id / f"{version}.json"
    if not path.exists():
        raise FileNotFoundError(f"Prompt not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


class AIProvider(ABC):
    @abstractmethod
    async def generate_structured_output(
        self,
        *,
        prompt_id: str,
        payload: dict[str, Any],
        output_schema: str,
    ) -> dict[str, Any]:
        raise NotImplementedError
