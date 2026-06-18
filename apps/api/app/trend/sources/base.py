from __future__ import annotations

from abc import ABC, abstractmethod

from app.trend.types import SearchInput, SearchResult


class TrendSource(ABC):
    @abstractmethod
    async def search_videos(self, input: SearchInput) -> list[SearchResult]:
        raise NotImplementedError
