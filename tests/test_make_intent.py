from pathlib import Path

from automation.make_intent import build_intent_url, build_issue_body, build_tweet_text, parse_queue_file


def test_parse_queue_file(tmp_path: Path):
    p = tmp_path / "2026-11-29.txt"
    p.write_text("Cybersecurity update: Example\n\nhttps://example.com/story\n", encoding="utf-8")
    post, url = parse_queue_file(p)
    assert post == "Cybersecurity update: Example"
    assert url == "https://example.com/story"


def test_build_intent_url_encodes_text():
    url = build_intent_url("Hello world\n\nhttps://example.com")
    assert url.startswith("https://x.com/intent/tweet?text=")
    assert "Hello%20world" in url
    assert "https%3A%2F%2Fexample.com" in url


def test_build_issue_body_contains_link_and_blockquote(tmp_path: Path):
    p = tmp_path / "_x_queue" / "2026-11-29.txt"
    p.parent.mkdir(parents=True)
    body = build_issue_body(p, "Cybersecurity update: Example", "https://example.com/story")
    assert "[Open in X with the post pre-filled](https://x.com/intent/tweet?text=" in body
    assert "> Cybersecurity update: Example" in body
    assert "> https://example.com/story" in body
    assert "close this issue" in body.lower()


def test_build_tweet_text_appends_source():
    assert build_tweet_text("Headline", "https://example.com") == "Headline\n\nhttps://example.com"


def test_build_issue_body_includes_linkedin(tmp_path: Path):
    p = tmp_path / "_x_queue" / "2026-11-29.txt"
    p.parent.mkdir(parents=True)
    body = build_issue_body(p, "Cybersecurity update: Example", "https://example.com/story", linkedin_text="LinkedIn draft")
    assert "Open LinkedIn share dialog" in body
    assert "linkedin.com/sharing/share-offsite/?url=" in body
    assert "LinkedIn draft" in body
