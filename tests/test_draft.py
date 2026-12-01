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
    assert "## Technical details" in post_text
    assert "## Summary" not in post_text            # repetitive summary section removed
    assert "Compiled from source material; verify against the original sources before publishing." in post_text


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


# --- regression tests for pipeline improvements ---

def test_clean_text_strips_feed_ellipsis_marker():
    assert draft.clean_text("Something happened. [...]", 200) == "Something happened."
    assert draft.clean_text("A [...] B", 200) == "A B"


def test_tweet_length_counts_urls_as_23():
    text = "x" * 100 + "\n\nhttps://example.com/" + "y" * 200
    # URL counts as 23, not its raw length
    assert draft.tweet_length(text) == 100 + 2 + draft.X_URL_CHARS


def test_validate_draft_checks_final_tweet_with_url():
    cand = draft.Candidate(title="t", url="https://example.com/" + "u" * 50, source="s", published=None, summary="s")
    long_post = "w" * 260
    issues = draft.validate_draft(cand, long_post, "linkedin")
    assert "x post too long" in issues


def test_build_x_post_leaves_room_for_appended_url():
    cand = draft.Candidate(title="T" * 500, url="https://example.com/story", source="s", published=None, summary="")
    post = draft.build_x_post(cand)
    final = post + "\n\n" + cand.url
    assert draft.tweet_length(final) <= draft.X_TWEET_MAX_CHARS


def test_main_returns_nonzero_on_fatal(monkeypatch, tmp_path):
    monkeypatch.setattr(draft.sys, "argv", ["draft.py"])
    def boom(**kwargs):
        raise RuntimeError("kaboom")
    monkeypatch.setattr(draft, "draft", boom)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert draft.main() == 1
    assert "kaboom" in summary.read_text(encoding="utf-8")


def test_main_returns_nonzero_when_no_draft(monkeypatch, tmp_path):
    monkeypatch.setattr(draft.sys, "argv", ["draft.py"])
    monkeypatch.setattr(draft, "draft", lambda **kwargs: {"drafted": False, "reason": "no-candidates"})
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert draft.main() == 1
    assert "no-candidates" in summary.read_text(encoding="utf-8")


def test_main_returns_zero_when_drafted(monkeypatch, capsys):
    monkeypatch.setattr(draft.sys, "argv", ["draft.py"])
    selected = draft.Candidate(title="t", url="https://example.com", source="s", published=None, summary="")
    monkeypatch.setattr(draft, "draft", lambda **kwargs: {
        "drafted": True, "selected": selected, "queue_path": "q", "linkedin_queue_path": "l",
        "blog_path": None, "covered_path": "c",
    })
    assert draft.main() == 0


def test_http_get_retries_transient_then_succeeds(monkeypatch):
    calls = {"n": 0}
    class Ok:
        status_code = 200
        def raise_for_status(self): pass
    def flaky(url, headers=None, timeout=None, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise draft.requests.RequestException("boom")
        return Ok()
    monkeypatch.setattr(draft.requests, "get", flaky)
    monkeypatch.setattr(draft.time, "sleep", lambda *_: None)
    resp = draft.http_get("https://example.com")
    assert isinstance(resp, Ok)
    assert calls["n"] == 2


def test_dedupe_skips_already_covered_cve(monkeypatch):
    cand = draft.Candidate(title="CVE-2026-1234: thing", url="https://example.com/x", source="s",
                           published=None, summary="", kind="kev", cve_id="CVE-2026-1234")
    out = draft.dedupe_candidates([cand], covered=set(), covered_cves={"CVE-2026-1234"})
    assert out == []


def test_tags_not_set_from_article_body():
    cand = draft.Candidate(title="Breach exposes records", url="https://example.com", source="s",
                           published=None, summary="Data breach at a vendor.")
    article = "Affected users should watch for phishing and malware attempts."
    post = draft.build_blog_markdown(cand, article, "2026-11-29")
    tags_line = [l for l in post.splitlines() if l.startswith("tags:")][0]
    assert "phishing" not in tags_line
    assert "malware" not in tags_line
    assert "breach" in tags_line


def test_removed_sections_and_no_repetition():
    cand = draft.Candidate(title="t", url="https://example.com", source="s", published=None, summary="a summary")
    post = draft.build_blog_markdown(cand, "article text", "2026-11-29")
    # removed boilerplate sections
    assert "## What defenders should do" not in post
    assert "## What is unknown" not in post
    # repetitive summary section removed; factual description retained in front matter
    assert "## Summary" not in post
    assert 'description: "a summary"' in post
    assert post.count("a summary") <= 1                     # summary not duplicated in body
    assert "## Sources" in post and "## Impact" in post     # kept


def test_kind_specific_impact_retained():
    breach = draft.Candidate(title="Breach exposes records", url="https://example.com", source="s",
                             published=None, summary="data breach", kind="rss")
    vuln = draft.Candidate(title="CVE-2026-1 vulnerability", url="https://example.com", source="s",
                           published=None, summary="vulnerability", kind="rss")
    assert "data may have been exposed" in draft.build_blog_markdown(breach, "", "2026-11-29").lower()
    assert "exploit" in draft.build_blog_markdown(vuln, "", "2026-11-29").lower()


def test_blog_date_has_timezone():
    cand = draft.Candidate(title="t", url="https://example.com", source="s", published=None, summary="s")
    post = draft.build_blog_markdown(cand, "", "2026-11-29")
    assert "date: 2026-11-29 00:00:00 +0000" in post


# --- regression tests: short factual lead + context + source-attributed note (X & LinkedIn only) ---

def _cand(**kw):
    base = dict(title="CVE-2026-1 vulnerability in Example", url="https://example.com/story",
                source="Example Sec", published=dt.datetime(2026, 11, 28, tzinfo=dt.timezone.utc),
                summary="An issue was found.", kind="rss", cve_id="")
    base.update(kw)
    return draft.Candidate(**base)


def test_x_post_single_line_with_context_and_note():
    c = _cand(kind="kev", cve_id="CVE-2026-1")
    post = draft.build_x_post(c)
    assert "\n" not in post                      # X queue splits on blank line; make_intent flattens
    assert post.startswith("Cybersecurity update:")
    assert "CVE-2026-1" in post                  # short factual context
    assert "source Example Sec" in post
    assert "published 2026-11-28" in post
    assert draft.SOURCE_ATTRIBUTED_NOTE_X in post
    # final published tweet (with appended URL) still fits X
    assert draft.tweet_length(post + "\n\n" + c.url) <= draft.X_TWEET_MAX_CHARS


def test_x_post_validated_with_context_fits():
    c = _cand(title="T" * 400)
    post = draft.build_x_post(c)
    assert draft.validate_draft(c, post, "linkedin") == []


def test_linkedin_adds_context_and_source_attributed_note():
    c = _cand(kind="kev", cve_id="CVE-2026-1")
    out = draft.build_linkedin_post(c)
    assert out.startswith("Cybersecurity update:")
    assert "Context:" in out
    assert "CISA KEV" in out
    assert "CVE-2026-1" in out
    assert "source Example Sec" in out
    assert draft.SOURCE_ATTRIBUTED_NOTE_LINKEDIN in out
    assert f"Source: {c.url}" in out


def test_social_changes_do_not_inject_social_preamble_into_blog():
    c = _cand()
    post = draft.build_blog_markdown(c, "article text", "2026-11-29")
    # no social 'Context'/'source-attributed' preamble injected into the blog
    assert draft.SOURCE_ATTRIBUTED_NOTE_LINKEDIN not in post
    assert draft.SOURCE_ATTRIBUTED_NOTE_X not in post
    assert "## Technical details" in post and "## Sources" in post


# --- regression tests: no trailing '....'/'…'; technical details as paragraphs; repetition removed ---

def test_no_ellipsis_at_end_of_description_or_summary():
    long_summary = ("Sentence one is here. Sentence two follows it. " * 30) + "final words [...]"
    cand = draft.Candidate(title="t", url="https://example.com", source="s", published=None, summary=long_summary)
    post = draft.build_blog_markdown(cand, "article body text.", "2026-11-29")
    # front-matter description
    desc = [l for l in post.splitlines() if l.startswith("description:")][0]
    assert not desc.rstrip('"').rstrip().endswith(("…", "...", "[...]"))
    # nothing in the generated post ends with a truncation marker
    for line in post.splitlines():
        assert not line.rstrip().endswith(("…", "...", "[...]")), line
    # no '[...]' marker anywhere
    assert "[...]" not in post
    assert "…" not in post


def test_clean_text_truncates_without_ellipsis_at_boundary():
    text = "Alpha beta gamma. Delta epsilon zeta. Eta theta iota. " * 10
    out = draft.clean_text(text, 40)
    assert len(out) <= 40
    assert not out.endswith(("…", "...", "[...]"))
    assert out.endswith((".", "!", "?")) or " " not in out[-1:]   # sentence or word boundary
    assert "Alpha beta gamma." in out


def test_clean_paragraphs_preserves_and_reflows():
    raw = "Para one sentence one. Sentence two.\n\nPara two here.\n\n" + ("Long para sentence. " * 12)
    out = draft.clean_paragraphs(raw, limit=10000, max_sentences_per_para=2)
    paras = [p for p in out.split("\n\n") if p]
    assert len(paras) >= 3                       # source breaks kept; long para reflowed
    assert "Para one sentence one. Sentence two." in out
    assert not out.endswith(("…", "..."))
    assert "[...]" not in out


def test_technical_details_rendered_as_paragraphs():
    cand = draft.Candidate(title="t", url="https://example.com", source="s", published=None, summary="s")
    article = ("First paragraph of technical detail. It has two sentences.\n\n"
               "Second paragraph explains more. Another sentence here.\n\n"
               "Third paragraph adds context. Final sentence.")
    post = draft.build_blog_markdown(cand, article, "2026-11-29")
    tech = post.split("## Technical details", 1)[1].split("## Impact", 1)[0]
    assert tech.count("\n\n") >= 2               # multiple paragraphs
    assert not tech.rstrip().endswith(("…", "..."))


def test_technical_details_no_trailing_ellipsis():
    cand = draft.Candidate(title="t", url="https://example.com", source="s", published=None, summary="s")
    long_article = ("Detail sentence number one. " * 400)
    post = draft.build_blog_markdown(cand, long_article, "2026-11-29")
    tech = post.split("## Technical details", 1)[1].split("## Impact", 1)[0].strip()
    assert not tech.endswith(("…", "..."))
    assert len(tech) <= draft.TECHNICAL_CHARS + 50


# --- regression tests: Technical details not functioning well ---

def test_clean_paragraphs_preserves_markdown_lists():
    raw = ("Exposed data includes:\n"
           "- Customer numbers\n"
           "- Gender\n"
           "- Dates of birth\n"
           "- Purchased product names\n\n"
           "Closing sentence follows.")
    out = draft.clean_paragraphs(raw, 10000)
    # list items stay on their own contiguous lines, not flattened into "- a - b - c"
    assert "- Customer numbers\n- Gender\n- Dates of birth\n- Purchased product names" in out
    assert "- Customer numbers - Gender" not in out
    assert "- Customer numbers -" not in out
    # list separated from prose by a blank line
    assert "Exposed data includes:\n\n- Customer numbers" in out
    assert "- Purchased product names\n\nClosing sentence follows." in out


def test_clean_paragraphs_preserves_ordered_lists_and_not_reflowed():
    raw = ("Steps:\n"
           "1. Patch the plugin. Two sentences here. Third sentence. Fourth sentence.\n"
           "2. Restart the service.\n"
           "3. Verify.")
    out = draft.clean_paragraphs(raw, 10000)
    # ordered list preserved; list item with many sentences NOT reflowed/split
    assert "1. Patch the plugin. Two sentences here. Third sentence. Fourth sentence." in out
    assert "1. Patch the plugin.\n\nTwo sentences" not in out
    assert "2. Restart the service." in out and "3. Verify." in out


def test_technical_details_preserves_source_lists():
    cand = draft.Candidate(title="Breach exposes records", url="https://example.com", source="s",
                           published=None, summary="data breach", kind="rss")
    article = ("The exposed data types include:\n"
               "- Customer numbers\n- Gender\n- Dates of birth\n\n"
               "No passwords were exposed.")
    post = draft.build_blog_markdown(cand, article, "2026-11-29")
    tech = post.split("## Technical details", 1)[1].split("## Impact", 1)[0]
    assert "- Customer numbers\n- Gender\n- Dates of birth" in tech
    assert "- Customer numbers - Gender" not in tech


def test_blog_day_prefers_candidate_with_article_text(monkeypatch, tmp_path):
    setup_paths(monkeypatch, tmp_path)
    ref = dt.datetime(2026, 11, 27, tzinfo=dt.timezone.utc)   # Friday -> blog day (BLOG_WEEKDAYS=4)
    monkeypatch.setenv("BLOG_WEEKDAYS", "4")
    c1 = draft.Candidate(title="Story one vulnerability", url="https://example.com/a", source="s", published=None, summary="x", kind="rss")
    c2 = draft.Candidate(title="Story two vulnerability", url="https://example.com/b", source="s", published=None, summary="y", kind="rss")
    monkeypatch.setattr(draft, "select_candidates", lambda *a, **k: [c1, c2])

    def fake_fetch(url):
        if url == "https://example.com/a":
            return ""                       # no article text extracted
        return "Real technical detail about the vulnerability. Patch it."
    monkeypatch.setattr(draft, "fetch_article_text", fake_fetch)

    result = draft.draft(reference=ref, force_blog=False)
    assert result["drafted"] is True
    # socially-valid first candidate has no article; blog day prefers one with technical detail
    assert result["selected"].url == "https://example.com/b"
    assert result["blog_path"]
    blog = (tmp_path / "_posts").glob("2026-11-27-*.md")
    post = list(blog)[0].read_text(encoding="utf-8")
    assert "Real technical detail about the vulnerability." in post
    assert "Technical details were limited in the extracted source text." not in post


def test_blog_day_still_drafts_when_no_article_text(monkeypatch, tmp_path):
    setup_paths(monkeypatch, tmp_path)
    ref = dt.datetime(2026, 11, 27, tzinfo=dt.timezone.utc)   # Friday -> blog day
    monkeypatch.setenv("BLOG_WEEKDAYS", "4")
    c1 = draft.Candidate(title="Lonely vulnerability", url="https://example.com/a", source="s", published=None, summary="x", kind="rss")
    monkeypatch.setattr(draft, "select_candidates", lambda *a, **k: [c1])
    monkeypatch.setattr(draft, "fetch_article_text", lambda url: "")

    result = draft.draft(reference=ref, force_blog=False)
    assert result["drafted"] is True            # social draft still produced
    assert result["blog_path"]                  # blog still written as last resort
    post = list((tmp_path / "_posts").glob("2026-11-27-*.md"))[0].read_text(encoding="utf-8")
    assert "## Technical details" in post
    assert "Technical details were limited in the extracted source text." in post   # honest fallback
