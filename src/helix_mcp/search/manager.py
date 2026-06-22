import httpx
import re
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
import markdownify

from .base import BaseSearchAdapter, SearchResult
from .ddg import DuckDuckGoSearchAdapter
from .mojeek import MojeekSearchAdapter

class SearchManager:
    def __init__(self):
        self.adapters: Dict[str, BaseSearchAdapter] = {
            "duckduckgo": DuckDuckGoSearchAdapter(),
            "mojeek": MojeekSearchAdapter()
        }

    async def search(self, query: str, engine: str = "auto", limit: int = 5) -> List[SearchResult]:
        """Perform search using specified engine or auto-fallback."""
        engine = engine.lower()
        if engine == "auto":
            # Try DuckDuckGo first, fallback to Mojeek
            results = await self.adapters["duckduckgo"].search(query, limit)
            if not results:
                print("DuckDuckGo failed or returned no results. Falling back to Mojeek.")
                results = await self.adapters["mojeek"].search(query, limit)
            return results

        if engine not in self.adapters:
            raise ValueError(f"Unknown search engine: {engine}. Available: {list(self.adapters.keys())}")

        return await self.adapters[engine].search(query, limit)

    async def fetch_page(self, url: str) -> str:
        """Fetch web page content and convert it to clean markdown."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                response = await client.get(url, headers=headers)
                if response.status_code != 200:
                    return f"Error: Failed to retrieve page. HTTP Status Code: {response.status_code}"
                
                # Use BeautifulSoup to parse and clean up HTML before converting to markdown
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Remove script, style, head, nav, footer, header elements
                for element in soup(["script", "style", "head", "nav", "footer", "header", "noscript"]):
                    element.decompose()
                
                # Convert the remaining body to markdown
                html_content = str(soup.body) if soup.body else str(soup)
                markdown_content = markdownify.markdownify(
                    html_content,
                    heading_style="ATX",
                    strip=["a", "img"] # Strip images and links to conserve token size for local models
                )
                
                # Clean up whitespace and empty lines
                markdown_content = re.sub(r'\n{3,}', '\n\n', markdown_content)
                markdown_content = markdown_content.strip()
                
                if not markdown_content:
                    return "Error: Extracted webpage content is empty."
                
                return markdown_content
        except httpx.RequestError as exc:
            return f"Error: An error occurred while requesting {exc.request.url!r}: {exc}"
        except Exception as e:
            return f"Error: Failed to process webpage: {e}"
