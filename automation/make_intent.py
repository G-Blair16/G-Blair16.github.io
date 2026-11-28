#!/usr/bin/env python3
"""Build a GitHub issue body with an X web intent link for a queued post.

Usage:
    python automation/make_intent.py _x_queue/YYYY-MM-DD.txt

The queue file format is:
    <post text>

    <source URL>
"""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import quote


X_INTENT_BASE = "https://x.com/intent/tweet?text="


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


def build_intent_url(tweet_text: str) -> str:
    return X_INTENT_BASE + quote(tweet_text, safe="")


def build_issue_body(path: Path, post_text: str, source_url: str) -> str:
    tweet_text = build_tweet_text(post_text, source_url)
    intent_url = build_intent_url(tweet_text)
    quoted = "\n".join(f"> {line}" if line else ">" for line in tweet_text.splitlines())
    return (
        f"## Daily cybersecurity post ready\n\n"
        f"Queue file: `{path.as_posix()}`\n\n"
        f"### One-tap post\n\n"
        f"[Open in X with the post pre-filled]({intent_url})\n\n"
        f"### Post text\n\n"
        f"{quoted}\n\n"
        f"After posting, close this issue."
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("queue_file", help="Path to _x_queue/YYYY-MM-DD.txt")
    args = parser.parse_args()
    path = Path(args.queue_file)
    post_text, source_url = parse_queue_file(path)
    print(build_issue_body(path, post_text, source_url))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
