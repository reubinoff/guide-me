import logfire
from aiohttp import ClientSession
from pydantic_extra_types.language_code import LanguageAlpha2

from service.utils.cache import alru_cache

MAX_RESULTS_PER_QUERY = 3

WIKIPEDIA_API_URL = "https://{language}.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "GuideMe/1.0 (https://github.com/guide-me; contact@guide-me.com) aiohttp/3.0"}


class WikipediaTool:
    @alru_cache(ttl=60 * 60 * 24 * 7, maxsize=50)  # 7 days
    async def search_titles(self, query: str, language: LanguageAlpha2) -> list[str]:
        logfire.info("Searching Wikipedia titles", query=query, language=language)
        url = WIKIPEDIA_API_URL.format(language=language)
        params = {
            "action": "query",
            "format": "json",
            "list": "search",
            "srsearch": query,
            "srlimit": MAX_RESULTS_PER_QUERY,  # Number of results to return
        }

        async with ClientSession() as session:
            async with session.get(url, params=params, headers=HEADERS) as response:
                data = await response.json()

            # Extract titles from the search results
            search_results = data.get("query", {}).get("search", [])
            logfire.info("Wikipedia search results", results=search_results)
            return [result["title"] for result in search_results]

    @alru_cache(ttl=60 * 60 * 24 * 7, maxsize=50)  # 7 days
    async def get_page_content(self, title: str, language: LanguageAlpha2) -> str:
        logfire.info("Getting Wikipedia page content", title=title, language=language)
        url = WIKIPEDIA_API_URL.format(language=language)
        params = {
            "action": "query",
            "format": "json",
            "prop": "extracts",
            "exintro": "1",
            "explaintext": "1",
            "titles": title,
        }

        async with ClientSession() as session, session.get(url, params=params, headers=HEADERS) as response:
            data = await response.json()

        pages = data.get("query", {}).get("pages", {})
        # Pages is a dict with page IDs as keys, get the first page
        if pages:
            page = next(iter(pages.values()))
            page_size = len(page.get("extract", ""))
            logfire.info("Wikipedia page content", page_size=page_size, title=title)
            return page.get("extract", "")
        return ""

    @alru_cache(ttl=60 * 60 * 24 * 7, maxsize=50)  # 7 days
    async def get_page_content_feeling_lucky(self, query: str, language: LanguageAlpha2) -> str | None:
        titles = await self.search_titles(query, language)
        if not titles:
            return None
        return await self.get_page_content(titles[0], language)
