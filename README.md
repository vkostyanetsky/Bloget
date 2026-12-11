# Bloget 💬 📃 📢 
 
[![pylint](https://github.com/vkostyanetsky/BlogBuilder/actions/workflows/pylint.yml/badge.svg)](https://github.com/vkostyanetsky/BlogBuilder/actions/workflows/pylint.yml) [![black](https://github.com/vkostyanetsky/BlogBuilder/actions/workflows/black.yml/badge.svg)](https://github.com/vkostyanetsky/BlogBuilder/actions/workflows/black.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

This script generates a bilingual static site from one content repository.

Since I made it for personal use, I didn't write detailed usage instructions. If you have any questions, feel free to contact me.

## 🙂 How to use?

Clone the repo first.

### Build Tailwind CSS

From the repository root:

```bash
npm install
npm run tailwind:build
```

> [!tip]
> You can run `npm run tailwind:watch` while developing.

### Install Bloget into a virtual environment

Create and activate a virtual environment, then install Bloget from the local repository folder.

From the Bloget repository root (`C:\Blog\Bloget`):

```bash
py -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -e .
```

If the repository is moved, run `python -m pip install -e .` again from its
new location, using the same virtual environment. Editable installations retain
the original absolute source path. Check the installation from the content folder
with `python -m bloget --help`.

The bundled VS Code build task runs from the Bloget workspace folder and passes
the sibling `kostyanetsky.ru` content and metadata paths explicitly.

### Build the blog and run a local web server

Assume:

- Bloget repo: `C:\Blog\Bloget`
- Input content: `C:\Blog\Input`
- Output folder: `C:\Blog\Output`

Run:

```bash
cd C:\Blog\Input
bloget build `
    --url=http://localhost:8085 `
    --output=C:\Blog\Output `
    --public=C:\Blog\Bloget\public `
    --templates=C:\Blog\Bloget\templates `
    --webserver
```

## Content and languages

The content repository contains a single `.metadata/settings.yaml`:

```yaml
url: https://example.com
language_code: ru
mirror_language_code: en
github_repository: owner/content
```

`mirror_language_code` identifies the second language on the same site. There
is no `mirror_url`. Store `language.yaml`, `tags.yaml` and `stacks.yaml` under
`.metadata/ru/` and `.metadata/en/`.

Each page directory contains both `ru.md` and `en.md`, including the repository
root (the home page), `notes/<slug>/` and `projects/<slug>/`. Each file has its
own YAML frontmatter (`title`, `description`, `created`, optional `tags`,
`stacks`, `options`) followed by Markdown. The old `index.md` format is rejected.

Both translations are mandatory even for drafts. They must agree on the `draft`
option; `--include-drafts` publishes both versions together. Empty strings for
the title and description are allowed in unfinished drafts. Missing translations,
invalid frontmatter and output path collisions abort the build before the previous
output is cleared; diagnostics identify the offending files.

| Page | Primary language | Explicit primary | Second language |
| --- | --- | --- | --- |
| Home | `/` | `/ru/` | `/en/` |
| Text | `/about/` | `/ru/about/` | `/en/about/` |
| Note | `/notes/example/` | `/notes/ru/example/` | `/notes/en/example/` |
| Project | `/projects/example/` | `/projects/ru/example/` | `/projects/en/example/` |
| Notes | `/notes/` | `/notes/ru/` | `/notes/en/` |
| Tag | `/notes/tags/python/` | `/notes/ru/tags/python/` | `/notes/en/tags/python/` |

Project lists and stack filters follow the same section/language pattern.
Pagination adds `/page-2/`, etc. The primary language's unprefixed URLs are
canonical; language aliases also contain complete HTML. Menu links, adjacent
notes and internal page links retain the current language. Explicit language
links (such as `/notes/ru/example/`) retain their requested language.

Place attachments beside the Markdown files. Shared files keep one filename;
different language-specific files can use names such as `image-ru.png` and
`image-en.png`, referenced from the corresponding Markdown. The generator copies
attachments to all emitted versions of their page and never publishes the source
Markdown. Project templates prefer `cover-<language>.png` and
`thumbnail-<language>.png`, falling back to shared `cover.png` and `thumbnail.png`.
Missing project images are omitted.

Each language gets its own search data (`/ru/notes.json`, `/en/notes.json`) and
RSS feed (`/ru/rss.xml`, `/en/rss.xml`). `/notes.json` and `/rss.xml` serve the
primary language. Project search data is embedded in the corresponding language's
list pages. A single sitemap lists canonical translations and their alternates.

For GitHub Pages, the generator emits one `/404.html`. JavaScript selects its
language using the requested URL, including `/notes/en/...` and `/projects/en/...`,
without redirecting or replacing the HTTP 404 status. Without JavaScript, the
primary language remains visible. The local preview uses the same error page.

## Checks

```bash
python -m unittest discover -s tests -v
python -m black --check bloget tests setup.py
python -m pylint --persistent=n bloget tests setup.py
```

Set `BLOGET_TEST_TMP` to an existing directory to choose where integration tests
create their temporary sites. Tests remove their own temporary directories.
