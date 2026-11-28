# Cybersecurity content pipeline

This folder contains the automation for the daily cybersecurity draft pipeline.

## What it does

- `draft.py` gathers recent cybersecurity stories from configured RSS feeds and CISA KEV.
- It picks one defender-relevant story, skips URLs already covered in `automation/covered/`.
- It writes:
  - `_x_queue/YYYY-MM-DD.txt` — X post text + blank line + source URL
  - `_linkedin_queue/YYYY-MM-DD.txt` — LinkedIn draft text
  - `_posts/YYYY-MM-DD-*.md` — Jekyll blog draft on blog days / forced runs
  - `automation/covered/YYYY-MM-DD.txt` — covered source URLs (one file per day)
  - `automation/draft_pr_body.md` — PR body used by the workflow
  - `automation/draft_summary.md` — run summary for GitHub Actions job summary
- `make_intent.py` converts queue files into a GitHub issue body with an X intent link and a LinkedIn share link. LinkedIn’s official `share-offsite` URL only pre-fills the URL, so the issue includes copyable LinkedIn text.

## Current LLM status

The original brief requested GitHub Models (`models.github.ai/inference/chat/completions`). As of 2026-07-30, GitHub Docs reports GitHub Models is retired. This implementation therefore defaults to **fallback-only** mode (`USE_LLM=false`): it produces deterministic, source-attributed drafts with no paid APIs, no API keys, and no secrets.

If a compatible free/no-secret provider becomes available in the future, wire it behind `USE_LLM=true` and keep the fallback path intact.

## Setup

1. In GitHub repo settings, enable **Issues**.
2. Go to **Settings > Actions > General**:
   - Workflow permissions: **Read and write permissions**
   - Enable **Allow GitHub Actions to create and approve pull requests**
3. Run **Actions > Draft daily cyber post** manually once with `force_blog` checked.
4. Review the opened PR, edit if needed, and merge.
5. On merge, the notify workflow creates a GitHub issue assigned to you with a one-tap X intent link. Turn on GitHub mobile notifications.

## Change the schedule

Edit `.github/workflows/draft-daily.yml`:

```yaml
schedule:
  - cron: "0 5 * * *" # 08:00 Kampala (UTC+3)
```

## Change blog day

Set `BLOG_WEEKDAYS` in `.github/workflows/draft-daily.yml`. Values are comma-separated Python weekdays where Monday=0, Sunday=6. Default is `4` (Friday).

You can also force a blog draft with the manual workflow input `force_blog=true`.

## Change feeds

Edit `RSS_FEEDS` and `CISA_KEV_URL` in `automation/draft.py`. Keep feeds public and no-auth. The script logs and skips failing feeds; it never fails the whole run because of one feed.

Current RSS feeds:
- The Hacker News
- BleepingComputer
- Krebs on Security
- The Record
- SANS ISC
- CISA Advisories

CISA KEV recent additions (last 3 days) are linked to NVD pages.

## Change models / LLM behavior

Default is fallback-only. Environment variables:

- `USE_LLM=false` — default; no LLM calls.
- `BLOG_WEEKDAYS=4` — blog day(s).

If you later add a compatible provider, document endpoint/model IDs and keep secrets out of the repo. Do not add paid APIs or API keys unless you explicitly change the project constraints.

## Local testing

```bash
python3 -m venv .venv
.venv/bin/pip install -r automation/requirements.txt
.venv/bin/python -m pytest -q --ignore=_site --ignore=.venv --ignore=.jekyll-cache
```

Manual smoke test (writes draft files into the repo):

```bash
.venv/bin/python automation/draft.py --force-blog --date 2026-11-29
.venv/bin/python automation/make_intent.py _x_queue/2026-11-29.txt
```

## Safety rules

- No paid APIs, no API keys, no secrets.
- Never commit or print tokens.
- Drafts are source-attributed and require human review before merge/publish.
- The blog post footer states: “Compiled from source material; reviewed and edited by the author.”
