import anyio
from typing import List
from duckduckgo_search import DDGS
from .base import BaseSearchAdapter, SearchResult

class DuckDuckGoSearchAdapter(BaseSearchAdapter):
    @property
    def name(self) -> str:
        return "duckduckgo"

    async def search(self, query: str, limit: int = 5) -> List[SearchResult]:
        def _sync_search():
            with DDGS() as ddgs:
                # max_results is the limit parameter
                results = ddgs.text(query, max_results=limit)
                return [
                    SearchResult(
                        title=r.get("title", ""),
                        url=r.get("href", ""),
                        snippet=r.get("body", "")
                    )
                    for r in results
                ]
        try:
            # Run the synchronous DuckDuckGo search in a worker thread to prevent blocking the event loop
            return await anyio.to_thread.run_sync(_sync_search)
        except Exception as e:
            # Return empty list or propagate, we'll log it
            print(f"DuckDuckGo search error: {e}")
            return []
