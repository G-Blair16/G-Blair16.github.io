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
- `pop.png`, `pop.webp` — profile image assets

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

Commit and push — GitHub Pages builds the site automatically.

## Local preview

For a quick static check of files, you can run a simple server, but Jekyll features (layouts, posts, feed) require Jekyll:

```bash
bundle exec jekyll serve
```

If you don’t have a local Jekyll setup, pushing to GitHub Pages is the simplest way to publish.

## Deployment

Deployed via [GitHub Pages](https://pages.github.com/) from this repository. The live site is `https://g-blair16.github.io/`.
