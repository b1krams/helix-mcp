from abc import ABC, abstractmethod
from typing import List, Dict

class SearchResult:
    def __init__(self, title: str, url: str, snippet: str):
        self.title = title
        self.url = url
        self.snippet = snippet

    def to_dict(self) -> Dict[str, str]:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet
        }

class BaseSearchAdapter(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the search adapter."""
        pass

    @abstractmethod
    async def search(self, query: str, limit: int = 5) -> List[SearchResult]:
        """Perform search and return list of SearchResult objects."""
        pass
