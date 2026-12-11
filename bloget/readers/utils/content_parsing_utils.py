#!/usr/bin/env python3

"""
Content parser for texts & notes.
"""

import html
import logging
import os
import posixpath
from urllib.parse import urlsplit, urlunsplit, unquote

from bs4 import BeautifulSoup
from markdown import markdown

from bloget import routing
from bloget.readers import metadata_reader


def parse(content: str, page_path: str, metadata: metadata_reader.BlogMetadata) -> str:
    """
    Parses a page's content from Markdown to HTML.
    """

    content = _replace_links_to_social_networks(content)
    content = markdown(content, extensions=["fenced_code"])

    return _update_internal_links(content, page_path, metadata)


def _replace_links_to_social_networks(content: str) -> str:
    """
    Replaces links to social networks by applets.
    """

    lines = content.splitlines()

    for index, line in enumerate(lines):
        _replace_github_gist_link(lines, index, line)

        _replace_youtube_link(lines, index, line, "https://www.youtube.com/watch?v=")
        _replace_youtube_link(lines, index, line, "https://youtu.be/")

    return "\n".join(lines)


def _get_link_tail(line: str, marker: str) -> str:
    """
    Returns a part of a link which follows a marker given, without query & fragment.
    """

    tail = line.strip()[len(marker) :]

    for separator in ("?", "&", "#"):
        tail = tail.partition(separator)[0]

    return tail


def _replace_youtube_link(lines: list[str], index: int, line: str, marker: str) -> None:
    """
    Replaces a link to YouTube by its iframe.
    """

    if not line.startswith(marker):
        return

    video_id = _get_link_tail(line, marker)

    if not video_id:
        logging.warning("Unable to get a video ID from the link: %s", line.strip())
        return

    template = (
        '<iframe width="560" height="315" src="https://www.youtube.com/embed/{0}" '
        'frameborder="0" allow="accelerometer; autoplay; encrypted-media; gyroscope; '
        'picture-in-picture" allowfullscreen></iframe> '
    )

    lines[index] = template.format(html.escape(video_id))


def _replace_github_gist_link(lines: list[str], index: int, line: str) -> None:
    """
    Replaces a link to GitHub Gist by its script.
    """

    marker = "https://gist.github.com/"

    if not line.startswith(marker):
        return

    gist = _get_link_tail(line, marker).split("/")

    if len(gist) < 2 or not gist[0] or not gist[1]:
        logging.warning(
            "Unable to get an owner & an ID of a gist from the link: %s", line.strip()
        )
        return

    gist_owner, gist_id = gist[0], gist[1]

    template = '<script src="https://gist.github.com/{0}/{1}.js">{2}</script>'

    lines[index] = template.format(
        html.escape(gist_owner), html.escape(gist_id), "Gist"
    )


def get_internal_link(
    link: str, page_path: str, metadata: metadata_reader.BlogMetadata
) -> str:
    """
    Returns full link to a current page if a link is relative.
    """

    parsed = urlsplit(link)
    path = _site_path(link, metadata.settings["url"])
    if path is None:
        return link
    public_path = _public_path(unquote(path), page_path, metadata)
    result = routing.url(metadata.settings["url"], public_path)
    if path.endswith("/") and not result.endswith("/"):
        result += "/"
    url = urlsplit(result)
    return urlunsplit((url.scheme, url.netloc, url.path, parsed.query, parsed.fragment))


def _site_path(link: str, base: str) -> str | None:
    """Return a site-relative path, leaving external schemes and origins alone."""
    parsed = urlsplit(link)
    if not parsed.scheme and not parsed.netloc:
        return parsed.path or None
    site = urlsplit(base)
    if (
        parsed.scheme not in ("", "http", "https")
        or parsed.netloc.lower() != site.netloc.lower()
    ):
        return None
    prefix = site.path.rstrip("/")
    if prefix and parsed.path != prefix and not parsed.path.startswith(prefix + "/"):
        return None
    return parsed.path[len(prefix) :] or "/"


def _public_path(
    path: str, page_path: str, metadata: metadata_reader.BlogMetadata
) -> str:
    """Resolve page links in the current language and files in their asset folders."""
    if path.startswith("/"):
        logical = path.strip("/")
    else:
        source_page = routing.unlocalize(page_path, metadata.languages)
        logical = posixpath.normpath(posixpath.join(source_page, path)).strip("/")
    explicit = routing.unlocalize(logical, metadata.languages) != logical
    public_file = os.path.join(metadata.paths["public"], *logical.split("/"))
    source_file = os.path.join(metadata.paths["pages"], *logical.split("/"))
    if (
        explicit
        or os.path.isfile(public_file)
        or (path.startswith("/") and os.path.isfile(source_file))
    ):
        return logical
    if os.path.isfile(source_file):
        parent, name = posixpath.split(logical)
        return posixpath.join(metadata.route(parent), name)
    return metadata.route(logical if logical != "." else "")


def _update_internal_links(
    content: str, page_path: str, metadata: metadata_reader.BlogMetadata
) -> str:
    """
    Implementation of a full cycle of updating page's html.
    """

    soup = BeautifulSoup(content, features="html.parser")

    for tag in soup.find_all("img"):
        if tag.get("src"):
            tag["src"] = get_internal_link(tag["src"], page_path, metadata)

    for tag in soup.find_all("a"):
        if not tag.get("href"):
            continue

        tag["target"] = "_blank"
        tag["rel"] = "noopener noreferrer"
        tag["href"] = get_internal_link(tag["href"], page_path, metadata)

    return str(soup)
