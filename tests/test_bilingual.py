"""Integration checks for bilingual builds and validation before output cleanup."""

# Fixture dictionaries intentionally do not reuse the production validation schema.
# pylint: disable=duplicate-code

import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
import yaml

from bloget import builder
from bloget.readers import metadata_reader
from bloget.readers.utils.content_parsing_utils import get_internal_link

REPOSITORY = Path(__file__).resolve().parents[1]


class BilingualBuildTests(unittest.TestCase):  # pylint: disable=too-many-public-methods
    """Use small real sites to exercise readers, writers and templates together."""

    def setUp(self):
        # addCleanup also runs when setUp or a test fails.
        self.temporary = (
            tempfile.TemporaryDirectory(  # pylint: disable=consider-using-with
                dir=os.environ.get("BLOGET_TEST_TMP")
            )
        )
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.output = self.root / "output"
        self.public = self.root / "public"
        self.public.mkdir()
        self.settings = {
            "url": "https://example.test",
            "language_code": "ru",
            "mirror_language_code": "en",
            "github_repository": "owner/content",
        }
        for code in ("ru", "en"):
            language = {
                key: f"{code}-{key}"
                for key in (
                    "site_title",
                    "site_description",
                    "full_name",
                    "notes",
                    "notes_description",
                    "notes_search_tooltip",
                    "projects",
                    "projects_description",
                    "projects_search_tooltip",
                    "projects_grid",
                    "projects_list",
                    "search",
                    "tag",
                    "shown",
                    "all",
                    "cover",
                    "not_found",
                    "page",
                    "of",
                    "earlier",
                    "later",
                    "edit_page",
                    "page_404_title",
                    "page_404_text",
                )
            }
            language["months"] = {
                f"{month:02}": f"{code}-month" for month in range(1, 13)
            }
            for name, value in (
                ("language", language),
                ("tags", {"test": code + "-tag"}),
                ("stacks", {"python": code + "-stack"}),
            ):
                self.write_yaml(f".metadata/{code}/{name}.yaml", value)
        self.write_yaml(".metadata/settings.yaml", self.settings)
        self.page("", body="[Note](/notes/example/)")
        self.page("about", body="[Home](/)")
        self.page(
            "notes/example",
            body="[Other](/notes/second/?q=1#anchor) ![Image](image.png)",
            tags=["test"],
        )
        self.page("notes/second", tags=["test"])
        self.page("projects/example", stacks=["python"])
        (self.source / "notes/example/image.png").write_bytes(b"shared image")
        for code in ("ru", "en"):
            (self.source / f"projects/example/cover-{code}.png").write_bytes(
                code.encode()
            )
            (self.source / f"projects/example/thumbnail-{code}.png").write_bytes(
                code.encode()
            )
        self.arguments = argparse.Namespace(
            pages=str(self.source),
            metadata=str(self.source / ".metadata"),
            output=str(self.output),
            public=str(self.public),
            templates=str(REPOSITORY / "templates"),
            url=None,
            include_drafts=False,
            webserver=False,
        )

    def write_yaml(self, path, value):
        """Write fixture metadata."""
        target = self.source / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(yaml.safe_dump(value, allow_unicode=True), encoding="utf-8")

    def page(self, path, body="", **fields):
        """Create a translation pair with recognizable titles and body markers."""
        folder = self.source / path
        folder.mkdir(parents=True, exist_ok=True)
        for code in ("ru", "en"):
            data = {
                "title": f"{code}-{path or 'home'}",
                "description": f"{code}-description",
                "created": "2025-01-01",
                **fields,
            }
            # YAML dates are intentionally represented as dates in real source files.
            frontmatter = yaml.safe_dump(data).replace("'2025-01-01'", "2025-01-01")
            (folder / f"{code}.md").write_text(
                f"---\n{frontmatter}---\n{code}-body {body}", encoding="utf-8"
            )

    def html(self, path):
        """Read an emitted document."""
        return BeautifulSoup(
            (self.output / path).read_text(encoding="utf-8-sig"), "html.parser"
        )

    def assert_rejected_without_clearing(self, expected):
        """An invalid input must leave the preceding output intact."""
        self.output.mkdir(exist_ok=True)
        previous_output_file = self.output / "sentinel.txt"
        previous_output_file.write_text("previous build", encoding="utf-8")
        with self.assertLogs(level="CRITICAL") as messages, self.assertRaises(
            SystemExit
        ):
            builder.build_blog(self.arguments)
        self.assertIn(expected, "\n".join(messages.output))
        self.assertEqual(
            previous_output_file.read_text(encoding="utf-8"), "previous build"
        )

    def test_routes_interface_search_and_feed(self):
        """All URL forms use matching content, navigation and search data."""
        builder.build_blog(self.arguments)
        for code, segment in (("ru", ""), ("ru", "ru/"), ("en", "en/")):
            for path in (
                f"{segment}index.html",
                f"{segment}about/index.html",
                f"notes/{segment}example/index.html",
                f"projects/{segment}example/index.html",
                f"notes/{segment}tags/test/index.html",
                f"projects/{segment}stacks/python/index.html",
            ):
                self.assertEqual(self.html(path).html["lang"], code, path)
            note = self.html(f"notes/{segment}example/index.html")
            self.assertIn(f"{code}-body", note.get_text())
            self.assertIn(f"/notes/{segment}second/?q=1#anchor", str(note))
            self.assertIn(f"/edit/main/notes/example/{code}.md", str(note))
            self.assertIn(f"/notes/{segment}example/image.png", str(note))
            self.assertFalse(
                (self.output / f"notes/{segment}example/{code}.md").exists()
            )
            projects = str(self.html(f"projects/{segment}index.html"))
            self.assertIn(f"thumbnail-{code}.png", projects)
            self.assertIn(
                f"cover-{code}.png",
                str(self.html(f"projects/{segment}example/index.html")),
            )
            payload = json.loads(
                (self.output / f"{segment}notes.json").read_text(encoding="utf-8-sig")
            )
            self.assertEqual(len(payload), 2)
            self.assertTrue(all(f"{code}-body" in item["text"] for item in payload))
            feed = ET.parse(self.output / f"{segment}rss.xml")
            self.assertEqual(feed.findtext("channel/language"), code)
            expected_guid = "note-example" + ("-en" if code == "en" else "")
            self.assertEqual(feed.findtext("channel/item/guid"), expected_guid)
        self.assertEqual(
            self.html("ru/about/index.html").find("link", rel="canonical")["href"],
            "https://example.test/about",
        )
        sitemap = ET.parse(self.output / "sitemap.xml")
        locations = [element.text for element in sitemap.findall("{*}url/{*}loc")]
        self.assertEqual(len(locations), 10)
        self.assertIn("https://example.test/projects/en/example", locations)
        self.assertNotIn("https://example.test/ru/about", locations)
        error = str(self.html("404.html"))
        self.assertIn("window.location.pathname", error)
        self.assertIn("en-page_404_title", error)
        self.assertIn("ru-page_404_title", error)

    def test_primary_language_is_configurable(self):
        """The primary language is not hardcoded to Russian."""
        self.settings.update(language_code="en", mirror_language_code="ru")
        self.write_yaml(".metadata/settings.yaml", self.settings)
        builder.build_blog(self.arguments)
        self.assertEqual(self.html("notes/example/index.html").html["lang"], "en")
        self.assertEqual(self.html("notes/ru/example/index.html").html["lang"], "ru")
        self.assertEqual(
            self.html("en/about/index.html").find("link", rel="canonical")["href"],
            "https://example.test/about",
        )

    def test_missing_translation_in_draft_stops_build(self):
        """Even excluded drafts must have both source files."""
        self.page("projects/draft", options=["draft"])
        (self.source / "projects/draft/en.md").unlink()
        self.assert_rejected_without_clearing(str(self.source / "projects/draft/en.md"))

    def test_missing_primary_translation_stops_build(self):
        """An orphaned secondary translation is rejected too."""
        (self.source / "notes/example/ru.md").unlink()
        self.assert_rejected_without_clearing(str(self.source / "notes/example/ru.md"))

    def test_both_missing_translations_are_reported(self):
        """An attachment-only note directory is not silently discarded."""
        for code in ("ru", "en"):
            (self.source / f"notes/example/{code}.md").unlink()
        self.assert_rejected_without_clearing(str(self.source / "notes/example/en.md"))

    def test_root_edit_links_do_not_have_empty_path_segments(self):
        """Explicit home aliases still point at a source in the repository root."""
        builder.build_blog(self.arguments)
        for code in ("ru", "en"):
            page = str(self.html(f"{code}/index.html"))
            self.assertIn(f"https://github.com/owner/content/edit/main/{code}.md", page)
            self.assertNotIn("edit/main//", page)
        self.assertNotIn("https://example.test//", str(self.html("404.html")))

    def test_relative_cross_section_links_and_public_assets(self):
        """Language comes after the section even for links from the home page."""
        metadata = metadata_reader.for_language(
            metadata_reader.get_metadata(self.arguments), "en", True
        )
        self.assertEqual(
            get_internal_link("projects/example/", "en", metadata),
            "https://example.test/projects/en/example/",
        )
        self.assertEqual(
            get_internal_link("../second/", "notes/en/example", metadata),
            "https://example.test/notes/en/second/",
        )
        (self.public / "asset.svg").write_text("image", encoding="utf-8")
        self.assertEqual(
            get_internal_link("/asset.svg", "en", metadata),
            "https://example.test/asset.svg",
        )

    def test_drafts_only_published_when_requested(self):
        """Drafts are either omitted in both languages or included in both."""
        self.page("projects/draft", options=["draft"])
        builder.build_blog(self.arguments)
        self.assertFalse((self.output / "projects/en/draft/index.html").exists())
        self.arguments.include_drafts = True
        builder.build_blog(self.arguments)
        self.assertTrue((self.output / "projects/en/draft/index.html").exists())
        self.assertTrue((self.output / "projects/ru/draft/index.html").exists())

    def test_conflicting_draft_status_is_rejected(self):
        """Publication status cannot silently leave a translation unpublished."""
        source = self.source / "notes/example/en.md"
        source.write_text(
            source.read_text(encoding="utf-8").replace(
                "---\n", "---\noptions: [draft]\n", 1
            ),
            encoding="utf-8",
        )
        self.assert_rejected_without_clearing("same draft status")

    def test_route_collision_is_rejected(self):
        """Source pages cannot overwrite generated language aliases."""
        self.page("ru/about")
        self.assert_rejected_without_clearing("Output collision")

    def test_attachment_collision_is_rejected(self):
        """An attachment cannot overwrite a generated HTML file."""
        (self.source / "notes/example/index.html").write_text("bad", encoding="utf-8")
        self.assert_rejected_without_clearing("Output collision")

    def test_malformed_frontmatter_is_rejected(self):
        """Invalid YAML reports the exact file before clearing the output."""
        source = self.source / "notes/example/en.md"
        source.write_text("---\ntitle: [\n---\n", encoding="utf-8")
        self.assert_rejected_without_clearing(str(source))

    def test_special_links_and_explicit_languages(self):
        """External schemes, fragments and explicit language choices survive."""
        metadata = metadata_reader.for_language(
            metadata_reader.get_metadata(self.arguments), "en", True
        )
        for link in (
            "mailto:person@example.test",
            "#anchor",
            "https://external.test/a",
            "//cdn.test/a",
        ):
            self.assertEqual(
                get_internal_link(link, "notes/en/example", metadata), link
            )
        self.assertEqual(
            get_internal_link("/notes/ru/second/?q=1#x", "notes/en/example", metadata),
            "https://example.test/notes/ru/second/?q=1#x",
        )

    def test_home_aliases_have_the_same_content_structure(self):
        """The primary language alias must not introduce an extra heading."""
        builder.build_blog(self.arguments)
        self.assertEqual(
            self.html("index.html").main.get_text(),
            self.html("ru/index.html").main.get_text(),
        )

    def test_absolute_internal_links_follow_the_current_language(self):
        """An absolute URL of this site is still an internal link."""
        metadata = metadata_reader.for_language(
            metadata_reader.get_metadata(self.arguments), "en", True
        )
        self.assertEqual(
            get_internal_link(
                "https://example.test/notes/second/?q=1#x", "notes/en/example", metadata
            ),
            "https://example.test/notes/en/second/?q=1#x",
        )
        self.assertEqual(
            get_internal_link(
                "https://example.test/notes/ru/second/", "notes/en/example", metadata
            ),
            "https://example.test/notes/ru/second/",
        )

    def test_taxonomy_reserved_names_fail_before_cleanup(self):
        """Writer validation must not run for the first time after cleanup."""
        self.page("notes/tags")
        self.assert_rejected_without_clearing("tags")

    def test_public_assets_can_share_a_language_directory(self):
        """A public language folder can coexist with generated language pages."""
        folder = self.public / "en"
        folder.mkdir()
        (folder / "custom.txt").write_text("asset", encoding="utf-8")
        builder.build_blog(self.arguments)
        self.assertEqual(
            (self.output / "en/custom.txt").read_text(encoding="utf-8"), "asset"
        )
        self.assertEqual(self.html("en/index.html").html["lang"], "en")

    def test_nested_projects_keep_their_full_path(self):
        """Card URLs and attachments must use the same path as the project page."""
        self.page("projects/group/nested", stacks=["python"])
        (self.source / "projects/group/nested/thumbnail.png").write_bytes(b"image")
        builder.build_blog(self.arguments)
        projects = str(self.html("projects/en/index.html"))
        self.assertIn('href: "https://example.test/projects/en/group/nested"', projects)
        self.assertTrue(
            (self.output / "projects/en/group/nested/thumbnail.png").exists()
        )
        self.assertFalse((self.output / "projects/en/nested/thumbnail.png").exists())

    def test_invalid_falsy_frontmatter_is_rejected(self):
        """False is not a valid tag list, even though it is falsy."""
        self.page("notes/invalid", tags=False)
        self.assert_rejected_without_clearing("Invalid tags list")

    def test_untranslated_taxonomy_codes_remain_visible(self):
        """Draft stacks absent from the dictionaries must not render empty chips."""
        self.page("projects/unknown-stack", stacks=["fastapi"])
        self.page("notes/unknown-tag", tags=["new-tag"])
        builder.build_blog(self.arguments)
        self.assertIn(
            "fastapi", self.html("projects/en/unknown-stack/index.html").main.get_text()
        )
        self.assertIn('title: "fastapi"', str(self.html("projects/en/index.html")))
        self.assertIn(
            "new-tag", self.html("notes/en/unknown-tag/index.html").main.get_text()
        )

    def test_reserved_url_characters_are_encoded_consistently(self):
        """Navigation, cards and feeds must address files with literal # characters."""
        self.page("notes/hash#note")
        self.page("projects/hash#project")
        builder.build_blog(self.arguments)
        self.assertIn(
            'href="https://example.test/notes/en/hash%23note"',
            str(self.html("notes/en/index.html")),
        )
        self.assertIn(
            'href: "https://example.test/projects/en/hash%23project"',
            str(self.html("projects/en/index.html")),
        )
        links = [
            item.text
            for item in ET.parse(self.output / "en/rss.xml").findall(
                "channel/item/link"
            )
        ]
        self.assertIn("https://example.test/notes/en/hash%23note", links)
        self.assertIn(
            "/edit/main/notes/hash%23note/en.md",
            str(self.html("notes/en/hash#note/index.html")),
        )

    def test_switching_language_on_a_later_tag_page_has_a_valid_target(self):
        """Different per-language tag populations cannot produce a missing page."""
        for number in range(21):
            path = f"notes/extra-{number}"
            self.page(path, tags=["test"])
            source = self.source / path / "en.md"
            source.write_text(
                source.read_text(encoding="utf-8").replace("tags:\n- test", "tags: []"),
                encoding="utf-8",
            )
        builder.build_blog(self.arguments)
        switch = self.html("notes/ru/tags/test/page-2/index.html").select_one(
            'a[title="EN"]'
        )
        self.assertEqual(switch["href"], "https://example.test/notes/en/tags/test")
        self.assertTrue((self.output / "notes/en/tags/test/index.html").exists())


if __name__ == "__main__":
    unittest.main()
