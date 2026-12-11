#!/usr/bin/env python3

"""
Implementation of a class to read blog's data.
"""

import os
from dataclasses import dataclass

from bloget import constants, utils
from bloget.readers import metadata_reader, page_reader


@dataclass
class BlogPages:
    """
    A container with blog's data to build.
    """

    texts: list[page_reader.BlogPage]
    notes: list[page_reader.BlogPage]
    projects: list[page_reader.BlogPage]


def _drop_drafts(pages: list[page_reader.BlogPage]) -> None:
    pages[:] = [p for p in pages if "draft" not in (p.metadata.options or [])]


def get_pages(
    blog_metadata: metadata_reader.BlogMetadata, include_drafts: bool = False
) -> BlogPages:
    """
    Returns a container with blog's pages (texts & notes) to build.
    """

    texts: list[page_reader.BlogPage] = []
    notes: list[page_reader.BlogPage] = []
    projects: list[page_reader.BlogPage] = []

    pages_path = blog_metadata.paths["pages"]

    notes_path = _notes_path(pages_path)
    projects_path = _projects_path(pages_path)

    for directory, files in source_directories(blog_metadata):
        if f"{blog_metadata.current_language}.md" in files:
            is_note = directory.startswith(notes_path + os.sep)
            is_project = directory.startswith(projects_path + os.sep)

            page = page_reader.get_page(directory, blog_metadata)

            if is_note:
                notes.append(page)
            elif is_project:
                projects.append(page)
            else:
                texts.append(page)

    blog_metadata.sort_tags_by_usage(notes)
    blog_metadata.sort_stacks_by_usage(projects)

    if not include_drafts:
        _drop_drafts(texts)
        _drop_drafts(notes)
        _drop_drafts(projects)

    return BlogPages(texts, notes, projects)


def _notes_path(pages_path: str) -> str:
    return os.path.join(pages_path, constants.NOTES_FOLDER_NAME)


def _projects_path(pages_path: str) -> str:
    return os.path.join(pages_path, constants.PROJECTS_FOLDER_NAME)


def source_directories(metadata: metadata_reader.BlogMetadata):
    """Walk content, excluding hidden directories and build inputs/outputs."""
    excluded = {
        os.path.abspath(metadata.paths[key])
        for key in ("output", "public", "templates", "metadata")
    }
    for directory, children, files in os.walk(metadata.paths["pages"]):
        children[:] = sorted(
            child
            for child in children
            if not child.startswith(".")
            and child not in {"node_modules", "__pycache__"}
            and not os.path.exists(os.path.join(directory, child, ".git"))
            and not os.path.isfile(os.path.join(directory, child, "pyvenv.cfg"))
            and os.path.abspath(os.path.join(directory, child)) not in excluded
        )
        yield directory, files


def validate_sources(metadata: metadata_reader.BlogMetadata) -> None:
    """Require both translations, even for drafts, before touching the output."""
    missing = []
    for directory, files in source_directories(metadata):
        names = [f"{language}.md" for language in metadata.languages]
        if "index.md" in files:
            utils.raise_error(
                f"Obsolete source file: {os.path.join(directory, 'index.md')}"
            )
        relative = os.path.relpath(directory, metadata.paths["pages"])
        content_directory = relative == "." or (
            bool(files) and os.path.dirname(relative) in {"notes", "projects"}
        )
        if not content_directory and not any(name in files for name in names):
            continue
        missing.extend(
            os.path.join(directory, name) for name in names if name not in files
        )
        if all(name in files for name in names):
            sources = [
                utils.read_markdown_with_frontmatter(os.path.join(directory, name))[0]
                for name in names
            ]
            for name, source in zip(names, sources):
                options = source.get("options")
                if options is None:
                    options = []
                if not isinstance(options, list) or not all(
                    isinstance(item, str) for item in options
                ):
                    utils.raise_error(
                        f"Invalid options list in {os.path.join(directory, name)}"
                    )
            if (
                len({"draft" in (source.get("options") or []) for source in sources})
                != 1
            ):
                utils.raise_error(
                    f"Translations must have the same draft status: {directory}"
                )
    if missing:
        utils.raise_error("Missing translations:\n" + "\n".join(missing))
