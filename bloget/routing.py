"""Public paths for a language, independent of source directory names."""

from urllib.parse import quote

SECTIONS = {"notes", "projects"}


def localize(path: str, language: str, explicit: bool = True) -> str:
    """Insert the language after a section, or before an ordinary page path."""
    path = path.strip("/")
    if not explicit:
        return path
    head, separator, tail = path.partition("/")
    if head in SECTIONS:
        return f"{head}/{language}" + (f"/{tail}" if separator else "")
    return f"{language}/{path}" if path else language


def unlocalize(path: str, languages: tuple[str, str]) -> str:
    """Remove an explicitly selected language from a public path."""
    parts = path.strip("/").split("/")
    position = 1 if parts[0] in SECTIONS else 0
    if len(parts) > position and parts[position] in languages:
        del parts[position]
    return "/".join(parts)


def url(base: str, path: str) -> str:
    """Encode a public path without encoding its separators."""
    return base.rstrip("/") + "/" + quote(path.strip("/"), safe="/")
