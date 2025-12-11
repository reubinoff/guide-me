import pytest
from pydantic_extra_types.language_code import LanguageAlpha2

from src.service.logic.genai.wikipedia_tool import MAX_RESULTS_PER_QUERY, WikipediaTool


@pytest.mark.asyncio
async def test_search_titles_apostolic_library():
    tool = WikipediaTool()
    query = "Apostolic Library"
    language = LanguageAlpha2("en")

    results = await tool.search_titles(query, language)

    # Verify we got a list of results
    assert isinstance(results, list)
    assert len(results) > 0

    # Verify that 'Vatican Library' is in the results
    assert "Vatican Library" in results, f"Expected 'Vatican Library' in results, got: {results}"


@pytest.mark.asyncio
async def test_search_titles_returns_multiple_results():
    """Test that search returns multiple results up to the limit."""
    tool = WikipediaTool()
    query = "Rome"
    language = LanguageAlpha2("en")

    results = await tool.search_titles(query, language)

    # Verify we got multiple results (up to the limit of 5)
    assert isinstance(results, list)
    assert len(results) > 1
    assert len(results) <= MAX_RESULTS_PER_QUERY


@pytest.mark.asyncio
async def test_search_titles_empty_query():
    """Test that search handles empty query gracefully."""
    tool = WikipediaTool()
    query = ""
    language = LanguageAlpha2("en")

    results = await tool.search_titles(query, language)

    # Should return empty list or handle gracefully
    assert isinstance(results, list)
    assert len(results) == 0


@pytest.mark.asyncio
async def test_get_page_content():
    tool = WikipediaTool()
    query = "Rome"
    language = LanguageAlpha2("en")

    titles = await tool.search_titles(query, language)

    content = await tool.get_page_content(titles[0], language)
    assert isinstance(content, str)
    assert len(content) > 0

    assert "Rome" in content
    assert "Italy" in content
    assert "capital" in content.lower()
