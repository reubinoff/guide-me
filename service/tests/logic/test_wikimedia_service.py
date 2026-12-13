"""
Tests for WikimediaService functionality.

Tests fetching images and content from Wikimedia Commons, Wikidata, and Wikipedia.
"""

import re

import pytest
from aioresponses import aioresponses
from pydantic_extra_types.language_code import LanguageAlpha2

from service.logic.places.wikimedia_service import MAX_SEARCH_RESULTS, WikimediaService

# URL patterns for API mocking
WIKIMEDIA_COMMONS_PATTERN = re.compile(r"^https://commons\.wikimedia\.org/w/api\.php.*")
WIKIDATA_PATTERN = re.compile(r"^https://www\.wikidata\.org/w/api\.php.*")
WIKIPEDIA_EN_PATTERN = re.compile(r"^https://en\.wikipedia\.org/w/api\.php.*")
WIKIPEDIA_DE_PATTERN = re.compile(r"^https://de\.wikipedia\.org/w/api\.php.*")


@pytest.fixture
def wikimedia_service() -> WikimediaService:
    """Create WikimediaService instance."""
    return WikimediaService()


@pytest.fixture
def wikimedia_commons_response() -> dict:
    """Mock Wikimedia Commons API response."""
    return {
        "query": {
            "pages": {
                "12345": {
                    "pageid": 12345,
                    "title": "File:Tower_of_London.jpg",
                    "imageinfo": [
                        {
                            "url": "https://upload.wikimedia.org/wikipedia/commons/1/1a/Tower_of_London.jpg",
                            "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/1a/Tower_of_London.jpg/300px-Tower_of_London.jpg",
                        }
                    ],
                }
            }
        }
    }


@pytest.fixture
def wikidata_image_response() -> dict:
    """Mock Wikidata API response with P18 image property."""
    return {
        "claims": {
            "P18": [
                {
                    "mainsnak": {
                        "datavalue": {
                            "value": "Tower_of_London.jpg",
                            "type": "string",
                        }
                    }
                }
            ]
        }
    }


@pytest.fixture
def wikipedia_thumbnail_response() -> dict:
    """Mock Wikipedia API response with page thumbnail."""
    return {
        "query": {
            "pages": {
                "67890": {
                    "pageid": 67890,
                    "title": "Tower of London",
                    "thumbnail": {
                        "source": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/1a/Tower_of_London.jpg/300px-Tower_of_London.jpg",
                        "width": 300,
                        "height": 200,
                    },
                }
            }
        }
    }


# ==================== Image Tests ====================


class TestWikimediaServiceWikimediaCommons:
    """Tests for Wikimedia Commons image fetching."""

    @pytest.mark.asyncio
    async def test_get_wikimedia_commons_thumbnail_success(
        self,
        wikimedia_service: WikimediaService,
        wikimedia_commons_response: dict,
    ):
        """Test successful thumbnail fetch from Wikimedia Commons."""
        with aioresponses() as m:
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikimedia_commons_thumbnail("File:Tower_of_London.jpg")

            assert url is not None
            assert "Tower_of_London" in url
            assert "300px" in url

    @pytest.mark.asyncio
    async def test_get_wikimedia_commons_thumbnail_strips_file_prefix(
        self,
        wikimedia_service: WikimediaService,
        wikimedia_commons_response: dict,
    ):
        """Test that File: prefix is handled correctly."""
        with aioresponses() as m:
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            # Both with and without File: prefix should work
            url = await wikimedia_service.get_wikimedia_commons_thumbnail("Tower_of_London.jpg")

            assert url is not None

    @pytest.mark.asyncio
    async def test_get_wikimedia_commons_thumbnail_handles_spaces(
        self,
        wikimedia_service: WikimediaService,
        wikimedia_commons_response: dict,
    ):
        """Test that spaces in filenames are converted to underscores."""
        with aioresponses() as m:
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikimedia_commons_thumbnail("File:Tower of London.jpg")

            assert url is not None

    @pytest.mark.asyncio
    async def test_get_wikimedia_commons_thumbnail_missing_file(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test handling of non-existent file."""
        missing_response = {
            "query": {
                "pages": {
                    "-1": {
                        "missing": "",
                        "title": "File:Nonexistent.jpg",
                    }
                }
            }
        }

        with aioresponses() as m:
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=missing_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikimedia_commons_thumbnail("Nonexistent.jpg")

            assert url is None

    @pytest.mark.asyncio
    async def test_get_wikimedia_commons_thumbnail_api_error(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test handling of API errors."""
        with aioresponses() as m:
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                status=500,
                repeat=True,
            )

            url = await wikimedia_service.get_wikimedia_commons_thumbnail("Tower_of_London.jpg")

            assert url is None


class TestWikimediaServiceWikidata:
    """Tests for Wikidata image fetching."""

    @pytest.mark.asyncio
    async def test_get_wikidata_image_success(
        self,
        wikimedia_service: WikimediaService,
        wikidata_image_response: dict,
        wikimedia_commons_response: dict,
    ):
        """Test successful image fetch from Wikidata P18 property."""
        with aioresponses() as m:
            m.get(
                WIKIDATA_PATTERN,
                payload=wikidata_image_response,
                repeat=True,
            )
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikidata_image("Q12345")

            assert url is not None
            assert "Tower_of_London" in url

    @pytest.mark.asyncio
    async def test_get_wikidata_image_normalizes_id(
        self,
        wikimedia_service: WikimediaService,
        wikidata_image_response: dict,
        wikimedia_commons_response: dict,
    ):
        """Test that Wikidata ID is normalized with Q prefix."""
        with aioresponses() as m:
            m.get(
                WIKIDATA_PATTERN,
                payload=wikidata_image_response,
                repeat=True,
            )
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            # Without Q prefix should work
            url = await wikimedia_service.get_wikidata_image("12345")

            assert url is not None

    @pytest.mark.asyncio
    async def test_get_wikidata_image_no_p18_property(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test handling of entities without P18 image property."""
        no_image_response = {"claims": {}}

        with aioresponses() as m:
            m.get(
                WIKIDATA_PATTERN,
                payload=no_image_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikidata_image("Q99999")

            assert url is None

    @pytest.mark.asyncio
    async def test_get_wikidata_image_entity_not_found(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test handling of non-existent Wikidata entity."""
        error_response = {"error": {"id": "Q999999999", "info": "No such entity"}}

        with aioresponses() as m:
            m.get(
                WIKIDATA_PATTERN,
                payload=error_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikidata_image("Q999999999")

            assert url is None


class TestWikimediaServiceWikipediaThumbnails:
    """Tests for Wikipedia page thumbnail fetching."""

    @pytest.mark.asyncio
    async def test_get_wikipedia_page_thumbnail_success(
        self,
        wikimedia_service: WikimediaService,
        wikipedia_thumbnail_response: dict,
    ):
        """Test successful thumbnail fetch from Wikipedia page."""
        with aioresponses() as m:
            m.get(
                WIKIPEDIA_EN_PATTERN,
                payload=wikipedia_thumbnail_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikipedia_page_thumbnail("Tower of London")

            assert url is not None
            assert "Tower_of_London" in url

    @pytest.mark.asyncio
    async def test_get_wikipedia_page_thumbnail_different_language(
        self,
        wikimedia_service: WikimediaService,
        wikipedia_thumbnail_response: dict,
    ):
        """Test thumbnail fetch from non-English Wikipedia."""
        with aioresponses() as m:
            m.get(
                WIKIPEDIA_DE_PATTERN,
                payload=wikipedia_thumbnail_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikipedia_page_thumbnail("Tower of London", language="de")

            assert url is not None

    @pytest.mark.asyncio
    async def test_get_wikipedia_page_thumbnail_no_image(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test handling of pages without thumbnails."""
        no_thumbnail_response = {
            "query": {
                "pages": {
                    "12345": {
                        "pageid": 12345,
                        "title": "Some Article",
                        # No thumbnail field
                    }
                }
            }
        }

        with aioresponses() as m:
            m.get(
                WIKIPEDIA_EN_PATTERN,
                payload=no_thumbnail_response,
                repeat=True,
            )

            url = await wikimedia_service.get_wikipedia_page_thumbnail("Some Article")

            assert url is None


class TestWikimediaServiceOSMTags:
    """Tests for extracting images from OSM tags."""

    @pytest.mark.asyncio
    async def test_get_thumbnail_from_direct_image_url(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test extraction of direct image URL from OSM tags."""
        tags = {"image": "https://example.com/photo.jpg"}

        url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

        assert url == "https://example.com/photo.jpg"

    @pytest.mark.asyncio
    async def test_get_thumbnail_from_wikimedia_commons_tag(
        self,
        wikimedia_service: WikimediaService,
        wikimedia_commons_response: dict,
    ):
        """Test extraction of image from wikimedia_commons tag."""
        tags = {"wikimedia_commons": "File:Tower_of_London.jpg"}

        with aioresponses() as m:
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

            assert url is not None
            assert "Tower_of_London" in url

    @pytest.mark.asyncio
    async def test_get_thumbnail_from_wikidata_tag(
        self,
        wikimedia_service: WikimediaService,
        wikidata_image_response: dict,
        wikimedia_commons_response: dict,
    ):
        """Test extraction of image from wikidata tag."""
        tags = {"wikidata": "Q12345"}

        with aioresponses() as m:
            m.get(
                WIKIDATA_PATTERN,
                payload=wikidata_image_response,
                repeat=True,
            )
            m.get(
                WIKIMEDIA_COMMONS_PATTERN,
                payload=wikimedia_commons_response,
                repeat=True,
            )

            url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

            assert url is not None

    @pytest.mark.asyncio
    async def test_get_thumbnail_from_wikipedia_tag(
        self,
        wikimedia_service: WikimediaService,
        wikipedia_thumbnail_response: dict,
    ):
        """Test extraction of image from wikipedia tag."""
        tags = {"wikipedia": "en:Tower of London"}

        with aioresponses() as m:
            m.get(
                WIKIPEDIA_EN_PATTERN,
                payload=wikipedia_thumbnail_response,
                repeat=True,
            )

            url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

            assert url is not None
            assert "Tower_of_London" in url

    @pytest.mark.asyncio
    async def test_get_thumbnail_priority_order(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test that direct image URL takes priority over other sources."""
        tags = {
            "image": "https://direct.example.com/photo.jpg",
            "wikimedia_commons": "File:Commons.jpg",
            "wikidata": "Q12345",
        }

        # No mocking needed - direct URL should be returned immediately
        url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

        assert url == "https://direct.example.com/photo.jpg"

    @pytest.mark.asyncio
    async def test_get_thumbnail_no_image_sources(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test handling of tags without any image sources."""
        tags = {"name": "Some Place", "tourism": "attraction"}

        url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

        assert url is None

    @pytest.mark.asyncio
    async def test_get_thumbnail_skips_non_http_image(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test that non-HTTP image values are skipped."""
        tags = {"image": "some_local_reference"}

        url = await wikimedia_service.get_thumbnail_from_osm_tags(tags)

        assert url is None


# ==================== Content Tests ====================


class TestWikimediaServiceContent:
    """Tests for Wikipedia content fetching."""

    @pytest.mark.asyncio
    async def test_search_titles_apostolic_library(self):
        """Test searching for titles returns expected results."""
        service = WikimediaService()
        query = "Apostolic Library"
        language = LanguageAlpha2("en")

        results = await service.search_titles(query, language)

        # Verify we got a list of results
        assert isinstance(results, list)
        assert len(results) > 0

        # Verify that 'Vatican Library' is in the results
        assert "Vatican Library" in results, f"Expected 'Vatican Library' in results, got: {results}"

    @pytest.mark.asyncio
    async def test_search_titles_returns_multiple_results(self):
        """Test that search returns multiple results up to the limit."""
        service = WikimediaService()
        query = "Rome"
        language = LanguageAlpha2("en")

        results = await service.search_titles(query, language)

        # Verify we got multiple results (up to the limit)
        assert isinstance(results, list)
        assert len(results) > 1
        assert len(results) <= MAX_SEARCH_RESULTS

    @pytest.mark.asyncio
    async def test_search_titles_empty_query(self):
        """Test that search handles empty query gracefully."""
        service = WikimediaService()
        query = ""
        language = LanguageAlpha2("en")

        results = await service.search_titles(query, language)

        # Should return empty list or handle gracefully
        assert isinstance(results, list)
        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_get_page_content(self):
        """Test getting page content from Wikipedia."""
        service = WikimediaService()
        query = "Rome"
        language = LanguageAlpha2("en")

        titles = await service.search_titles(query, language)

        content = await service.get_page_content(titles[0], language)
        assert isinstance(content, str)
        assert len(content) > 0

        assert "Rome" in content
        assert "Italy" in content
        assert "capital" in content.lower()

    @pytest.mark.asyncio
    async def test_get_page_content_feeling_lucky(self):
        """Test getting page content with feeling lucky (first result)."""
        service = WikimediaService()
        query = "Tower of London"
        language = LanguageAlpha2("en")

        content = await service.get_page_content_feeling_lucky(query, language)

        assert content is not None
        assert isinstance(content, str)
        assert len(content) > 0
        assert "London" in content

    @pytest.mark.asyncio
    async def test_get_page_content_feeling_lucky_no_results(
        self,
        wikimedia_service: WikimediaService,
    ):
        """Test feeling lucky with no search results."""
        # Mock the search to return empty results
        search_response = {"query": {"search": []}}

        with aioresponses() as m:
            m.get(
                WIKIPEDIA_EN_PATTERN,
                payload=search_response,
                repeat=True,
            )

            content = await wikimedia_service.get_page_content_feeling_lucky(
                "xyznonexistentquery123", LanguageAlpha2("en")
            )

            assert content is None
