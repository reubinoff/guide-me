"""Language code conversion utilities for Google APIs."""

from pydantic_extra_types.language_code import LanguageAlpha2

# Google uses some non-standard language codes that differ from ISO 639-1
# These are legacy BCP-47 codes that Google APIs still use for backward compatibility
# Reference: https://developers.google.com/maps/faq#languagesupport
#
# Mapping from ISO 639-1 to Google's language codes
_ISO_TO_GOOGLE_CODES: dict[str, str] = {
    # "he": "iw",  # Hebrew - Google Places API (New) uses 'he', legacy code 'iw' causes issues
    "id": "in",  # Indonesian - Some Google APIs use legacy code 'in' instead of ISO 639-1 'id'
    "yi": "ji",  # Yiddish - Google uses legacy code 'ji' instead of ISO 639-1 'yi'
    "jv": "jw",  # Javanese - Google uses legacy code 'jw' instead of ISO 639-1 'jv'
}


def language_alpha2_to_google_code(language: LanguageAlpha2) -> str:
    """Convert ISO 639-1 language code to Google's language code format.

    Google uses some non-standard language codes that differ from the ISO 639-1 standard.
    This function handles the conversion for those special cases.

    Args:
        language: ISO 639-1 language code (e.g., 'he', 'en', 'fr')

    Returns:
        Google-compatible language code (e.g., 'iw', 'en', 'fr')
    """
    iso_code = str(language)
    return _ISO_TO_GOOGLE_CODES.get(iso_code, iso_code)
