#!/usr/bin/env python3


"""
Implementation of a class to read blog's metadata.
"""

import argparse
import os
import re
from collections import Counter
from functools import partial
from dataclasses import dataclass, field, replace

import jinja2

from bloget import routing, utils


@dataclass
class BlogMetadata:  # pylint: disable=too-many-instance-attributes
    """
    A class of a container with information about a blog to build.
    """

    paths: dict[str, str]
    settings: dict[str, str]
    language: dict[str, str]
    stacks: dict[str, str]
    tags: dict[str, str]
    templates: jinja2.Environment
    current_language: str = ""
    explicit_language: bool = False
    available_routes: dict[str, set[str]] = field(default_factory=dict)

    @property
    def languages(self) -> tuple[str, str]:
        """The primary and secondary language codes."""
        return self.settings["language_code"], self.settings["mirror_language_code"]

    def route(self, path: str) -> str:
        """Public path in this build's language and URL style."""
        return routing.localize(path, self.current_language, self.explicit_language)

    def url(self, path: str) -> str:
        """Absolute URL of a logical page path."""
        return routing.url(self.settings["url"], self.route(path))

    def canonical_url(self, path: str, language: str | None = None) -> str:
        """Primary language uses unprefixed canonical URLs."""
        language = language or self.current_language
        return routing.url(
            self.settings["url"],
            routing.localize(path, language, language != self.languages[0]),
        )

    def sort_stacks_by_usage(self, projects: list) -> None:
        """
        Sorts self.stacks in descending order by how often a stack appears in projects' metadata.
        """
        usage = Counter()

        for project in projects:
            project_stacks = project.metadata.stacks or []
            usage.update(set(project_stacks))

        original_index = {
            k: i for i, k in enumerate(self.stacks.keys())
        }  # Stable sort if usage is equal

        sorted_items = sorted(
            self.stacks.items(),
            key=lambda kv: (-usage.get(kv[0], 0), original_index[kv[0]]),
        )

        self.stacks = dict(sorted_items)

    def sort_tags_by_usage(self, notes: list) -> None:
        """
        Sorts self.tags in descending order by how often a tag appears in notes' metadata.
        """
        usage = Counter()

        for note in notes:
            note_tags = note.metadata.tags or []
            usage.update(set(note_tags))

        original_index = {
            k: i for i, k in enumerate(self.tags.keys())
        }  # Stable sort if usage is equal

        sorted_items = sorted(
            self.tags.items(),
            key=lambda kv: (-usage.get(kv[0], 0), original_index[kv[0]]),
        )

        self.tags = dict(sorted_items)


def get_metadata(arguments: argparse.Namespace) -> BlogMetadata:
    """
    Returns a container with information about a blog to build.
    """

    paths = _get_paths(arguments)

    settings = _get_settings(arguments, paths)
    _check_settings(settings)
    localized_paths = dict(
        paths, metadata=os.path.join(paths["metadata"], settings["language_code"])
    )
    language = _get_language(localized_paths)
    stacks = _get_stacks(localized_paths)
    tags = _get_tags(localized_paths)

    templates = _get_templates(paths)
    templates.globals["site_url"] = partial(routing.url, settings["url"])

    return BlogMetadata(
        paths,
        settings,
        language,
        stacks,
        tags,
        templates,
        current_language=settings["language_code"],
    )


def for_language(metadata: BlogMetadata, language: str, explicit: bool) -> BlogMetadata:
    """Load independent dictionaries for one language's rendering context."""
    paths = dict(
        metadata.paths, metadata=os.path.join(metadata.paths["metadata"], language)
    )
    return replace(
        metadata,
        language=_get_language(paths),
        stacks=_get_stacks(paths),
        tags=_get_tags(paths),
        current_language=language,
        explicit_language=explicit,
    )


def _check_settings(settings: dict[str, str]) -> None:
    for key in ("language_code", "mirror_language_code"):
        value = settings.get(key)
        if not isinstance(value, str) or not re.fullmatch(
            r"[a-z]{2,3}(?:-[A-Za-z0-9]+)*", value
        ):
            utils.raise_error(
                f"Invalid language code in settings.yaml: {key}={value!r}"
            )
    if settings["language_code"] == settings["mirror_language_code"]:
        utils.raise_error("The two language codes in settings.yaml must differ.")
    if not isinstance(settings.get("url"), str) or not settings["url"].startswith(
        ("https://", "http://")
    ):
        utils.raise_error("settings.yaml must contain an absolute http(s) URL.")
    settings["url"] = settings["url"].rstrip("/")
    if "mirror_url" in settings:
        utils.raise_error("Remove obsolete mirror_url from settings.yaml.")


def _get_templates(paths: dict[str, str]) -> jinja2.Environment:
    """
    Returns template of a blog.
    """

    # Escaping is on for every template, including the XML ones. A template
    # which needs a value as is (a page's HTML, for instance) has to ask for
    # it explicitly, by the "safe" filter.

    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(searchpath=paths["templates"]),
        autoescape=True,
    )


def _get_paths(arguments: argparse.Namespace) -> dict[str, str]:
    """
    Returns paths to various directories required to generate.
    """

    paths = {
        "metadata": getattr(arguments, "metadata", None),
        "pages": getattr(arguments, "pages", None),
        "public": getattr(arguments, "public", None),
        "templates": getattr(arguments, "templates", None),
        "output": getattr(arguments, "output", None),
    }

    missing = sorted(name for name, path in paths.items() if not path)

    if missing:
        arguments_list = ", ".join(f"--{name}" for name in missing)
        utils.raise_error(f"Path arguments are not specified: {arguments_list}")

    return {name: str(path) for name, path in paths.items()}


def _get_settings(
    arguments: argparse.Namespace, paths: dict[str, str]
) -> dict[str, str]:
    """
    Returns settings of a blog.
    """

    metadata_path = _get_metadata_path(paths)
    settings_file_path = os.path.join(metadata_path, "settings.yaml")

    settings = utils.read_yaml_file(settings_file_path)

    url = getattr(arguments, "url", None)

    if url is not None:
        settings["url"] = url

    return settings


def _get_language(paths: dict[str, str]) -> dict[str, str]:
    """
    Returns language of a blog.
    """

    metadata_path = _get_metadata_path(paths)
    language_file_path = os.path.join(metadata_path, "language.yaml")

    language = utils.read_yaml_file(language_file_path)
    required = {
        "full_name",
        "site_title",
        "site_description",
        "notes",
        "notes_description",
        "notes_search_tooltip",
        "projects",
        "projects_description",
        "projects_search_tooltip",
        "projects_grid",
        "projects_list",
        "earlier",
        "later",
        "edit_page",
        "page_404_title",
        "page_404_text",
        "not_found",
        "search",
        "page",
        "of",
        "shown",
        "all",
        "cover",
        "tag",
    }
    invalid = sorted(key for key in required if not isinstance(language.get(key), str))
    months = language.get("months")
    if not isinstance(months, dict) or not all(
        isinstance(months.get(f"{month:02}"), str) for month in range(1, 13)
    ):
        invalid.append("months")
    if invalid:
        utils.raise_error(
            f"Missing or invalid language entries in {language_file_path}: {', '.join(invalid)}"
        )
    return language


def _get_stacks(paths: dict[str, str]) -> dict[str, str]:
    """
    Returns stacks.
    """

    metadata_path = _get_metadata_path(paths)
    file_path = os.path.join(metadata_path, "stacks.yaml")

    return _read_terms(file_path)


def _get_tags(paths: dict[str, str]) -> dict[str, str]:
    """
    Returns tags.
    """

    metadata_path = _get_metadata_path(paths)
    file_path = os.path.join(metadata_path, "tags.yaml")

    return _read_terms(file_path)


def _read_terms(file_path: str) -> dict[str, str]:
    terms = utils.read_yaml_file(file_path)
    if not all(
        isinstance(key, str) and isinstance(value, str) for key, value in terms.items()
    ):
        utils.raise_error(f"Expected string term codes and labels in {file_path}")
    return terms


def _get_metadata_path(paths: dict[str, str]) -> str:
    """
    Returns the path to a folder with metadata.
    """

    return paths["metadata"]
