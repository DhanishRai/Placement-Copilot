"""Small, explicit country normalization helpers for provider evidence.

Only ISO 3166-1 alpha-2 mappings verified and needed by the current integration
are added here. Unknown values remain unchanged so callers can fail closed rather
than infer a country.
"""

_ALPHA2_TO_NAME = {
    "IN": "India",
}

_COUNTRY_NAME_ALIASES = {
    "india": "India",
    "canada": "Canada",
    "united states": "United States",
    "united states of america": "United States",
}


def normalize_provider_country(value: str) -> str:
    """Normalize a known provider country code/name and preserve unknown text."""
    normalized = value.strip()
    if not normalized:
        return normalized
    if len(normalized) == 2 and normalized.isalpha():
        return _ALPHA2_TO_NAME.get(normalized.upper(), normalized)
    return _COUNTRY_NAME_ALIASES.get(normalized.casefold(), normalized)


def canonical_country_name(value: str) -> str | None:
    """Return a canonical country name only for explicitly recognized values."""
    normalized = value.strip()
    if not normalized:
        return None
    if len(normalized) == 2 and normalized.isalpha():
        return _ALPHA2_TO_NAME.get(normalized.upper())
    return _COUNTRY_NAME_ALIASES.get(normalized.casefold())


def location_country_components(location: str | None) -> list[str]:
    """Extract recognized country names from comma-delimited location evidence."""
    if not location:
        return []
    result = []
    for component in location.split(","):
        country = canonical_country_name(component)
        if country and country not in result:
            result.append(country)
    return result
