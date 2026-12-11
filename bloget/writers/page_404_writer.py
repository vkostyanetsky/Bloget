"""One bilingual 404.html for static hosting, including GitHub Pages."""

import os
from bs4 import BeautifulSoup

from bloget import utils
from bloget.writers.utils import page_writing_utils


def _parameters(metadata):
    result = page_writing_utils.get_html_template_parameters(
        metadata, metadata.language["page_404_title"], "", "404.html", False
    )
    result["alternate_urls"] = {}
    result["translation_url"] = ""
    return result


def write_page_404(contexts) -> None:
    """Embed both localized bodies; a short script chooses by the requested URL."""
    metadata = contexts[0]
    template = metadata.templates.get_template("404.jinja")
    versions = {}
    for context in contexts[1:]:
        html = template.render(_parameters(context))
        body = BeautifulSoup(html, "html.parser").body
        versions[context.current_language] = {
            "title": context.language["page_404_title"],
            "rss_url": context.url("rss.xml"),
            "rss_title": context.language["site_title"],
            "body": body.decode_contents(),
        }
    parameters = _parameters(metadata)
    parameters["error_versions"] = versions
    utils.make_file(
        os.path.join(metadata.paths["output"], "404.html"), template.render(parameters)
    )
