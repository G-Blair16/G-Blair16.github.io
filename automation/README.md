# Cybersecurity content pipeline

This folder contains the automation for the daily cybersecurity draft pipeline.

## What it does

- `draft.py` gathers recent cybersecurity stories from configured RSS feeds and CISA KEV.
- It picks one defender-relevant story, skips URLs already covered in `automation/covered/`.
- It writes:
  - `_x_queue/YYYY-MM-DD.txt` — X post text + blank line + source URL
  - `_linkedin_queue/YYYY-MM-DD.txt` — LinkedIn draft text

X and LinkedIn drafts include a short factual lead, a short factual `Context` (kind, CVE, source, published date — only known facts), and a **source-attributed note** ("not independently verified; verify before acting"). X stays single-line and is validated so the final published tweet (post + appended URL) fits X's 280-char limit (URLs count as 23). Blog posts keep their existing structure.
  - `_posts/YYYY-MM-DD-*.md` — Jekyll blog draft on blog days / forced runs

Blog drafts keep fact matter only; nothing is truncated with `...`/`…`. Front-matter `description` is kept for Jekyll listing/SEO; the repetitive `## Summary` section is **not** added. Source attribution + `**CVEs mentioned:**` + `## Technical details` (source-style paragraphs, reflowed short paragraphs for readability, source Markdown lists preserved, no trailing ellipsis; honest `Technical details were limited in the extracted source text.` fallback when no article text can be extracted) + `## Impact` + `## Sources` + a "verify before publishing" note. **`## What is unknown` and `## What defenders should do` are not generated.** Text is cut at sentence/word boundaries, never mid-word with `....`.
  - `automation/covered/YYYY-MM-DD.txt` — covered source URLs (one file per day)
  - `automation/covered_titles.txt` — title fingerprints of drafted stories (cross-day, cross-source dedupe)
  - `automation/covered_cves.txt` — CVE ids already drafted (so a CVE isn't re-drafted from a different source)
  - `automation/draft_pr_body.md` — PR body used by the workflow
  - `automation/draft_summary.md` — run summary for GitHub Actions job summary
- `make_intent.py` converts queue files into a GitHub issue body with an X intent link and a LinkedIn share link. LinkedIn’s official `share-offsite` URL only pre-fills the URL, so the issue includes copyable LinkedIn text.

## Current LLM status

The original brief requested GitHub Models (`models.github.ai/inference/chat/completions`). As of 2026-07-30, GitHub Docs reports GitHub Models is retired. This implementation therefore runs **no LLM**: it produces deterministic, source-attributed drafts with no paid APIs, no API keys, and no secrets. (There is no `USE_LLM` flag; it was a dead placeholder and has been removed.)

If a compatible free/no-secret provider becomes available in the future, add it behind an explicit opt-in flag and keep the deterministic fallback path intact.

## Failure behavior

- Individual feeds failing, or an article that can't be fetched, are logged and skipped; they never fail the whole run.
- But a **fatal error**, or a **no-draft-produced** outcome (`no-candidates` / `validation-failed`), makes `draft.py` exit **non-zero**, emits a `::warning::`/`::error::` GitHub annotation, and appends a note to `$GITHUB_STEP_SUMMARY`. A green scheduled run therefore means a draft was actually produced — silence is no longer mistaken for success.
- Per-request resilience: `http_get` retries transient network errors and HTTP 5xx with exponential backoff (`REQUEST_RETRIES`, `REQUEST_BACKOFF`); it does not retry client (4xx) errors. Article fetching is sequential and capped at `MAX_ARTICLE_FETCHES`, stopping at the first candidate that validates; on blog days, socially-valid candidates **without** extractable article text are deprioritized in favor of one that can fill `## Technical details` (a socially-valid candidate without article text is still used as a last resort; social-only drafts don't require article text).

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

## Configuration

Environment variables:

- `BLOG_WEEKDAYS=4` — blog day(s) (comma-separated Python weekdays, Mon=0).
- `REQUEST_TIMEOUT`, `REQUEST_RETRIES`, `REQUEST_BACKOFF`, `MAX_ARTICLE_FETCHES`, `MAX_CANDIDATES` — network/selection caps (in `draft.py`).

No paid APIs, no API keys, no secrets. If you later add a compatible provider, document endpoint/model IDs and keep secrets out of the repo.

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
- The blog post footer states: “Compiled from source material; verify against the original sources before publishing.” The "reviewed and edited by the author" claim is only added by a human after review, never asserted on an unreviewed draft.
