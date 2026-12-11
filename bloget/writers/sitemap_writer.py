"""A single sitemap with canonical URLs and translation relationships."""

import os

from bloget import utils


def write_sitemap(builds) -> None:
    """Emit each published translation once, including project pages."""
    metadata = builds[0][0]
    translations = {}
    for context, pages in builds[1:]:
        for page in pages.texts + pages.notes + pages.projects:
            if "no-sitemap" not in page.options:
                translations.setdefault(page.source_path, {})[
                    context.current_language
                ] = (context.canonical_url(page.source_path), page.created)
    links = []
    for languages in translations.values():
        for location, created in languages.values():
            links.append(
                {
                    "loc": location,
                    "lastmod": created.strftime("%Y-%m-%d"),
                    "alternates": {code: value[0] for code, value in languages.items()},
                }
            )
    text = metadata.templates.get_template("sitemap.jinja").render(links=links)
    utils.make_file(os.path.join(metadata.paths["output"], "sitemap.xml"), text)
