# Language Code Conversion for Google APIs

## Overview

Google APIs sometimes use non-standard language codes that differ from the ISO 639-1 standard. This guide explains how to properly convert between the two formats.

## The Problem

When working with `LanguageAlpha2` (ISO 639-1 standard) and Google APIs, you'll encounter some mismatches. Google uses legacy BCP-47 codes for backward compatibility in some APIs, but newer APIs (like Places API New) support standard codes.

| Language   | ISO 639-1 | Google Code | Notes |
|-----------|-----------|-------------|-------|
| Hebrew    | `he`      | `he`        | Places API (New) uses `he`. Legacy APIs used `iw`. Code handles `iw` -> `he` mapping. |
| Indonesian| `id`      | `in`        | Legacy APIs use `in`. |
| Yiddish   | `yi`      | `ji`        | Legacy APIs use `ji`. |
| Javanese  | `jv`      | `jw`        | Legacy APIs use `jw`. |

Most other languages use the same code in both standards.

**Reference:** [Google Maps Platform Language Support](https://developers.google.com/maps/faq#languagesupport)

## The Solution

Use the `language_alpha2_to_google_code()` utility function to convert ISO 639-1 codes to Google-compatible codes:

```python
from pydantic_extra_types.language_code import LanguageAlpha2
from service.utils.language import language_alpha2_to_google_code

# Example 1: Hebrew (Updated for New Places API)
language = LanguageAlpha2("he")
google_code = language_alpha2_to_google_code(language)
print(google_code)  # Output: "he"

# Example 2: English (no conversion needed)
language = LanguageAlpha2("en")
google_code = language_alpha2_to_google_code(language)
print(google_code)  # Output: "en"

# Example 3: Using with Google Places API
coordinates = Coordinates(latitude=32.0853, longitude=34.7818)  # Tel Aviv
language = LanguageAlpha2("he")

# Convert before calling Google API
google_language = language_alpha2_to_google_code(language)
places_service = GoogleMapsService()
result = await places_service.find_nearby_places(
    coordinates=coordinates,
    language_code=google_language  # Pass "he"
)
```

## Usage in the Codebase

### When to Use

Always use this conversion when:
- Calling Google Places API with a language parameter
- Calling Google Geocoding API with a language parameter
- Passing language codes to any Google API endpoint

### When NOT to Use

Do NOT use this conversion when:
- Storing language codes in the database (use ISO 639-1)
- Returning language codes in API responses (use ISO 639-1)
- Working with non-Google services (they likely use ISO 639-1)

## Implementation Details

The conversion is implemented in `src/service/utils/language.py`:

```python
def language_alpha2_to_google_code(language: LanguageAlpha2) -> str:
    """Convert ISO 639-1 language code to Google's language code format."""
    # Handles the special cases: iw->he, id->in, yi->ji
    # he->he (passes through for New Places API)
    # All other codes pass through unchanged
```

## Testing

Tests are available in `tests/utils/test_language.py` to verify the conversion works correctly for both special cases and standard language codes.
