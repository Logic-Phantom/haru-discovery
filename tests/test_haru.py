import json, sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
import httpx, pytest
from haru import core, facebook, pipeline, quality, render, topics, worldbank, writer

sys.path.insert(0, str(core.ROOT / "scripts"))
DAY = date(2026, 12, 3)


def simulate(n):
    pub = []
    for i in range(n):
        d = DAY + timedelta(days=i)
        c = topics.candidates(d, pub)[0]
        pub.append({"date": d.isoformat(), "category": c["category"], "topic_id": c["id"], "title": c["id"], "status": "PUBLISHED"})
    return pub


def test_five_categories_and_unique_ids():
    b = topics.bank()
    ids = [t["id"] for r in b.values() for t in r]
    assert len(b) == 5 and len(ids) == len(set(ids))


def test_same_day_same_pick():
    assert [t["id"] for t in topics.candidates(DAY, [])] == [t["id"] for t in topics.candidates(DAY, [])]


def test_200_days_no_gap_no_repeat_within_60():
    pub = simulate(200)
    last = {}
    for i, p in enumerate(pub):
        if p["topic_id"] in last:
            assert i - last[p["topic_id"]] > 60
        last[p["topic_id"]] = i


def test_first_weeks_balanced_and_not_consecutive():
    pub = simulate(25)
    assert all(a["category"] != b["category"] for a, b in zip(pub, pub[1:]))
    n = Counter(p["category"] for p in pub)
    assert len(n) == 5 and max(n.values()) - min(n.values()) <= 4


ALL = [t for c, r in topics.bank().items() if c != "data" for t in r]


@pytest.mark.parametrize("t", ALL, ids=lambda t: t["id"])
def test_topic_text_and_sources(t):
    p = writer.compose(t, "2026-12-03", [])
    assert quality.text_check(p, []) == []
    assert all(s["quotes"] and topics.allowed(s["url"]) for s in t["sources"])
    assert all((core.ROOT / f"assets/icons/{i}.svg").exists() for i in t["icons"])


def fake_wb(monkeypatch):
    val = {c: {y: 10.0 + i + y % 7 for y in range(2014, 2026)} for i, c in enumerate({**topics.PEERS, **topics.ASIA})}
    monkeypatch.setattr(worldbank, "fetch", lambda c, g: ({k: val[k] for k in g}, "2026.11.11"))


def test_data_posts(monkeypatch):
    fake_wb(monkeypatch)
    for t in topics.bank()["data"]:
        assert quality.text_check(writer.compose(worldbank.build(t), "2026-12-03", []), []) == []
        assert (core.ROOT / f"assets/icons/{t['icon']}.svg").exists()


def test_data_missing_year_not_compared(monkeypatch):
    monkeypatch.setattr(worldbank, "fetch", lambda c, g: ({k: ({2020 + i: 1.0} if k != "KOR" else {y: 1.0 for y in range(2010, 2020)}) for i, k in enumerate(g)}, "x"))
    with pytest.raises(ValueError):
        worldbank.build(next(t for t in topics.bank()["data"] if t["mode"] == "compare"))


def test_source_states(monkeypatch):
    t = ALL[0]
    resp = lambda code, text="": (lambda *a, **k: httpx.Response(code, text=text))
    page = "<p>" + " ".join(q for s in t["sources"] for q in s["quotes"]) + " filler" * 300 + "</p>"
    for r, want, day in ((resp(200, page), "VERIFIED", DAY), (resp(200, "<p>" + "x " * 900 + "</p>"), "FAILED", DAY), (resp(404), "FAILED", DAY),
                         (resp(503), "CACHED", DAY), (resp(403), "FAILED", DAY + timedelta(days=400))):
        monkeypatch.setattr(topics.httpx, "get", r)
        assert topics.check_sources(t, day)["status"] == want


def test_bad_text_rejected():
    p = writer.compose(ALL[0], "2026-12-03", [])
    assert quality.text_check({**p, "body": p["body"] + "\n충격 완치"}, [])
    assert quality.text_check({**p, "sources": [{"url": "https://blog.example.com/x"}]}, [])


def test_styles_readable():
    for s in render.STYLES.values():
        assert min(quality.contrast(s["ink"], s["bg"]), quality.contrast(s["on"], s["ac"]), quality.contrast(s["ink"], s["soft"])) >= 4.5
    assert render.pick_style("dog", "x", ["flat", "papercut"]) not in ("flat", "papercut")


def test_overflow_is_detected(tmp_path):
    p = writer.compose(ALL[0], "2026-12-03", [])
    p["slides"][3]["items"] = ["아주 긴 문장입니다 " * 40] * 4
    _, prob = render.render(p, "flat", tmp_path)
    assert prob


def test_token_is_masked(monkeypatch):
    monkeypatch.setenv("FB_PAGE_ACCESS_TOKEN", "SECRETTOKEN")
    assert "SECRET" not in core.mask("x SECRETTOKEN y access_token=SECRETTOKEN&z")


class Graph:
    """가짜 Graph API. mode: ok | timeout_posted | timeout_lost | perm | multi_fail"""

    def __init__(self, mode="ok"):
        self.mode, self.posts, self.feed = mode, [], 0

    def __call__(self, req):
        assert "access_token" not in str(req.url) and req.headers["authorization"] == "Bearer T"
        p = req.url.path
        J = lambda d, c=200: httpx.Response(c, json=d)
        if p.endswith("/me"):
            return J({"id": "1", "name": "시험 페이지"})
        if p.endswith("/published_posts"):
            return J({"data": self.posts})
        if p.endswith("/photos"):
            if b'name="published"' in req.content:
                return J({"id": f"ph{len(req.content)}"})
            self.add(); return J({"id": "p", "post_id": "1_9"})
        if p.endswith("/feed"):
            self.feed += 1
            if self.mode == "perm":
                return J({"error": {"code": 200, "message": "no"}}, 403)
            if self.mode == "multi_fail":
                return J({"error": {"code": 100, "message": "bad"}}, 400)
            if self.mode == "timeout_lost":
                raise httpx.ReadTimeout("t")
            self.add()
            if self.mode == "timeout_posted":
                raise httpx.ReadTimeout("t")
            return J({"id": "1_9"})
        return J({"permalink_url": "https://fb/1"})

    def add(self):
        t = datetime.now(core.KST).strftime("%Y-%m-%dT%H:%M:%S%z")
        self.posts.append({"id": "1_9", "message": "글\n#하루발견", "created_time": t, "permalink_url": "https://fb/1"})


@pytest.fixture
def live(monkeypatch, tmp_path):
    monkeypatch.setenv("HARU_STATE_DIR", str(tmp_path / "st"))
    monkeypatch.setenv("FB_PAGE_ID", "1"); monkeypatch.setenv("FB_PAGE_ACCESS_TOKEN", "T")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(facebook.time, "sleep", lambda s: None)
    img = tmp_path / "card_1.jpg"
    from PIL import Image
    Image.new("RGB", (1080, 1350)).save(img)
    post = writer.compose(ALL[0], "2026-12-03", [])
    monkeypatch.setattr(pipeline, "make", lambda *a, **k: {"post": post, "files": [img] * 5, "style": "flat", "verify": {"status": "VERIFIED", "facts": []}, "repairs": 0, "fails": []})

    def go(g):
        orig = facebook.Page.__init__
        monkeypatch.setattr(facebook.Page, "__init__", lambda s, a, b, v=None, http=None: orig(s, a, b, v, httpx.Client(transport=httpx.MockTransport(g))))
        r = pipeline.run(True, ignore_window=True)
        monkeypatch.setattr(facebook.Page, "__init__", orig)
        return r
    return go


def test_publish_once_then_skip(live):
    g = Graph()
    assert live(g)["status"] == "PUBLISHED"
    assert live(g)["skipped"] and g.feed == 1


def test_lost_history_still_no_duplicate(live, tmp_path):
    g = Graph(); live(g)
    (tmp_path / "st/history.json").unlink()
    assert live(g)["skipped"] and g.feed == 1


def test_timeout_but_posted(live):
    g = Graph("timeout_posted")
    assert live(g)["status"] == "PUBLISHED" and g.feed == 1


def test_timeout_unknown_never_resent(live):
    g = Graph("timeout_lost")
    assert live(g)["status"] == "UNCERTAIN"
    live(g)
    assert g.feed == 1


def test_crash_while_publishing_not_resent(live):
    st = core.State(); st.put({"date": core.now().date().isoformat(), "status": "PUBLISHING", "category": "life", "topic_id": "x", "title": "x"})
    g = Graph()
    with pytest.raises(pipeline.Hold):
        live(g)
    assert g.feed == 0


def test_permission_error_fails_without_fallback(live):
    g = Graph("perm")
    assert live(g)["status"] == "FAILED" and not g.posts


def test_multi_photo_fallback(live):
    g = Graph("multi_fail")
    r = live(g)
    assert r["status"] == "PUBLISHED" and r["post_format"] == "single_photo" and len(g.posts) == 1


def test_missing_secret():
    with pytest.raises(facebook.FBError):
        facebook.Page("", "")


def test_dispatch_script():
    import dispatch_daily as dd
    now = datetime(2026, 12, 3, 6, 45, tzinfo=core.KST)
    def runner(hist, runs):
        calls = []
        def f(a):
            calls.append(a)
            if "contents/history.json" in a[-1]:
                return 0, json.dumps(hist), ""
            return 0, json.dumps({"workflow_runs": runs}), ""
        return f, calls
    f, _ = runner([{"date": "2026-12-03", "status": "PUBLISHED"}], [])
    assert dd.run("a/b", runner=f, now=now) == (0, "already_published")
    f, _ = runner([], [{"created_at": "2026-12-02T21:40:00Z", "status": "in_progress"}])
    assert dd.run("a/b", runner=f, now=now) == (0, "already_running")
    f, c = runner([], [])
    assert dd.run("a/b", runner=f, now=now) == (0, "dispatched") and "daily-facebook.yml/dispatches" in " ".join(c[-1])


def test_scheduled_day_is_not_published_again(live):
    st = core.State()
    st.put({"date": core.now().date().isoformat(), "status": "SCHEDULED", "category": "life", "topic_id": "x", "title": "x"})
    g = Graph()
    assert live(g)["skipped"] and g.feed == 0 and len(st.published()) == 1


# ---------------------------------------------------------------- Gemini 도입 문장 (가짜 응답)
def _gemini(monkeypatch, status, payload):
    sent = []
    def post(url, **kw):
        sent.append((url, kw["json"]))
        return httpx.Response(status, json=payload, request=httpx.Request("POST", url))
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(writer.httpx, "post", post)
    return sent


def test_gemini_intro_reads_3x_response(monkeypatch, capsys):
    intro = "냉장고 문을 열고 한참 서 있던 적 있으신가요?"
    body = json.dumps({"intro": intro}, ensure_ascii=False)
    sent = _gemini(monkeypatch, 200, {"modelVersion": "gemini-other", "candidates": [{"content": {"parts": [
        {"text": "생각", "thought": True}, {"text": body[:9]}, {"text": body[9:]}]}}]})
    assert writer.gemini_intro({"title": "제목", "intro": "기존"}, []) == intro
    assert "gemini-3.8-flash" in sent[0][0] and "temperature" not in sent[0][1]["generationConfig"]
    out = capsys.readouterr()
    assert "gemini-other" in out.out + out.err


@pytest.mark.parametrize("status,payload", [(429, {}), (500, {}), (200, {}), (200, {"candidates": [{"content": {"parts": [{"text": "x", "thought": True}]}}]})])
def test_gemini_failure_uses_prepared_intro(monkeypatch, status, payload):
    sent = _gemini(monkeypatch, status, payload)
    t = topics.candidates(DAY, [])[0]
    c = writer.compose(t, DAY.isoformat(), [])
    assert c["intro"] == t["intro"] and c["ai_written"] is False
    assert [u.rsplit("/", 1)[-1].split(":")[0] for u, _ in sent] == ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    assert writer.LAST_CALL["status"] == "FAIL" and writer.LAST_CALL["fallback_used"] is True


@pytest.mark.parametrize("status", [429, 400, 500])
def test_gemini_falls_back_to_next_free_model(monkeypatch, status):
    intro = "냉장고 문을 열고 한참 서 있던 적 있으신가요?"
    ok = {"modelVersion": "gemini-3.5-flash-lite", "candidates": [{"content": {"parts": [{"text": json.dumps({"intro": intro})}]}}]}
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(writer.httpx, "post", lambda url, **kw: httpx.Response(200, json=ok) if "3.5" in url else httpx.Response(status, json={}))
    assert writer.gemini_intro({"title": "제목", "intro": "기존"}, []) == intro
    assert writer.LAST_CALL == {"model_requested": "gemini-3.8-flash", "model_actual": "gemini-3.5-flash-lite", "fallback_used": True, "status": "PASS"}
