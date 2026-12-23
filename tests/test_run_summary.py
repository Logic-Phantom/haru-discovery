"""공통 실행 요약 v1 스키마 검사 (네 저장소 공통)."""

import json

import pytest

from haru import run_summary as rs

OK = {"model_requested": "gemini-3.8-flash", "model_actual": "gemini-3.8-flash", "fallback_used": False, "status": "PASS"}


@pytest.fixture(autouse=True)
def _no_workflow_env(monkeypatch):
    monkeypatch.delenv("GITHUB_WORKFLOW", raising=False)


def _build(**kw):
    return rs.build("repo", "PASS", workflow="daily", **kw)


def test_all_fields_present_and_valid():
    s = _build(model=OK, analytics_status="ok")
    assert tuple(s) == rs.FIELDS and rs.problems(s) == []
    assert s["run_at_kst"].endswith("+09:00")


@pytest.mark.parametrize("field", rs.FIELDS)
def test_missing_field_is_rejected(field, tmp_path):
    s = _build()
    del s[field]
    assert rs.problems(s) and rs.write(tmp_path / "s.json", s) is False
    assert not (tmp_path / "s.json").exists()


@pytest.mark.parametrize("change", [
    {"prompt": "본문"}, {"schema_version": 2}, {"status": "OK"}, {"analytics_status": "quota"}, {"fallback_used": "no"},
    {"run_at_kst": "2026-12-23T07:00:00+00:00"}, {"run_at_kst": None}, {"error_code": "HTTP 401 token=abc"},
    {"model_actual": "AIzaSyA1234567890"}, {"repo": "a/b?key=1"},
])
def test_bad_or_sensitive_values_are_rejected(change):
    assert rs.problems({**_build(), **change})


def test_builder_drops_sensitive_text():
    s = _build(model={"model_requested": "프롬프트 원문", "model_actual": "AIzaSyA1234567890", "extra": "x"},
               error_code="Bearer ya29.abc123")
    assert s["model_requested"] is None and s["model_actual"] is None and s["error_code"] == "unknown"
    assert rs.problems(s) == []


def test_fallback_and_silent_model_change_are_told_apart():
    fallback = _build(model={**OK, "model_actual": "gemini-3.5-flash-lite", "fallback_used": True})
    silent = _build(model={**OK, "model_actual": "gemini-3.5-flash-lite"})
    assert fallback["fallback_used"] is True and not rs.model_replaced(fallback)
    assert silent["fallback_used"] is False and rs.model_replaced(silent)
    assert rs.model_replaced(_build(model={**OK, "model_actual": "gemini-3.8-flash-lite"}))
    assert not rs.model_replaced(_build(model={**OK, "model_actual": "gemini-3.8-flash-001"}))
    assert not rs.model_replaced(_build(model={**OK, "model_actual": "gemini-3.8-flash-preview-09-2026"}))
    assert not rs.model_replaced(_build())


def test_recording_writes_one_file_and_one_log_line(tmp_path, capsys):
    path = tmp_path / "run-summary.json"
    with rs.recording(path, "repo", "daily") as facts:
        facts.update(status="PASS", model=OK)
    lines = [x for x in capsys.readouterr().out.splitlines() if x.startswith(rs.MARKER)]
    assert len(lines) == 1 and json.loads(lines[0][len(rs.MARKER):]) == json.loads(path.read_text(encoding="utf-8"))


def test_recording_marks_exception_as_fail_and_reraises(tmp_path):
    path = tmp_path / "run-summary.json"
    with pytest.raises(ValueError), rs.recording(path, "repo", "daily"):
        raise ValueError("비밀이 섞인 문구 sk-123")
    text = path.read_text(encoding="utf-8")
    assert json.loads(text)["status"] == "FAIL" and json.loads(text)["error_code"] == "ValueError" and "sk-123" not in text


def test_unfinished_run_is_not_pass_and_write_failure_is_harmless(tmp_path):
    with rs.recording(tmp_path / "s.json", "repo", "daily"):
        pass
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))["status"] == "FAIL"
    (tmp_path / "file").write_text("x")
    with rs.recording(tmp_path / "file" / "s.json", "repo", "daily") as facts:   # 폴더를 만들 수 없는 자리
        facts["status"] = "PASS"


def test_add_analytics_keeps_run_result_of_same_day_only(tmp_path):
    path = tmp_path / "s.json"
    rs.write(path, _build(model=OK))
    rs.add_analytics(path, "repo", "daily", status="BLOCKED", analytics_status="no_scope", error_code="PERMISSION")
    s = json.loads(path.read_text(encoding="utf-8"))
    assert (s["status"], s["model_actual"], s["analytics_status"], s["error_code"]) == ("PASS", "gemini-3.8-flash", "no_scope", "PERMISSION")
    path.write_text(json.dumps({**s, "run_at_kst": "2026-01-01T07:00:00+09:00"}), encoding="utf-8")
    rs.add_analytics(path, "repo", "daily", status="BLOCKED", analytics_status="no_scope", error_code="PERMISSION")
    s = json.loads(path.read_text(encoding="utf-8"))
    assert s["status"] == "BLOCKED" and s["model_requested"] is None


# ---------------------------------------------------------------- 하루발견 연결
@pytest.fixture
def today(tmp_path, monkeypatch):
    from haru import __main__ as m

    monkeypatch.setattr(m, "ROOT", tmp_path)

    def go(result):
        def run(*a):
            if isinstance(result, Exception):
                raise result
            m.writer.LAST_CALL.update({**OK, "model_actual": "gemini-3.5-flash-lite", "fallback_used": True})
            return result
        monkeypatch.setattr(m.pipeline, "run", run)
        try:
            assert m.today_run(True, False, None, None) is result
        except Exception as e:
            assert e is result
        s = json.loads((tmp_path / "output" / "run-summary.json").read_text(encoding="utf-8"))
        assert rs.problems(s) == [] and s["repo"] == "haru-discovery" and s["analytics_status"] == "none"
        return s
    yield go
    m.writer.LAST_CALL.clear()


@pytest.mark.parametrize("status,expected", [("PUBLISHED", "PASS"), ("DRY_RUN", "PASS"), ("TOO_EARLY", "PASS"),
                                             ("FAILED", "FAIL"), ("UNCERTAIN", "PARTIAL")])
def test_today_status(today, status, expected):
    s = today({"status": status, "title": "제목은 넣지 않는다"})
    assert s["status"] == expected and s["fallback_used"] is True and s["model_actual"] == "gemini-3.5-flash-lite"
    assert s["error_code"] == (None if expected == "PASS" else status)


def test_today_errors_are_classified_without_text(today):
    from haru import facebook, pipeline

    assert [today(e)[k] for e in (pipeline.Hold("원문"),) for k in ("status", "error_code", "model_requested")] == ["BLOCKED", "hold", None]
    assert today(facebook.FBError("AUTH", "원문"))["status"] == "BLOCKED"
    assert today(facebook.FBError("RATE_LIMIT", "원문"))["status"] == "FAIL"
    assert today(ValueError("원문"))["error_code"] == "ValueError"
