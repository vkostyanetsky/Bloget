"""Validate the complete output manifest before removing a previous build."""

import os

from bloget import utils
from bloget.writers.notes_list_writer import LIST_SIZE
from bloget.writers.utils import taxonomy_utils as taxonomy


def page_routes(pages, metadata):
    """List logical HTML paths, retaining duplicates for collision detection."""
    routes = [page.source_path for page in pages.texts + pages.notes + pages.projects]
    note_lists = [("notes", pages.notes)]
    for tag in taxonomy.get_used_terms(
        pages.notes, metadata.tags, taxonomy.get_note_tags
    ):
        note_lists.append(
            (
                f"notes/tags/{tag}",
                taxonomy.get_pages_by_term(pages.notes, tag, taxonomy.get_note_tags),
            )
        )
    for path, notes in note_lists:
        routes.append(path)
        routes.extend(
            f"{path}/page-{number}"
            for number in range(
                2, max(1, (len(notes) + LIST_SIZE - 1) // LIST_SIZE) + 1
            )
        )
    routes.append("projects")
    routes.extend(
        f"projects/stacks/{stack}"
        for stack in taxonomy.get_used_terms(
            pages.projects, metadata.stacks, taxonomy.get_project_stacks
        )
    )
    return routes


def validate(builds):
    """Check HTML, service files, assets and directory/file collisions together."""
    output_files = {}

    def add(path, owner):
        key = path.replace("\\", "/").strip("/").casefold()
        if key in output_files:
            utils.raise_error(
                f"Output collision at {path}: {output_files[key]} and {owner}"
            )
        output_files[key] = owner

    for metadata, pages in builds:
        taxonomy.check_folder_names_are_free(pages.notes, "tags", "notes")
        taxonomy.check_folder_names_are_free(pages.projects, "stacks", "projects")
        routes = page_routes(pages, metadata)
        metadata.available_routes[metadata.current_language] = set(routes)
        for path in routes:
            add(metadata.route(path) + "/index.html", f"page {path}")
        for page in pages.texts + pages.notes + pages.projects:
            for attachment in page.attachments:
                add(page.path + "/" + attachment, page.folder_path)
        for name in ("notes.json", "rss.xml"):
            add(metadata.route(name), name)

    metadata = builds[0][0]
    for name in ("404.html", "sitemap.xml", "robots.txt"):
        add(name, "service file")
    for directory, _, files in os.walk(metadata.paths["public"]):
        for name in files:
            add(
                os.path.relpath(
                    os.path.join(directory, name), metadata.paths["public"]
                ),
                "public asset",
            )
    for path in output_files:
        parts = path.split("/")
        for end in range(1, len(parts)):
            if "/".join(parts[:end]) in output_files:
                utils.raise_error(f"File/directory collision at {path}")
