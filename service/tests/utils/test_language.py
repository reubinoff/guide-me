"""Tests for language code conversion utilities."""

from pydantic_extra_types.language_code import LanguageAlpha2

from service.utils.language import language_alpha2_to_google_code


def test_hebrew_remains_he() -> None:
    """Test that Hebrew ISO code 'he' remains 'he' for New Places API."""
    language = LanguageAlpha2("he")
    result = language_alpha2_to_google_code(language)
    assert result == "he"


def test_legacy_iw_converts_to_he() -> None:
    """Test that Legacy Hebrew code 'iw' converts to Standard 'he'."""
    language = LanguageAlpha2("iw")
    result = language_alpha2_to_google_code(language)
    assert result == "he"


def test_indonesian_converts_to_in() -> None:
    """Test that Indonesian ISO code 'id' converts to Google's 'in'."""
    language = LanguageAlpha2("id")
    result = language_alpha2_to_google_code(language)
    assert result == "in"


def test_yiddish_converts_to_ji() -> None:
    """Test that Yiddish ISO code 'yi' converts to Google's 'ji'."""
    language = LanguageAlpha2("yi")
    result = language_alpha2_to_google_code(language)
    assert result == "ji"


def test_javanese_converts_to_jw() -> None:
    """Test that Javanese ISO code 'jv' converts to Google's 'jw'."""
    language = LanguageAlpha2("jv")
    result = language_alpha2_to_google_code(language)
    assert result == "jw"


def test_standard_languages_remain_unchanged() -> None:
    """Test that standard ISO codes pass through unchanged."""
    test_cases = [
        ("en", "en"),  # English
        ("es", "es"),  # Spanish
        ("fr", "fr"),  # French
        ("de", "de"),  # German
        ("ja", "ja"),  # Japanese
        ("ko", "ko"),  # Korean
        ("zh", "zh"),  # Chinese
        ("ar", "ar"),  # Arabic
        ("ru", "ru"),  # Russian
        ("pt", "pt"),  # Portuguese
    ]

    for iso_code, expected_google_code in test_cases:
        language = LanguageAlpha2(iso_code)
        result = language_alpha2_to_google_code(language)
        assert result == expected_google_code, f"Expected {iso_code} to remain {expected_google_code}, got {result}"
