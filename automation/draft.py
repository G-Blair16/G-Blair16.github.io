#!/usr/bin/env python3
"""Draft a daily cybersecurity post (and optional weekly blog post).

Fallback-only by default: GitHub Models was retired on 2026-07-30, so this
script does not call a paid/retired LLM by default. It produces a plain,
source-attributed headline draft and never fails the whole run because of a
single feed/model issue.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import feedparser
import requests
import trafilatura

ROOT = Path(__file__).resolve().parents[1]
QUEUE_DIR = ROOT / "_x_queue"
POSTS_DIR = ROOT / "_posts"
COVERED_DIR = ROOT / "automation" / "covered"

USER_AGENT = "G-Blair16-cyber-draft-bot/1.0 (+https://g-blair16.github.io/)"
REQUEST_TIMEOUT = 20
MAX_CANDIDATES = 30
SUMMARY_CHARS = 200
ARTICLE_CHARS = 9000
X_MAX_CHARS = 256

RSS_FEEDS = [
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
    ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
    ("Krebs on Security", "https://krebsonsecurity.com/feed/"),
    ("The Record", "https://therecord.media/feed/"),
    ("SANS ISC", "https://isc.sans.edu/rssfeed_full.xml"),
    ("CISA Advisories", "https://www.cisa.gov/cybersecurity-advisories/all.xml"),
]
CISA_KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"

KEYWORD_WEIGHTS = {
    "actively exploited": 6,
    "exploited in the wild": 6,
    "zero-day": 5,
    "zero day": 5,
    "ransomware": 4,
    "breach": 4,
    "vulnerability": 3,
    "cve-": 3,
    "kev": 4,
    "backdoor": 3,
    "malware": 3,
    "phishing": 2,
    "patch": 2,
    "cisa": 2,
}
LOW_VALUE = ["marketing", "sponsored", "webinar", "product", "funding", "award"]


@dataclass
class Candidate:
    title: str
    url: str
    source: str
    published: dt.datetime | None
    summary: str
    kind: str = "rss"  # rss or kev
    cve_id: str = ""


def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def http_get(url: str, **kwargs) -> requests.Response:
    headers = kwargs.pop("headers", {})
    merged = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    merged.update(headers)
    resp = requests.get(url, headers=merged, timeout=REQUEST_TIMEOUT, **kwargs)
    resp.raise_for_status()
    return resp


def parse_datetime(entry: dict) -> dt.datetime | None:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        value = entry.get(key)
        if value:
            try:
                return dt.datetime(*value[:6], tzinfo=dt.timezone.utc)
            except Exception:
                pass
    for key in ("published", "updated", "created"):
        value = entry.get(key)
        if value:
            try:
                parsed = feedparser._parse_date(value)  # type: ignore[attr-defined]
                if parsed:
                    return dt.datetime(*parsed[:6], tzinfo=dt.timezone.utc)
            except Exception:
                pass
    return None


def clean_text(text: str, limit: int | None = None) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if limit is not None and len(text) > limit:
        return text[: limit - 1].rstrip() + "…"
    return text


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60].strip("-") or "cyber-update"


def load_covered_urls() -> set[str]:
    covered: set[str] = set()
    if not COVERED_DIR.exists():
        return covered
    for path in COVERED_DIR.glob("*.txt"):
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    covered.add(line)
        except Exception as e:
            log(f"Warning: could not read covered file {path}: {e}")
    return covered


def record_covered(date_str: str, urls: Iterable[str]) -> Path:
    COVERED_DIR.mkdir(parents=True, exist_ok=True)
    path = COVERED_DIR / f"{date_str}.txt"
    existing: list[str] = []
    if path.exists():
        existing = [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    seen = set(existing)
    for url in urls:
        url = url.strip()
        if url and url not in seen:
            existing.append(url)
            seen.add(url)
    path.write_text("\n".join(existing) + ("\n" if existing else ""), encoding="utf-8")
    return path


def fetch_rss_candidates(reference: dt.datetime) -> list[Candidate]:
    cutoff = reference - dt.timedelta(hours=36)
    candidates: list[Candidate] = []
    for name, url in RSS_FEEDS:
        try:
            resp = http_get(url, headers={"Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"})
            feed = feedparser.parse(resp.content)
            for entry in feed.entries:
                link = clean_text(entry.get("link") or entry.get("id") or "")
                title = clean_text(entry.get("title") or "")
                if not link or not title:
                    continue
                published = parse_datetime(entry)
                if published and published < cutoff:
                    continue
                summary = clean_text(entry.get("summary") or entry.get("description") or "", SUMMARY_CHARS)
                candidates.append(Candidate(title=title, url=link, source=name, published=published, summary=summary))
        except Exception as e:
            log(f"Warning: feed failed ({name}): {e}")
    return candidates


def nvd_url_for_cve(cve_id: str) -> str:
    return f"https://nvd.nist.gov/vuln/detail/{cve_id}"


def fetch_kev_candidates(reference: dt.datetime) -> list[Candidate]:
    cutoff = reference - dt.timedelta(days=3)
    candidates: list[Candidate] = []
    try:
        resp = http_get(CISA_KEV_URL, headers={"Accept": "application/json"})
        data = resp.json()
        for vuln in data.get("vulnerabilities", []):
            cve_id = clean_text(vuln.get("cveID") or "")
            date_added = clean_text(vuln.get("dateAdded") or "")
            if not cve_id or not date_added:
                continue
            try:
                added = dt.datetime.strptime(date_added, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
            except Exception:
                continue
            if added < cutoff:
                continue
            vendor = clean_text(vuln.get("vendorProject") or "")
            product = clean_text(vuln.get("product") or "")
            name = clean_text(vuln.get("vulnerabilityName") or cve_id)
            title = f"{cve_id}: {name}" if name else cve_id
            summary_bits = [b for b in [vendor, product, clean_text(vuln.get("shortDescription") or "")] if b]
            summary = clean_text(" — ".join(summary_bits), SUMMARY_CHARS)
            candidates.append(
                Candidate(
                    title=title,
                    url=nvd_url_for_cve(cve_id),
                    source="CISA KEV",
                    published=added,
                    summary=summary,
                    kind="kev",
                    cve_id=cve_id,
                )
            )
    except Exception as e:
        log(f"Warning: CISA KEV failed: {e}")
    return candidates


def score_candidate(c: Candidate) -> int:
    text = f"{c.title} {c.summary}".lower()
    score = 0
    for kw, weight in KEYWORD_WEIGHTS.items():
        if kw in text:
            score += weight
    for kw in LOW_VALUE:
        if kw in text:
            score -= 3
    if c.kind == "kev":
        score += 4
    if c.published:
        age_hours = max(0.0, (now_utc() - c.published).total_seconds() / 3600)
        if age_hours <= 24:
            score += 3
        elif age_hours <= 36:
            score += 2
        elif age_hours <= 72:
            score += 1
    return score


def dedupe_candidates(candidates: list[Candidate], covered: set[str]) -> list[Candidate]:
    seen: set[str] = set()
    out: list[Candidate] = []
    for c in candidates:
        key = c.url.strip()
        if not key or key in covered or key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out


def select_candidates(reference: dt.datetime, covered: set[str]) -> list[Candidate]:
    candidates = fetch_rss_candidates(reference) + fetch_kev_candidates(reference)
    candidates = dedupe_candidates(candidates, covered)
    candidates.sort(key=lambda c: (score_candidate(c), c.published or dt.datetime.min.replace(tzinfo=dt.timezone.utc)), reverse=True)
    return candidates[:MAX_CANDIDATES]


def fetch_article_text(url: str) -> str:
    try:
        resp = http_get(url, headers={"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
        text = trafilatura.extract(resp.text, include_comments=False, include_tables=False) or ""
        return clean_text(text, ARTICLE_CHARS)
    except Exception as e:
        log(f"Warning: article fetch failed ({url}): {e}")
        return ""


def build_x_post(candidate: Candidate) -> str:
    # Fallback-only: plain, factual headline post. Source URL appended later by queue format/intent builder.
    prefix = "Cybersecurity update:"
    title = clean_text(candidate.title, 170)
    base = f"{prefix} {title}"
    if len(base) > X_MAX_CHARS:
        base = clean_text(base, X_MAX_CHARS)
    return base


def build_blog_markdown(candidate: Candidate, article_text: str, date_str: str) -> str:
    title = clean_text(candidate.title)
    slug_date = date_str
    summary = clean_text(candidate.summary, 280) or "Source summary was limited; see the linked source for full details."
    article_note = clean_text(article_text, 1200)
    what_happened = summary
    technical = article_note if article_note else "Technical details were limited in the extracted source text. Review the original source before acting on this item."
    impact = "Potential impact depends on the affected products, exposure, and how quickly defenders validate and remediate."
    defenders = [
        "Identify affected assets and versions in your environment.",
        "Apply vendor patches or mitigations where available.",
        "Monitor logs and detections for related indicators or unusual activity.",
        "Review the original source before taking action."
    ]
    source_line = candidate.url
    tags = ["cybersecurity"]
    lowered = f"{candidate.title} {candidate.summary}".lower()
    if "cve-" in lowered or candidate.kind == "kev":
        tags.append("vulnerability")
    if "ransomware" in lowered:
        tags.append("ransomware")
    if "breach" in lowered:
        tags.append("breach")
    if "phishing" in lowered:
        tags.append("phishing")
    tags = list(dict.fromkeys(tags))

    fm_tags = ", ".join(f'"{t}"' for t in tags)
    body = f"""---
title: "{title.replace('"', "'")}"
date: {slug_date}
tags: [{fm_tags}]
source: "{source_line}"
description: "{summary.replace('"', "'")}"
---

## Summary

{summary}

## What happened

{what_happened}

Source: [{candidate.source}]({source_line})

## Technical details

{technical}

## Impact

{impact}

## What defenders should do

{chr(10).join(f'- {d}' for d in defenders)}

## Takeaway

Defenders should treat this as a source-backed alert and verify the details against the original reporting. Prioritize confirmation and remediation based on exposure in your own environment.

## Sources

- [{candidate.source}]({source_line})

Compiled from source material; reviewed and edited by the author.
"""
    return body


def write_queue(date_str: str, post_text: str, source_url: str) -> Path:
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    path = QUEUE_DIR / f"{date_str}.txt"
    path.write_text(f"{post_text.strip()}\n\n{source_url.strip()}\n", encoding="utf-8")
    return path


def write_blog_post(date_str: str, candidate: Candidate, article_text: str) -> Path:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = slugify(candidate.title)
    path = POSTS_DIR / f"{date_str}-{slug}.md"
    path.write_text(build_blog_markdown(candidate, article_text, date_str), encoding="utf-8")
    return path


def write_pr_body(date_str: str, candidate: Candidate, x_post: str, blog_path: Path | None, candidates: list[Candidate]) -> Path:
    body_path = ROOT / "automation" / "draft_pr_body.md"
    why = [
        f"- Selected **{candidate.title}** from **{candidate.source}**.",
        f"- Score/prioritization favored timely, defender-relevant security reporting (keywords, recency, source type).",
        f"- Source URL: {candidate.url}",
    ]
    if candidate.kind == "kev":
        why.append("- Item came from CISA KEV recent additions (linked to NVD).")
    blog_line = f"- Blog draft: `{blog_path.relative_to(ROOT).as_posix()}`" if blog_path else "- Blog draft: none (headline-only/fallback or non-blog day)."
    runner_up = candidates[1] if len(candidates) > 1 else None
    runner_up_line = f"- Runner-up considered: {runner_up.title} ({runner_up.source})" if runner_up else "- Runner-up considered: none."
    content = f"""## Daily cybersecurity draft — {date_str}

### Story
- {candidate.title}
- Source: {candidate.url}

### Why it was picked
{chr(10).join(why)}
{runner_up_line}

### Drafted X post
```text
{x_post}

{candidate.url}
```

### Outputs
- X queue: `_x_queue/{date_str}.txt`
{blog_line}
- Covered log: `automation/covered/{date_str}.txt`

### Review checklist
- [ ] Verify claims against the source.
- [ ] Edit text in this PR if needed.
- [ ] Merge = publish the blog post (if present) and create a one-tap X intent issue.
"""
    body_path.write_text(content, encoding="utf-8")
    return body_path


def is_blog_day(reference: dt.datetime, blog_weekdays: str, force_blog: bool) -> bool:
    if force_blog:
        return True
    try:
        days = {int(x.strip()) for x in blog_weekdays.split(",") if x.strip() != ""}
    except Exception:
        days = {4}
    return reference.weekday() in days


def draft(reference: dt.datetime | None = None, force_blog: bool = False) -> dict:
    reference = reference or now_utc()
    date_str = reference.date().isoformat()
    blog_weekdays = os.getenv("BLOG_WEEKDAYS", "4")
    covered = load_covered_urls()
    candidates = select_candidates(reference, covered)
    if not candidates:
        log("No new candidates found.")
        return {"drafted": False, "reason": "no-candidates"}

    selected = candidates[0]
    article_text = fetch_article_text(selected.url)
    x_post = build_x_post(selected)
    queue_path = write_queue(date_str, x_post, selected.url)

    blog_path = None
    blog_day = is_blog_day(reference, blog_weekdays, force_blog)
    use_llm = os.getenv("USE_LLM", "false").lower() == "true"
    if blog_day:
        if use_llm:
            # Placeholder for a future compatible LLM provider; intentionally disabled by default.
            log("USE_LLM=true requested, but no supported free/no-secret provider is configured; generating deterministic source-based draft.")
        blog_path = write_blog_post(date_str, selected, article_text)

    covered_path = record_covered(date_str, [selected.url])
    pr_body_path = write_pr_body(date_str, selected, x_post, blog_path, candidates)
    return {
        "drafted": True,
        "date": date_str,
        "selected": selected,
        "queue_path": str(queue_path),
        "blog_path": str(blog_path) if blog_path else None,
        "covered_path": str(covered_path),
        "pr_body_path": str(pr_body_path),
        "candidates": candidates,
    }


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--force-blog", action="store_true", help="Force blog-day behavior")
    p.add_argument("--date", help="Reference date YYYY-MM-DD (UTC)")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    reference = now_utc()
    if args.date:
        reference = dt.datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    try:
        result = draft(reference=reference, force_blog=args.force_blog)
        if result.get("drafted"):
            selected = result["selected"]
            print(f"Drafted: {selected.title}")
            print(f"Queue: {result['queue_path']}")
            if result.get("blog_path"):
                print(f"Blog: {result['blog_path']}")
            print(f"Covered: {result['covered_path']}")
        else:
            print("No draft produced.")
        return 0
    except Exception as e:
        log(f"Fatal error in draft run: {e}")
        return 0  # never fail the run


if __name__ == "__main__":
    raise SystemExit(main())
