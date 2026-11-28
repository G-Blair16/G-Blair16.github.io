#!/usr/bin/env python3
"""Build a GitHub issue body with X and LinkedIn share helpers for a queued post.

Usage:
    python automation/make_intent.py _x_queue/YYYY-MM-DD.txt [--linkedin _linkedin_queue/YYYY-MM-DD.txt]

Queue file format:
    <post text>

    <source URL>
"""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import quote


X_INTENT_BASE = "https://x.com/intent/tweet?text="
LINKEDIN_SHARE_BASE = "https://www.linkedin.com/sharing/share-offsite/?url="


def parse_queue_file(path: Path) -> tuple[str, str]:
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Queue file is empty: {path}")
    parts = content.split("\n\n", 1)
    post_text = parts[0].strip()
    source_url = parts[1].strip() if len(parts) > 1 else ""
    if not post_text:
        raise ValueError(f"Queue file has no post text: {path}")
    return post_text, source_url


def build_tweet_text(post_text: str, source_url: str) -> str:
    post_text = " ".join(post_text.split())
    source_url = source_url.strip()
    if source_url:
        return f"{post_text}\n\n{source_url}"
    return post_text


def build_x_intent_url(tweet_text: str) -> str:
    return X_INTENT_BASE + quote(tweet_text, safe="")


# Backward-compatible alias
build_intent_url = build_x_intent_url


def build_linkedin_share_url(source_url: str) -> str:
    return LINKEDIN_SHARE_BASE + quote(source_url.strip(), safe="")


def load_optional_text(path: str | None) -> str:
    if not path:
        return ""
    p = Path(path)
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8").strip()


def blockquote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def build_issue_body(path: Path, post_text: str, source_url: str, linkedin_text: str = "") -> str:
    tweet_text = build_tweet_text(post_text, source_url)
    x_intent_url = build_x_intent_url(tweet_text)
    linkedin_share_url = build_linkedin_share_url(source_url) if source_url else ""
    linkedin_text = linkedin_text.strip() or f"{post_text.strip()}\n\n{source_url.strip()}".strip()

    lines = [
        "## Daily cybersecurity post ready",
        "",
        f"Queue file: `{path.as_posix()}`",
        "",
        "### X (pre-filled)",
        "",
        f"[Open in X with the post pre-filled]({x_intent_url})",
        "",
        blockquote(tweet_text),
        "",
        "### LinkedIn (copy text, then share)",
        "",
    ]
    if linkedin_share_url:
        lines.append(f"[Open LinkedIn share dialog]({linkedin_share_url})")
        lines.append("")
        lines.append("_LinkedIn’s official share-offsite URL only pre-fills the URL; copy the draft text below into the post._")
    else:
        lines.append("_No source URL available for LinkedIn share link._")
    lines.extend([
        "",
        blockquote(linkedin_text),
        "",
        "After posting, close this issue.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("queue_file", help="Path to _x_queue/YYYY-MM-DD.txt")
    parser.add_argument("--linkedin", help="Path to _linkedin_queue/YYYY-MM-DD.txt", default=None)
    args = parser.parse_args()
    path = Path(args.queue_file)
    post_text, source_url = parse_queue_file(path)
    linkedin_text = load_optional_text(args.linkedin)
    print(build_issue_body(path, post_text, source_url, linkedin_text=linkedin_text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
