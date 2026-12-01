# G-Blair16.github.io

Personal resume and blog website for Geofrey Blair Mujjabi, hosted with GitHub Pages.

## Overview

- `index.html` — resume home page (Jekyll page with front matter)
- `blog/index.html` — blog listing page
- `_posts/` — Markdown blog posts (`YYYY-MM-DD-title.md`)
- `_layouts/` — shared Jekyll layouts
- `assets/css/main.css` — shared styles
- `assets/js/theme.js` — theme toggle behavior
- `automation/` — daily cybersecurity draft pipeline scripts/tests/docs
- `.github/workflows/` — draft, notify, and CI workflows
- `image.png`, `image.webp` — professional non-personal image assets (no personal photo)

## Writing a blog post

Create a new Markdown file in `_posts/` with this naming format:

```text
_posts/YYYY-MM-DD-your-post-title.md
```

Add front matter at the top:

```md
---
title: My Post Title
description: Short summary used on the blog list and social previews.
date: 2026-11-28 10:00:00 +0300
---

Write your post content here in Markdown.
```

Commit on a branch and open a pull request — CI runs tests and a `jekyll build --strict_front_matter` check, and `main` is branch-protected. GitHub Pages builds the site automatically on merge.

## Local preview

A pinned `Gemfile`/`Gemfile.lock` is included. For a quick static check of files, you can run a simple server, but Jekyll features (layouts, posts, feed) require Jekyll:

```bash
bundle install
bundle exec jekyll serve
# or validate exactly like CI:
bundle exec jekyll build --strict_front_matter
```

If you don’t have a local Jekyll setup, pushing to GitHub Pages is the simplest way to publish.

## Deployment

Deployed via [GitHub Pages](https://pages.github.com/) from this repository. The live site is `https://g-blair16.github.io/`.
