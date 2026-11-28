import datetime as dt
from pathlib import Path

import yaml

import automation.draft as draft


class FakeResponse:
    def __init__(self, content=b"", text="", json_data=None, status_code=200):
        self.content = content
        self.text = text or content.decode("utf-8", errors="ignore")
        self._json = json_data
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


def setup_paths(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(draft, "ROOT", tmp_path)
    monkeypatch.setattr(draft, "QUEUE_DIR", tmp_path / "_x_queue")
    monkeypatch.setattr(draft, "LINKEDIN_QUEUE_DIR", tmp_path / "_linkedin_queue")
    monkeypatch.setattr(draft, "POSTS_DIR", tmp_path / "_posts")
    monkeypatch.setattr(draft, "COVERED_DIR", tmp_path / "automation" / "covered")
    (tmp_path / "automation").mkdir(parents=True, exist_ok=True)


def sample_feed():
    return b"""<?xml version='1.0'?><rss version='2.0'><channel>
    <item><title>Critical Router Vulnerability Exploited</title><link>https://example.com/router</link><pubDate>Sat, 28 Nov 2026 10:00:00 GMT</pubDate><description>Actively exploited CVE-2026-1234 in routers.</description></item>
    <item><title>Marketing Webinar</title><link>https://example.com/webinar</link><pubDate>Sat, 28 Nov 2026 09:00:00 GMT</pubDate><description>Sponsored webinar.</description></item>
    </channel></rss>"""


def test_draft_normal_path_with_forced_blog(monkeypatch, tmp_path: Path):
    setup_paths(monkeypatch, tmp_path)

    def fake_get(url, headers=None, timeout=None, **kwargs):
        if "known_exploited_vulnerabilities.json" in url:
            return FakeResponse(json_data={"vulnerabilities": []})
        if "example.com/router" in url:
            return FakeResponse(text="<html><body><p>Router vulnerability actively exploited. Patch now.</p></body></html>")
        return FakeResponse(content=sample_feed())

    monkeypatch.setattr(draft.requests, "get", fake_get)
    monkeypatch.setattr(draft.trafilatura, "extract", lambda *a, **k: "Router vulnerability actively exploited. Patch now.")

    ref = dt.datetime(2026, 11, 29, tzinfo=dt.timezone.utc)
    result = draft.draft(reference=ref, force_blog=True)

    assert result["drafted"] is True
    queue = tmp_path / "_x_queue" / "2026-11-29.txt"
    linkedin_queue = tmp_path / "_linkedin_queue" / "2026-11-29.txt"
    covered = tmp_path / "automation" / "covered" / "2026-11-29.txt"
    assert queue.exists()
    assert linkedin_queue.exists()
    assert covered.exists()
    assert "https://example.com/router" in covered.read_text(encoding="utf-8")
    queue_text = queue.read_text(encoding="utf-8")
    assert "Cybersecurity update:" in queue_text
    assert "https://example.com/router" in queue_text

    posts = list((tmp_path / "_posts").glob("2026-11-29-*.md"))
    assert len(posts) == 1
    post_text = posts[0].read_text(encoding="utf-8")
    assert "title:" in post_text
    assert "tags:" in post_text
    assert "source:" in post_text
    assert "## Summary" in post_text
    assert "Compiled from source material; reviewed and edited by the author." in post_text


def test_draft_fallback_when_feeds_fail(monkeypatch, tmp_path: Path):
    setup_paths(monkeypatch, tmp_path)

    def fake_get(url, headers=None, timeout=None, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(draft.requests, "get", fake_get)
    ref = dt.datetime(2026, 11, 29, tzinfo=dt.timezone.utc)
    result = draft.draft(reference=ref, force_blog=True)
    assert result["drafted"] is False
    assert result["reason"] == "no-candidates"
    assert not (tmp_path / "_x_queue").exists() or not list((tmp_path / "_x_queue").glob("*.txt"))


def test_dedupe_skips_covered(monkeypatch, tmp_path: Path):
    setup_paths(monkeypatch, tmp_path)
    covered_dir = tmp_path / "automation" / "covered"
    covered_dir.mkdir(parents=True, exist_ok=True)
    (covered_dir / "2026-11-28.txt").write_text("https://example.com/router\n", encoding="utf-8")

    def fake_get(url, headers=None, timeout=None, **kwargs):
        if "known_exploited_vulnerabilities.json" in url:
            return FakeResponse(json_data={"vulnerabilities": []})
        return FakeResponse(content=sample_feed())

    monkeypatch.setattr(draft.requests, "get", fake_get)
    monkeypatch.setattr(draft.trafilatura, "extract", lambda *a, **k: "")
    ref = dt.datetime(2026, 11, 29, tzinfo=dt.timezone.utc)
    result = draft.draft(reference=ref, force_blog=False)
    # router is covered, webinar is low value but may be selected only if nothing else; ensure covered url not reused
    if result["drafted"]:
        assert result["selected"].url != "https://example.com/router"


def test_workflow_yaml_is_valid():
    root = Path(__file__).resolve().parents[1]
    for name in [".github/workflows/draft-daily.yml", ".github/workflows/notify-on-merge.yml"]:
        data = yaml.safe_load((root / name).read_text(encoding="utf-8"))
        assert isinstance(data, dict)
        assert "jobs" in data
        # PyYAML may parse top-level 'on' as boolean True with YAML 1.1 rules.
        assert "on" in data or True in data
