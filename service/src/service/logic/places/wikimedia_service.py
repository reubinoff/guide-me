from typing import Any

import aiohttp
import logfire
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.utils.cache import alru_cache

# Wikimedia user agent policy requires identifying the application
HEADERS = {"User-Agent": "GuideMe/1.0 (https://github.com/guide-me; contact@guide-me.com) aiohttp/3.0"}

# Default thumbnail width in pixels
DEFAULT_THUMBNAIL_WIDTH = 300

# Cache configuration from config (read at module load time)
_cfg = get_config().overpass
CACHE_TTL = _cfg.wikimedia_cache_ttl_days * 86400  # Convert days to seconds
CACHE_MAX_SIZE = _cfg.wikimedia_cache_size

# Wikipedia API URL template
WIKIPEDIA_API_URL = "https://{language}.wikipedia.org/w/api.php"

# Maximum search results per query
MAX_SEARCH_RESULTS = 3

_wikimedia_session: aiohttp.ClientSession | None = None


def _get_wikimedia_session() -> aiohttp.ClientSession:
    global _wikimedia_session  # noqa: PLW0603
    if _wikimedia_session is None or _wikimedia_session.closed or _wikimedia_session.loop.is_closed():
        timeout = aiohttp.ClientTimeout(total=30.0)
        _wikimedia_session = aiohttp.ClientSession(timeout=timeout)
    return _wikimedia_session


class WikimediaService:
    """Service for fetching images and content from Wikimedia Commons, Wikidata, and Wikipedia."""

    # ==================== Image Methods ====================

    async def get_thumbnail_from_osm_tags(
        self,
        tags: dict[str, Any],
        width: int = DEFAULT_THUMBNAIL_WIDTH,
        language: LanguageAlpha2 = get_config().google_maps.default_language,
    ) -> str | None:
        """
        Try to get a thumbnail URL from OSM tags.

        Attempts sources in order of reliability:
        1. Direct image URL in 'image' tag
        2. Wikimedia Commons file reference
        3. Wikidata entity image (P18 property)
        4. Wikipedia article thumbnail

        Args:
            tags: OSM element tags dictionary
            width: Desired thumbnail width in pixels

        Returns:
            Thumbnail URL if found, None otherwise
        """
        # 1. Direct image URL in tags (fastest)
        image_url: str | None = tags.get("image")
        if image_url and image_url.startswith("http"):
            logfire.debug("Found direct image URL in OSM tags", url=image_url)
            return image_url

        # 2. Wikimedia Commons file reference (e.g., "File:Tower of London.jpg")
        if commons := tags.get("wikimedia_commons"):
            logfire.debug("Found wikimedia_commons tag", commons=commons)
            url = await self.get_wikimedia_commons_thumbnail(commons, width)
            if url:
                return url

        # 3. Wikidata entity (e.g., "Q12345")
        if wikidata_id := tags.get("wikidata"):
            logfire.debug("Found wikidata tag", wikidata_id=wikidata_id)
            url = await self.get_wikidata_image(wikidata_id, width)
            if url:
                return url

        # 4. Wikipedia article reference (e.g., "en:Tower of London")
        if wikipedia := tags.get("wikipedia"):
            logfire.debug("Found wikipedia tag", wikipedia=wikipedia)
            # Parse "lang:title" format
            if ":" in wikipedia:
                lang, title = wikipedia.split(":", 1)
                url = await self.get_wikipedia_page_thumbnail(title, language=lang, width=width)
                if url:
                    return url

        fetched_titles = await self.search_titles(tags.get("name"), language)
        if fetched_titles:
            return await self.get_wikipedia_page_thumbnail(fetched_titles[0], language=language, width=width)
        return None

    @alru_cache(ttl=CACHE_TTL, maxsize=CACHE_MAX_SIZE)
    async def get_wikimedia_commons_thumbnail(
        self,
        file_ref: str,
        width: int = DEFAULT_THUMBNAIL_WIDTH,
    ) -> str | None:
        """
        Convert Wikimedia Commons file reference to thumbnail URL.

        Args:
            file_ref: File reference (e.g., "File:Example.jpg" or just "Example.jpg")
            width: Desired thumbnail width in pixels

        Returns:
            Thumbnail URL if found, None otherwise
        """
        # Normalize the filename
        filename = file_ref
        if filename.startswith("File:"):
            filename = filename[5:]
        elif filename.startswith("Image:"):
            filename = filename[6:]

        # Replace spaces with underscores (Wikimedia convention)
        filename = filename.replace(" ", "_")

        url = "https://commons.wikimedia.org/w/api.php"
        params: dict[str, str | int] = {
            "action": "query",
            "titles": f"File:{filename}",
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": width,
            "format": "json",
        }

        try:
            session = _get_wikimedia_session()
            async with session.get(url, params=params, headers=HEADERS) as response:
                if response.status != 200:
                    logfire.warn(
                        "Wikimedia Commons API error",
                        status=response.status,
                        filename=filename,
                    )
                    return None

                data = await response.json()
                pages = data.get("query", {}).get("pages", {})

                for page in pages.values():
                    # Skip if page doesn't exist (id = -1)
                    if page.get("missing") is not None:
                        continue

                    imageinfo = page.get("imageinfo", [])
                    if imageinfo:
                        # Prefer thumburl (resized), fallback to original url
                        thumb_url: str | None = imageinfo[0].get("thumburl") or imageinfo[0].get("url")
                        if thumb_url:
                            logfire.debug(
                                "Got Wikimedia Commons thumbnail",
                                filename=filename,
                                url=thumb_url,
                            )
                            return thumb_url

        except aiohttp.ClientError:
            logfire.exception("Wikimedia Commons request failed")
        except Exception:
            logfire.exception("Unexpected error fetching Wikimedia Commons image")

        return None

    @alru_cache(ttl=CACHE_TTL, maxsize=CACHE_MAX_SIZE)
    async def get_wikidata_image(
        self,
        wikidata_id: str,
        width: int = DEFAULT_THUMBNAIL_WIDTH,
    ) -> str | None:
        """
        Get the main image (P18 property) from a Wikidata entity.

        Args:
            wikidata_id: Wikidata entity ID (e.g., "Q12345")
            width: Desired thumbnail width in pixels

        Returns:
            Thumbnail URL if found, None otherwise
        """
        # Normalize the ID (ensure it starts with Q)
        if not wikidata_id.startswith("Q"):
            wikidata_id = f"Q{wikidata_id}"

        url = "https://www.wikidata.org/w/api.php"
        params = {
            "action": "wbgetclaims",
            "entity": wikidata_id,
            "property": "P18",  # P18 = image property
            "format": "json",
        }

        try:
            session = _get_wikimedia_session()
            async with session.get(url, params=params, headers=HEADERS) as response:
                if response.status != 200:
                    logfire.warn(
                        "Wikidata API error",
                        status=response.status,
                        wikidata_id=wikidata_id,
                    )
                    return None

                data = await response.json()

                # Check for errors
                if "error" in data:
                    logfire.debug(
                        "Wikidata entity not found",
                        wikidata_id=wikidata_id,
                        error=data["error"],
                    )
                    return None

                claims = data.get("claims", {}).get("P18", [])
                if not claims:
                    logfire.debug("No P18 image property for Wikidata entity", wikidata_id=wikidata_id)
                    return None

                # Get the filename from the first claim
                filename = claims[0].get("mainsnak", {}).get("datavalue", {}).get("value")
                if filename:
                    logfire.debug(
                        "Found image in Wikidata",
                        wikidata_id=wikidata_id,
                        filename=filename,
                    )
                    return await self.get_wikimedia_commons_thumbnail(f"File:{filename}", width)

        except aiohttp.ClientError:
            logfire.exception("Wikidata request failed")
        except Exception:
            logfire.exception("Unexpected error fetching Wikidata image")

        return None

    @alru_cache(ttl=CACHE_TTL, maxsize=CACHE_MAX_SIZE)
    async def get_wikipedia_page_thumbnail(
        self,
        title: str,
        language: str = "en",
        width: int = DEFAULT_THUMBNAIL_WIDTH,
    ) -> str | None:
        """
        Get the main thumbnail image from a Wikipedia page.

        Args:
            title: Wikipedia page title
            language: Wikipedia language code (e.g., "en", "de", "he")
            width: Desired thumbnail width in pixels

        Returns:
            Thumbnail URL if found, None otherwise
        """
        url = f"https://{language}.wikipedia.org/w/api.php"
        params: dict[str, str | int] = {
            "action": "query",
            "format": "json",
            "prop": "pageimages",
            "titles": title,
            "pithumbsize": width,
        }

        try:
            session = _get_wikimedia_session()
            async with session.get(url, params=params, headers=HEADERS) as response:
                if response.status != 200:
                    logfire.warn(
                        "Wikipedia API error",
                        status=response.status,
                        title=title,
                        language=language,
                    )
                    return None

                data = await response.json()
                pages = data.get("query", {}).get("pages", {})

                for page in pages.values():
                    # Skip if page doesn't exist (id = -1)
                    if page.get("missing") is not None:
                        continue

                    thumbnail = page.get("thumbnail", {})
                    thumb_url: str | None = thumbnail.get("source")
                    if thumb_url:
                        logfire.debug(
                            "Got Wikipedia page thumbnail",
                            title=title,
                            url=thumb_url,
                        )
                        return thumb_url

        except aiohttp.ClientError:
            logfire.exception("Wikipedia request failed")
        except Exception:
            logfire.exception("Unexpected error fetching Wikipedia thumbnail")

        return None

    # ==================== Content Methods ====================

    @alru_cache(ttl=CACHE_TTL, maxsize=CACHE_MAX_SIZE)
    async def search_titles(self, query: str, language: LanguageAlpha2) -> list[str]:
        """
        Search Wikipedia for page titles matching a query.
        """
        logfire.info("Searching Wikipedia titles", query=query, language=language)
        url = WIKIPEDIA_API_URL.format(language=language)
        params: dict[str, str | int] = {
            "action": "query",
            "format": "json",
            "list": "search",
            "srsearch": query,
            "srlimit": MAX_SEARCH_RESULTS,
        }

        try:
            session = _get_wikimedia_session()
            async with session.get(url, params=params, headers=HEADERS) as response:
                if response.status != 200:
                    logfire.warn(
                        "Wikipedia search API error",
                        status=response.status,
                        query=query,
                        language=language,
                    )
                    return []

                data = await response.json()
                search_results = data.get("query", {}).get("search", [])
                logfire.info("Wikipedia search results", results=search_results)
                return [result["title"] for result in search_results]

        except aiohttp.ClientError:
            logfire.exception("Wikipedia search request failed")
        except Exception:
            logfire.exception("Unexpected error searching Wikipedia")

        return []

    @alru_cache(ttl=CACHE_TTL, maxsize=CACHE_MAX_SIZE)
    async def get_page_content(self, title: str, language: LanguageAlpha2) -> str:
        """
        Get the introductory content of a Wikipedia page.

        Args:
            title: Wikipedia page title
            language: Wikipedia language code (e.g., "en", "de", "he")

        Returns:
            Plain text extract of the page introduction, or empty string if not found
        """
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

        try:
            async with aiohttp.ClientSession() as session, session.get(url, params=params, headers=HEADERS) as response:
                if response.status != 200:
                    logfire.warn(
                        "Wikipedia content API error",
                        status=response.status,
                        title=title,
                        language=language,
                    )
                    return ""

                data = await response.json()
                pages = data.get("query", {}).get("pages", {})

                if pages:
                    page = next(iter(pages.values()))
                    extract: str = page.get("extract", "")
                    logfire.info("Wikipedia page content", page_size=len(extract), title=title)
                    return extract

        except aiohttp.ClientError:
            logfire.exception("Wikipedia content request failed")
        except Exception:
            logfire.exception("Unexpected error fetching Wikipedia content")

        return ""

    @alru_cache(ttl=CACHE_TTL, maxsize=CACHE_MAX_SIZE)
    async def get_page_content_feeling_lucky(self, query: str, language: LanguageAlpha2) -> str | None:
        """
        Search Wikipedia and return the content of the first matching page.

        Args:
            query: Search query string
            language: Wikipedia language code (e.g., "en", "de", "he")

        Returns:
            Plain text extract of the first matching page, or None if no results
        """
        titles = await self.search_titles(query, language)
        if not titles:
            return None
        return await self.get_page_content(titles[0], language)


# Singleton instance for dependency injection
_wikimedia_service: WikimediaService | None = None


def get_wikimedia_service() -> WikimediaService:
    """Get singleton WikimediaService instance."""
    global _wikimedia_service  # noqa: PLW0603
    if _wikimedia_service is None:
        _wikimedia_service = WikimediaService()
    return _wikimedia_service


# Backwards compatibility aliases
ImageService = WikimediaService
get_image_service = get_wikimedia_service
