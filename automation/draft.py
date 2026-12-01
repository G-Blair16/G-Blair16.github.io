#!/usr/bin/env python3
"""Draft a daily cybersecurity post (and optional blog post).

No LLM: GitHub Models was retired on 2026-07-30, so this script produces
deterministic, source-attributed drafts with no paid APIs, no API keys, no
secrets. Individual feed failures never fail the whole run, but fatal errors
and "no draft produced" outcomes exit non-zero so CI surfaces them.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import feedparser
import requests
import trafilatura

ROOT = Path(__file__).resolve().parents[1]
QUEUE_DIR = ROOT / "_x_queue"
LINKEDIN_QUEUE_DIR = ROOT / "_linkedin_queue"
POSTS_DIR = ROOT / "_posts"
COVERED_DIR = ROOT / "automation" / "covered"

USER_AGENT = "G-Blair16-cyber-draft-bot/1.0 (+https://g-blair16.github.io/)"
REQUEST_TIMEOUT = 20
REQUEST_RETRIES = 2          # extra attempts for transient network / 5xx errors
REQUEST_BACKOFF = 0.5        # seconds; doubles each retry
MAX_CANDIDATES = 30
MAX_ARTICLE_FETCHES = 5      # cap article fetches per run (sequential, stops at first valid)
SUMMARY_CHARS = 200
ARTICLE_CHARS = 9000
TECHNICAL_CHARS = 1800   # technical-details budget; output rendered as short paragraphs

# X.com post length (https://help.x.com): 280 chars; every URL counts as X_URL_CHARS (t.co).
X_TWEET_MAX_CHARS = 280
X_URL_CHARS = 23
X_URL_APPEND_BUDGET = X_URL_CHARS + 2   # "\n\n" + appended source URL
X_BASE_MAX_CHARS = X_TWEET_MAX_CHARS - X_URL_APPEND_BUDGET
TWEET_URL_RE = re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)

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
    attempt = 0
    while True:
        try:
            resp = requests.get(url, headers=merged, timeout=REQUEST_TIMEOUT, **kwargs)
            # Retry transient server errors, but not client errors.
            if resp.status_code >= 500 and attempt < REQUEST_RETRIES:
                attempt += 1
                time.sleep(REQUEST_BACKOFF * (2 ** (attempt - 1)))
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException:
            if attempt < REQUEST_RETRIES:
                attempt += 1
                time.sleep(REQUEST_BACKOFF * (2 ** (attempt - 1)))
                continue
            raise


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
    # Strip common feed truncation markers that leak in from RSS ("[...]", trailing "..."/"…").
    text = re.sub(r"\s*\[\.\.\.\]", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(\.\.\.|…)\s*$", "", text).strip()
    if limit is not None and len(text) > limit:
        return truncate_boundary(text, limit)
    return text


def truncate_boundary(text: str, limit: int) -> str:
    """Truncate to `limit` without adding an ellipsis; prefer ending on a sentence,
    else a word boundary. Never leaves trailing '...'/'…'."""
    if len(text) <= limit:
        return text.strip()
    cut = text[:limit]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out = ""
    for sent in sentences:
        candidate = (out + " " + sent).strip() if out else sent
        if len(candidate) > limit:
            break
        out = candidate
    if out:
        return out.strip()
    word = cut.rsplit(" ", 1)[0].rstrip(" ,;:-")
    return (word or cut).strip()


# Markdown list item: "- x", "* x", "+ x", "1. x", "1) x" (one per line).
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+\S")


def clean_paragraphs(text: str, limit: int | None = None, max_sentences_per_para: int = 3) -> str:
    """Clean article text into readable "\n\n"-separated paragraphs for Markdown.

    Preserves source paragraph breaks; reflows very long prose paragraphs into
    ~max_sentences chunks; collapses inner whitespace inside prose; **preserves
    Markdown lists** (list items stay on their own lines, contiguous, and are not
    sentence-reflowed); strips "[...]"/trailing ellipses; truncates to `limit` on
    a paragraph/sentence boundary without adding "...".
    """
    raw = re.sub(r"\s*\[\.\.\.\]", "", text or "")
    raw = re.sub(r"(\.\.\.|…)\s*$", "", raw).strip()
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.split("\n")]

    # Group into ordered units: prose paragraphs (merged single newlines) and
    # list blocks (contiguous list items kept on separate lines).
    units: list[tuple[str, str]] = []          # ("prose"|"list", text)
    prose_buf: list[str] = []
    list_buf: list[str] = []

    def flush_prose() -> None:
        if prose_buf:
            units.append(("prose", " ".join(prose_buf).strip()))
            prose_buf.clear()

    def flush_list() -> None:
        if list_buf:
            units.append(("list", "\n".join(list_buf)))
            list_buf.clear()

    for ln in lines:
        if ln == "":
            flush_prose()
            flush_list()
            continue
        if _LIST_ITEM_RE.match(ln):
            flush_prose()
            list_buf.append(ln)
            continue
        flush_list()
        prose_buf.append(ln)
    flush_prose()
    flush_list()

    paras: list[str] = []
    for kind, txt in units:
        if kind == "list":
            paras.append(txt)                  # don't touch list structure
            continue
        if not txt:
            continue
        if len(txt.split()) <= 2:              # keep short lines (headings) as-is
            paras.append(txt)
            continue
        sentences = [x for x in re.split(r"(?<=[.!?])\s+", txt) if x.strip()]
        if len(sentences) <= max_sentences_per_para:
            paras.append(txt)
        else:
            for i in range(0, len(sentences), max_sentences_per_para):
                paras.append(" ".join(sentences[i:i + max_sentences_per_para]).strip())

    out = "\n\n".join(paras)
    out = re.sub(r"(\.\.\.|…)\s*$", "", out).strip()
    if limit is not None and len(out) > limit:
        # truncate on a paragraph boundary, then a sentence boundary; no trailing ellipsis
        kept: list[str] = []
        total = 0
        for para in out.split("\n\n"):
            if total + len(para) + 2 > limit and kept:
                break
            kept.append(para)
            total += len(para) + 2
        out = "\n\n".join(kept).strip()
        if len(out) > limit:
            out = truncate_boundary(out.replace("\n\n", " "), limit)
        out = re.sub(r"(\.\.\.|…)\s*$", "", out).strip()
    return out


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60].strip("-") or "cyber-update"


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    try:
        p = urlparse(url)
        scheme = (p.scheme or "https").lower()
        netloc = p.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = re.sub(r"/+", "/", p.path or "/")
        if path != "/":
            path = path.rstrip("/")
        drop = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id", "ref", "source"}
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k.lower() not in drop]
        return urlunparse((scheme, netloc, path, "", urlencode(query, doseq=True), ""))
    except Exception:
        return url.strip()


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


def _read_lines(path: Path) -> list[str]:
    try:
        return [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception:
        return []


def covered_titles_file() -> Path:
    return COVERED_DIR.parent / "covered_titles.txt"


def covered_cves_file() -> Path:
    return COVERED_DIR.parent / "covered_cves.txt"


def load_covered_titles() -> set[str]:
    """Title fingerprints of previously drafted stories (cross-day, cross-source dedupe)."""
    return set(_read_lines(covered_titles_file()))


def load_covered_cves() -> set[str]:
    """CVE ids already drafted."""
    return {c.upper() for c in _read_lines(covered_cves_file())}


def _append_unique(path: Path, values: Iterable[str]) -> None:
    existing = _read_lines(path)
    seen = set(existing)
    out = list(existing)
    for v in values:
        v = v.strip()
        if v and v not in seen:
            out.append(v)
            seen.add(v)
    if out:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(out) + "\n", encoding="utf-8")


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


def title_fingerprint(title: str) -> str:
    words = re.findall(r"[a-z0-9]+", (title or "").lower())
    stop = {"the", "a", "an", "and", "or", "to", "for", "of", "in", "on", "with", "as", "at", "by", "from", "is", "are"}
    toks = [w for w in words if w not in stop and len(w) > 2]
    return " ".join(toks[:12])


def dedupe_candidates(
    candidates: list[Candidate],
    covered: set[str],
    covered_titles: set[str] | None = None,
    covered_cves: set[str] | None = None,
) -> list[Candidate]:
    covered_norm = {normalize_url(u) for u in covered if u}
    covered_titles = covered_titles or set()
    covered_cves = {c.upper() for c in (covered_cves or set())}
    seen: set[str] = set()
    seen_titles: set[str] = set(covered_titles)
    out: list[Candidate] = []
    for c in candidates:
        key = normalize_url(c.url)
        raw = c.url.strip()
        tfp = title_fingerprint(c.title)
        if not raw or key in covered_norm or key in seen:
            continue
        if tfp and tfp in seen_titles:
            continue
        # Skip CVEs we've already drafted, even from a different source URL.
        cves = extract_cves(c.title, c.summary)
        if covered_cves and any(cve.upper() in covered_cves for cve in cves):
            continue
        if c.cve_id and c.cve_id.upper() in covered_cves:
            continue
        seen.add(key)
        if tfp:
            seen_titles.add(tfp)
        out.append(c)
    return out


def select_candidates(
    reference: dt.datetime,
    covered: set[str],
    covered_titles: set[str] | None = None,
    covered_cves: set[str] | None = None,
) -> list[Candidate]:
    candidates = fetch_rss_candidates(reference) + fetch_kev_candidates(reference)
    candidates = dedupe_candidates(candidates, covered, covered_titles, covered_cves)
    candidates.sort(key=lambda c: (score_candidate(c), c.published or dt.datetime.min.replace(tzinfo=dt.timezone.utc)), reverse=True)
    return candidates[:MAX_CANDIDATES]


def fetch_article_text(url: str) -> str:
    try:
        resp = http_get(url, headers={"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
        text = trafilatura.extract(resp.text, include_comments=False, include_tables=False) or ""
        return clean_paragraphs(text, ARTICLE_CHARS)
    except Exception as e:
        log(f"Warning: article fetch failed ({url}): {e}")
        return ""


SOURCE_ATTRIBUTED_NOTE_X = "Source-attributed; verify before acting."
SOURCE_ATTRIBUTED_NOTE_LINKEDIN = "Source-attributed summary; not independently verified. Verify before acting."


def context_line(candidate: Candidate) -> str:
    """Short, factual context drawn only from known fields (no invented detail)."""
    bits: list[str] = []
    cves = extract_cves(candidate.title, candidate.summary)
    if candidate.kind == "kev":
        bits.append("CISA KEV")
    if cves:
        bits.append(", ".join(cves))
    src = clean_text(candidate.source)
    if src:
        bits.append(f"source {src}")
    if candidate.published:
        bits.append(f"published {candidate.published.date().isoformat()}")
    return "; ".join(bits)


def build_x_post(candidate: Candidate) -> str:
    # Short factual lead + short context + source-attributed note. Source URL appended later
    # by queue format/intent builder. Kept SINGLE-LINE: the X queue splits on a blank line,
    # and make_intent collapses whitespace. Whole post must fit X_TWEET_MAX_CHARS with a
    # X_URL_CHARS-counted appended URL.
    prefix = "Cybersecurity update:"
    context = context_line(candidate)
    note = SOURCE_ATTRIBUTED_NOTE_X
    reserved = X_URL_APPEND_BUDGET + (len(context) + 2 if context else 0) + (len(note) + 2 if note else 0)
    title = clean_text(candidate.title, max(10, X_TWEET_MAX_CHARS - len(prefix) - 1 - reserved))
    base = f"{prefix} {title}"
    if context:
        base += f" {context}."
    base += f" {note}"
    return base


def tweet_length(text: str) -> int:
    """Approximate X.com weighted length: every URL counts as X_URL_CHARS (t.co shortening).

    Not a perfect reimplementation of X's parser (e.g. emoji weighting); good enough to
    catch drafts that would be truncated.
    """
    return len(TWEET_URL_RE.sub("x" * X_URL_CHARS, text or ""))


def build_linkedin_post(candidate: Candidate) -> str:
    title = clean_text(candidate.title, 180)
    summary = clean_text(candidate.summary, 300)
    context = context_line(candidate)
    lines = [
        f"Cybersecurity update: {title}",
        "",
        summary if summary else "Summary is limited; review the original source for full details.",
        "",
        f"Context: {context}." if context else "Context: source details are limited; review the original source.",
        "",
        SOURCE_ATTRIBUTED_NOTE_LINKEDIN,
        "",
        f"Source: {candidate.url}",
    ]
    return "\n".join(lines).strip()


def extract_cves(*texts: str) -> list[str]:
    seen = set()
    out = []
    for text in texts:
        for m in re.finditer(r"\bCVE-\d{4}-\d{4,7}\b", text or "", flags=re.IGNORECASE):
            cve = m.group(0).upper()
            if cve not in seen:
                seen.add(cve)
                out.append(cve)
    return out


def validate_draft(candidate: Candidate, x_post: str, linkedin_post: str) -> list[str]:
    issues = []
    if not candidate.title.strip():
        issues.append("missing title")
    if not candidate.url.strip().startswith(("http://", "https://")):
        issues.append("invalid source url")
    # Validate the *final* tweet that will be published (post text + appended source URL),
    # not just the base text. X counts any URL as X_URL_CHARS.
    tweet_text = x_post.strip()
    if candidate.url.strip():
        tweet_text = f"{tweet_text}\n\n{candidate.url.strip()}"
    if tweet_length(tweet_text) > X_TWEET_MAX_CHARS:
        issues.append("x post too long")
    if not linkedin_post.strip():
        issues.append("missing linkedin post")
    return issues


def story_kind(candidate: Candidate, lowered: str, cves: list[str]) -> str:
    """Best-effort story classification to tailor impact + defender advice."""
    if candidate.kind == "kev":
        return "kev"
    if "ransomware" in lowered:
        return "ransomware"
    if "breach" in lowered or "data leak" in lowered or "data exposure" in lowered:
        return "breach"
    if "phishing" in lowered or "spear-phishing" in lowered:
        return "phishing"
    if "malware" in lowered or "backdoor" in lowered or "trojan" in lowered:
        return "malware"
    if cves or "vulnerability" in lowered or "cve-" in lowered:
        return "vulnerability"
    return "general"


def impact_for(kind: str) -> str:
    """Conditional impact framing tailored to story kind (never asserts unknown facts)."""
    base = "Organizations should assess risk in their own environment rather than assuming impact from headlines alone."
    if kind in ("kev", "vulnerability"):
        return ("Affected software versions could allow exploitation; real-world impact depends on whether the "
                "vulnerable component is exposed, configuration, and how quickly defenders patch or mitigate. " + base)
    if kind == "ransomware":
        return ("Systems may be encrypted or disrupted and data may be exfiltrated; impact depends on backup "
                "integrity, network segmentation, and response time. " + base)
    if kind == "breach":
        return ("Personal or sensitive data may have been exposed; impact depends on what was taken and who was "
                "affected, with possible identity-fraud, privacy, and regulatory consequences. " + base)
    if kind == "phishing":
        return ("Credentials or malware may result if recipients interact; impact depends on targeting and "
                "whether users click or enter information. " + base)
    if kind == "malware":
        return ("Systems may be infected or data may be exposed; impact depends on what the malware does, "
                "spread, and containment speed. " + base)
    return ("Potential impact depends on affected products, configuration, exposure, and how quickly defenders "
            "validate and remediate. " + base)


def build_blog_markdown(candidate: Candidate, article_text: str, date_str: str) -> str:
    title = clean_text(candidate.title)
    summary = clean_text(candidate.summary, 320) or "Source summary was limited; see the linked source for full details."
    article_note = clean_paragraphs(article_text, TECHNICAL_CHARS)
    cves = extract_cves(candidate.title, candidate.summary, article_text)
    lowered = f"{candidate.title} {candidate.summary} {article_text}".lower()

    # Tag on title + summary only; scanning the full article tags posts on incidental
    # words (e.g. "watch for phishing" advice inside a breach story -> phishing tag).
    tag_text = f"{candidate.title} {candidate.summary}".lower()
    tags = ["cybersecurity"]
    if cves or "vulnerability" in tag_text or candidate.kind == "kev":
        tags.append("vulnerability")
    if "ransomware" in tag_text:
        tags.append("ransomware")
    if "breach" in tag_text or "data leak" in tag_text:
        tags.append("breach")
    if "phishing" in tag_text:
        tags.append("phishing")
    if "malware" in tag_text:
        tags.append("malware")
    tags = list(dict.fromkeys(tags))

    kind = story_kind(candidate, lowered, cves)
    impact = impact_for(kind)

    technical = article_note if article_note else "Technical details were limited in the extracted source text."
    # Keep factual attribution + CVE list once; no repeated summary, no boilerplate sections.
    source_line = f"Source: [{candidate.source}]({candidate.url})"

    fm_tags = ", ".join(f'"{t}"' for t in tags)
    cve_line = f"**CVEs mentioned:** {', '.join(cves)}" if cves else "**CVEs mentioned:** None explicitly identified in extracted source text."
    body = f"""---
title: "{title.replace('"', "'")}"
date: {date_str} 00:00:00 +0000
tags: [{fm_tags}]
source: "{candidate.url}"
description: "{summary.replace('"', "'")}"
---

{source_line}

{cve_line}

## Technical details

{technical}

## Impact

{impact}

## Sources

- [{candidate.source}]({candidate.url})

Compiled from source material; verify against the original sources before publishing.
"""
    return body


def write_queue(date_str: str, post_text: str, source_url: str) -> Path:
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    path = QUEUE_DIR / f"{date_str}.txt"
    path.write_text(f"{post_text.strip()}\n\n{source_url.strip()}\n", encoding="utf-8")
    return path


def write_linkedin_queue(date_str: str, post_text: str) -> Path:
    LINKEDIN_QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    path = LINKEDIN_QUEUE_DIR / f"{date_str}.txt"
    path.write_text(post_text.strip() + "\n", encoding="utf-8")
    return path


def write_blog_post(date_str: str, candidate: Candidate, article_text: str) -> Path:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = slugify(candidate.title)
    path = POSTS_DIR / f"{date_str}-{slug}.md"
    path.write_text(build_blog_markdown(candidate, article_text, date_str), encoding="utf-8")
    return path


def write_pr_body(date_str: str, candidate: Candidate, x_post: str, linkedin_post: str, blog_path: Path | None, candidates: list[Candidate]) -> Path:
    body_path = ROOT / "automation" / "draft_pr_body.md"
    why = [
        f"- Selected **{candidate.title}** from **{candidate.source}**.",
        f"- Score/prioritization favored timely, defender-relevant security reporting (keywords, recency, source type).",
        f"- Source URL: {candidate.url}",
    ]
    if candidate.kind == "kev":
        why.append("- Item came from CISA KEV recent additions (linked to NVD).")
    blog_line = f"- Blog draft: `{blog_path.relative_to(ROOT).as_posix()}`" if blog_path else "- Blog draft: none (non-blog day)."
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

### Drafted LinkedIn post
```text
{linkedin_post}
```

### Outputs
- X queue: `_x_queue/{date_str}.txt`
- LinkedIn queue: `_linkedin_queue/{date_str}.txt`
{blog_line}
- Covered log: `automation/covered/{date_str}.txt`

### Review checklist
- [ ] Verify claims against the source.
- [ ] Edit text in this PR if needed.
- [ ] Merge = publish the blog post (if present) and create a one-tap X/LinkedIn share issue.
"""
    body_path.write_text(content, encoding="utf-8")
    return body_path


def write_run_summary(date_str: str, candidate: Candidate, x_post: str, blog_path: Path | None, candidates: list[Candidate]) -> Path:
    path = ROOT / "automation" / "draft_summary.md"
    runner_up = candidates[1] if len(candidates) > 1 else None
    lines = [
        f"## Draft run summary ({date_str})",
        "",
        f"- Selected: **{candidate.title}** ({candidate.source})",
        f"- Source: {candidate.url}",
        f"- X post length: {len(x_post)} chars",
        f"- Blog draft: {blog_path.relative_to(ROOT).as_posix() if blog_path else 'none'}",
        f"- Runner-up: {runner_up.title if runner_up else 'none'}",
        f"- Candidates considered: {len(candidates)}",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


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
    covered_titles = load_covered_titles()
    covered_cves = load_covered_cves()
    candidates = select_candidates(reference, covered, covered_titles, covered_cves)
    if not candidates:
        log("No new candidates found.")
        return {"drafted": False, "reason": "no-candidates"}

    blog_day = is_blog_day(reference, blog_weekdays, force_blog)

    selected = None
    article_text = ""
    x_post = ""
    linkedin_post = ""
    # First socially-valid candidate without extractable article text; used only
    # as a last resort so we never regress social-only drafting, but on blog days
    # we prefer a candidate whose article text can fill ## Technical details.
    fallback = None
    for cand in candidates[:MAX_ARTICLE_FETCHES]:
        at = fetch_article_text(cand.url)
        xp = build_x_post(cand)
        lp = build_linkedin_post(cand)
        issues = validate_draft(cand, xp, lp)
        if issues:
            log(f"Skipping candidate due to validation: {cand.url} ({', '.join(issues)})")
            continue
        if not at.strip():
            log(f"No article text extracted for {cand.url}; {'preferring a candidate with technical detail' if blog_day else 'article not needed for social-only draft'}.")
            if fallback is None:
                fallback = (cand, at, xp, lp)
            if blog_day:
                continue        # keep looking for technical detail on blog days
            selected, article_text, x_post, linkedin_post = cand, at, xp, lp
            break
        selected, article_text, x_post, linkedin_post = cand, at, xp, lp
        break
    if selected is None and fallback is not None:
        selected, article_text, x_post, linkedin_post = fallback
        log(f"Falling back to {selected.url} without extracted article text.")
    if selected is None:
        log("No candidates passed validation.")
        return {"drafted": False, "reason": "validation-failed"}
    queue_path = write_queue(date_str, x_post, selected.url)
    linkedin_queue_path = write_linkedin_queue(date_str, linkedin_post)

    blog_path = None
    if blog_day:
        blog_path = write_blog_post(date_str, selected, article_text)

    covered_path = record_covered(date_str, [selected.url])
    # Cross-day dedupe: remember title fingerprint + CVEs of what we drafted.
    _append_unique(covered_titles_file(), [title_fingerprint(selected.title)])
    _append_unique(covered_cves_file(), extract_cves(selected.title, selected.summary, article_text))
    pr_body_path = write_pr_body(date_str, selected, x_post, linkedin_post, blog_path, candidates)
    write_run_summary(date_str, selected, x_post, blog_path, candidates)
    return {
        "drafted": True,
        "date": date_str,
        "selected": selected,
        "queue_path": str(queue_path),
        "linkedin_queue_path": str(linkedin_queue_path),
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


def emit_annotation(level: str, message: str) -> None:
    """GitHub Actions workflow annotation; harmless noise elsewhere."""
    print(f"::{level}::{message}")


def append_step_summary(markdown: str) -> None:
    """Append to GitHub Actions job summary when running in CI."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(markdown.rstrip() + "\n")
    except Exception as e:
        log(f"Warning: could not write GITHUB_STEP_SUMMARY: {e}")


def main() -> int:
    args = parse_args()
    reference = now_utc()
    if args.date:
        reference = dt.datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    try:
        result = draft(reference=reference, force_blog=args.force_blog)
    except Exception as e:
        # Keep per-feed resilience inside draft(); but a *fatal* error must be loud,
        # not a silent green run.
        log(f"Fatal error in draft run: {e}")
        emit_annotation("error", f"Fatal error in draft run: {e}")
        append_step_summary(f"## Draft run failed\n\nFatal error: `{e}`\n")
        return 1

    if result.get("drafted"):
        selected = result["selected"]
        print(f"Drafted: {selected.title}")
        print(f"Queue: {result['queue_path']}")
        if result.get("blog_path"):
            print(f"Blog: {result['blog_path']}")
        print(f"Covered: {result['covered_path']}")
        return 0

    # No draft produced: surface it instead of silently succeeding with no output.
    reason = result.get("reason", "no-candidates")
    msg = f"No draft produced (reason: {reason})."
    print(msg)
    emit_annotation("warning", msg)
    append_step_summary(f"## No draft produced\n\n{msg}\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
