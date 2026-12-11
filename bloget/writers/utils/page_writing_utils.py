#!/usr/bin/env python3

"""
Common methods which are applicable to both types of pages (texts & notes).
"""

import logging
import os
import typing

from bloget import routing, utils
from bloget.readers import metadata_reader, page_reader


def get_notes(notes: list[page_reader.BlogPage]) -> list[page_reader.BlogPage]:
    """
    Filters notes list, then sorts it.
    """

    return sorted(notes, key=lambda note: note.created, reverse=True)


def copy_page_attachments(page: page_reader.BlogPage, output_folder_path: str) -> None:
    """
    Copies page's attachments to the page build folder.
    """

    if page.attachments:
        for attachment in page.attachments:
            logging.debug('Copying attachment from "%s"', attachment)

            source_file_path = os.path.join(page.folder_path, attachment)
            target_file_path = os.path.join(output_folder_path, attachment)

            utils.copy_file(source_file_path, target_file_path)


def make_index_file(
    file_context: str,
    page: page_reader.BlogPage,
    metadata: metadata_reader.BlogMetadata,
) -> None:
    """
    Makes index.html & copies attachments.
    """

    page_folder_path = os.path.join(metadata.paths["output"], page.path)
    utils.make_folder(page_folder_path)

    file_path = os.path.join(page_folder_path, "index.html")

    utils.make_file(file_path, file_context)

    copy_page_attachments(page, page_folder_path)


def html_template_parameters_for_page(
    page: page_reader.BlogPage, metadata: metadata_reader.BlogMetadata
) -> dict[str, typing.Any]:
    """
    Returns common parameters for page HTML template.
    """

    result = get_html_template_parameters(
        metadata=metadata,
        page_title=page.title,
        page_description=page.description,
        page_path=page.path,
        page_is_editable=True,
    )

    result["page_text"] = page.text
    result["cover"] = page.image("cover.png")

    return result


def get_html_template_parameters(
    metadata: metadata_reader.BlogMetadata,
    page_title: str,
    page_description: str,
    page_path: str,
    page_is_editable: bool,
) -> dict[str, typing.Any]:
    """
    Returns common parameters for HTML templates.
    """

    page_edit_url = _get_page_edit_url(metadata, page_path, page_is_editable)

    logical_path = routing.unlocalize(page_path, metadata.languages)
    other = next(
        code for code in metadata.languages if code != metadata.current_language
    )
    target = logical_path
    available = metadata.available_routes.get(other, set())
    if target not in available:
        target = target.rsplit("/page-", 1)[0]
    if target not in available:
        target = (
            logical_path.split("/", 1)[0]
            if logical_path.split("/", 1)[0] in routing.SECTIONS
            else ""
        )
    return {
        "current_language": metadata.current_language,
        "other_language": other,
        "home_url": metadata.url("").rstrip("/"),
        "notes_url": metadata.url("notes") + "/",
        "projects_url": metadata.url("projects") + "/",
        "rss_url": metadata.url("rss.xml"),
        "notes_json_url": metadata.url("notes.json"),
        "page_source_path": logical_path,
        "canonical_url": metadata.canonical_url(logical_path),
        "alternate_urls": {
            code: metadata.canonical_url(logical_path, code)
            for code in metadata.languages
            if logical_path in metadata.available_routes.get(code, set())
        },
        "translation_url": routing.url(
            metadata.settings["url"], routing.localize(target, other)
        ),
        "stacks": metadata.stacks,
        "language": metadata.language,
        "settings": metadata.settings,
        "page_title": page_title,
        "page_description": page_description,
        "page_path": page_path,
        "page_edit_url": page_edit_url,
    }


def get_html_template_parameters_for_service_page(
    metadata: metadata_reader.BlogMetadata,
    page_title: str,
    page_path: str,
) -> dict[str, typing.Any]:
    """
    Returns common parameters for HTML templates.
    """

    return get_html_template_parameters(
        metadata=metadata,
        page_title=page_title,
        page_description="",
        page_path=page_path,
        page_is_editable=False,
    )


def _get_page_edit_url(
    metadata: metadata_reader.BlogMetadata, page_path: str, page_is_editable: bool
) -> str:
    """
    Determines if a page can be edited, then makes a link to GitHub.
    """

    result = ""

    if page_is_editable and metadata.settings.get("github_repository"):
        parts = [
            f"https://github.com/{metadata.settings['github_repository']}/edit/main"
        ]

        source_path = routing.unlocalize(page_path, metadata.languages)
        if source_path:
            parts.append(source_path)

        parts.append(f"{metadata.current_language}.md")

        result = routing.url(parts[0], "/".join(parts[1:]))

    return result
