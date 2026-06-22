import httpx
from typing import List
from bs4 import BeautifulSoup
from .base import BaseSearchAdapter, SearchResult

class MojeekSearchAdapter(BaseSearchAdapter):
    @property
    def name(self) -> str:
        return "mojeek"

    async def search(self, query: str, limit: int = 5) -> List[SearchResult]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        url = "https://www.mojeek.com/search"
        params = {"q": query}
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, params=params, headers=headers)
                if response.status_code != 200:
                    print(f"Mojeek request failed with status: {response.status_code}")
                    return []
                
                soup = BeautifulSoup(response.text, 'html.parser')
                results_ul = soup.find('ul', class_='results-standard')
                if not results_ul:
                    return []
                
                li_items = results_ul.find_all('li', recursive=False)
                results = []
                for li in li_items[:limit]:
                    a_title = li.find('a', class_='title')
                    if not a_title:
                        continue
                    
                    title = a_title.get_text(strip=True)
                    href = a_title.get('href', '')
                    
                    s_tag = li.find('p', class_='s')
                    snippet = s_tag.get_text(strip=True) if s_tag else ""
                    
                    results.append(SearchResult(title=title, url=href, snippet=snippet))
                return results
        except Exception as e:
            print(f"Mojeek search scraper error: {e}")
            return []
