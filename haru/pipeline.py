"""하루 1회 실행: 확인 → 선정 → 출처 재확인 → 제작 → 검사 → 07:00까지 대기 → 게시 → 기록."""
from __future__ import annotations
import os, shutil, subprocess, time
from datetime import date, datetime, timedelta
from pathlib import Path
from . import facebook, quality, render, topics, video, worldbank, writer
from .core import KST, ROOT, State, cfg, log, mask, now, sha


class Hold(RuntimeError):
    """게시하지 않고 멈춰야 하는 상태."""


def make(day: date, state: State, only: str | None = None) -> dict:
    """후보를 차례로 시도해 검사를 모두 통과한 콘텐츠 하나를 만든다."""
    pub = state.published()
    cands = topics.candidates(day, pub)
    if only:
        cands = [t for rows in topics.bank().values() for t in rows if only in (t["id"], t["category"])][:1]
    q, fails = cfg()["quality"], []
    for t in cands:
        try:
            if t["category"] == "data":
                t, ver = worldbank.build(t), {"status": "VERIFIED", "facts": ["세계은행 API 응답값"]}
            else:
                ver = topics.check_sources(t, day)
            if ver["status"] == "FAILED":
                raise ValueError(ver["why"])
            post = writer.compose(t, day.isoformat(), [p.get("intro", "") for p in pub[-30:]])
            bad = quality.text_check(post, pub)
            if bad:
                raise ValueError("본문 검사: " + "; ".join(bad))
            styles = [p.get("visual_style", "") for p in pub]
            skip: set[str] = set()
            scale = 1.0
            out = ROOT / "output" / day.isoformat()
            for attempt in range(q["max_repairs"] + 1):
                st = render.pick_style(post["category"], day.isoformat(), styles, skip)
                files, prob = render.render(post, st, out, scale, day.isoformat())
                bad_img = quality.image_check(files, st, pub)
                if not prob and not bad_img:
                    (out / "post.txt").write_text(post["body"], encoding="utf8")
                    return {"post": post, "files": files, "style": st, "verify": ver, "repairs": attempt, "fails": fails}
                log(f"디자인 보정 {attempt + 1}회: {(prob + bad_img)[:3]}")
                scale = .92 if prob else scale
                if bad_img:
                    skip.add(st)
            raise ValueError("디자인 검사: " + "; ".join((prob + bad_img)[:3]))
        except Exception as e:
            fails.append(f"{t['id']}: {mask(str(e))[:160]}")
            log(f"후보 제외 {fails[-1]}")
    raise Hold("쓸 수 있는 주제가 없습니다 → " + " | ".join(fails))


def window(t: datetime) -> tuple[datetime, datetime]:
    s = cfg()["schedule"]
    at = lambda x: t.replace(hour=int(x[:2]), minute=int(x[3:]), second=0, microsecond=0)
    return at(s["publish_at"]), at(s["publish_until"])


def push_state(msg: str) -> None:
    """Actions에서 state 브랜치로 저장. 실패하면 예외 → 게시 전이라면 게시하지 않는다."""
    if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("HARU_PUSH_STATE") == "true":
        subprocess.run(["bash", str(ROOT / "scripts/state_push.sh"), msg], check=True, timeout=120, cwd=ROOT)


def run(live: bool, ignore_window: bool = False, day: date | None = None, only: str | None = None) -> dict:
    t0, state = time.time(), State()
    today = day or now().date()
    prev = state.today(today)
    if prev and prev["status"] in ("PUBLISHED", "UNCERTAIN", "SCHEDULED", "PREPARED") and live:
        log(f"오늘은 이미 {prev['status']} → 건너뜀")
        return {**prev, "skipped": True}
    page = None
    if live:
        page = facebook.Page(os.environ.get("FB_PAGE_ID", ""), os.environ.get("FB_PAGE_ACCESS_TOKEN", ""), os.environ.get("FB_GRAPH_API_VERSION") or None)
        me = page.check()
        log(f"페이지 연결 확인: {me['name']}")
        if found := page.find_today(today):  # 이력이 사라졌어도 페이지를 보고 중복을 막는다
            rec = {**(prev or {}), "date": today.isoformat(), "status": "PUBLISHED", "facebook_post_id": found["id"], "permalink": found.get("permalink_url", "")}
            rec.setdefault("topic_id", "unknown"); rec.setdefault("category", "life"); rec.setdefault("title", found.get("message", "").split("\n")[0])
            state.put(rec); push_state(f"recover {today}")
            log("페이지에 오늘 게시물이 이미 있음 → 기록만 복구")
            return {**rec, "skipped": True}
        start, end = window(now())
        if not ignore_window and now() >= end:
            raise Hold("게시 가능 시간이 지났습니다 (다음 날 다시 실행)")
        if not ignore_window and (start - now()).total_seconds() > cfg()["schedule"]["max_wait_min"] * 60:
            log("너무 일찍 시작됨 → 이번 실행은 넘어감 (다음 예약이 게시)")
            return {"status": "TOO_EARLY", "date": today.isoformat(), "skipped": True}
    m = make(today, state, only)
    post = m["post"]
    rec = {"date": today.isoformat(), "status": "DRY_RUN", "category": post["category"], "topic_id": post["id"], "title": post["title"], "intro": post["intro"],
           "content_hash": sha(post["body"]), "visual_style": m["style"], "cover_hash": quality.dhash(m["files"][0]), "cards": len(m["files"]),
           "post_format": "carousel", "source_urls": [s["url"] for s in post["sources"]], "sources": [
               {"source_title": s["title"], "source_url": s["url"], "source_domain": s["url"].split("/")[2], "data_reference_date": post["ref"],
                "retrieval_date": now().isoformat(timespec="seconds"), "verified_facts": s["quotes"] or m["verify"]["facts"]} for s in post["sources"]],
           "fact_verification_status": m["verify"]["status"], "repairs": m["repairs"], "rejected": m["fails"], "ai_written": post["ai_written"],
           "stock": topics.stock(today, state.published())}
    if not live:
        rec["seconds"] = round(time.time() - t0, 1)
        return rec
    reel_cfg = cfg()["reel"]
    reel = None
    if reel_cfg["enabled"] and today.weekday() in reel_cfg["weekdays"]:
        try:
            reel = video.build(m["files"], m["files"][0].parent / "reel.mp4")
            rec["post_format"] = "reel"
        except Exception as e:
            log(f"영상 제작 실패 → 카드로 게시: {type(e).__name__}")
    if not ignore_window:
        wait = (window(now())[0] - now()).total_seconds()
        if wait > 0:
            log(f"07:00까지 {wait:.0f}초 대기")
            time.sleep(wait)
    if page.find_today(today):
        raise Hold("대기하는 사이 오늘 게시물이 생김 → 게시 안 함")
    # 보내기 직전에 '게시 중'을 남긴다. 여기서 끊기면 다음 실행이 페이지를 조회해 판단한다.
    if prev and prev["status"] == "PUBLISHING":
        state.put({**prev, "status": "UNCERTAIN", "error": "이전 실행이 게시 도중 끊겼고 페이지에서 찾지 못함"})
        push_state(f"uncertain {today}")
        raise Hold("이전 실행의 게시 여부가 불확실 → 다시 보내지 않음. 페이지를 확인해 주세요")
    state.put({**rec, "status": "PUBLISHING"}); push_state(f"publishing {today}")
    alts = [(s.get("title") or s["kicker"]).replace("\n", " ") for s in post["slides"]]
    try:
        try:
            pid = page.post_reel(reel, post["body"]) if reel else page.post_photos(m["files"], post["body"], alts)
        except facebook.FBError as e:
            if reel or e.kind in ("AUTH", "PERMISSION", "RATE_LIMIT"):
                raise
            log(f"여러 장 게시 실패({e}) → 요약 카드 1장으로 게시")
            rec["post_format"] = "single_photo"
            pid = page.post_photo(m["files"][-1], post["body"])
        rec |= {"status": "PUBLISHED", "facebook_post_id": pid, "permalink": page.permalink(pid)}
    except facebook.Uncertain as e:
        found = page.confirm(today)
        rec |= {"status": "PUBLISHED", "facebook_post_id": found["id"], "permalink": found.get("permalink_url", "")} if found else {"status": "UNCERTAIN", "error": str(e)}
    except facebook.FBError as e:
        rec |= {"status": "FAILED", "error": mask(str(e))[:300]}
    rec |= {"published_at": now().isoformat(timespec="seconds"), "seconds": round(time.time() - t0, 1)}
    state.put(rec)
    push_state(f"{rec['status'].lower()} {today}")
    return rec


def batch(start: date, days: int) -> list[dict]:
    """개인 프로필 예약용: 여러 날 치를 미리 만들고 PREPARED 로 기록한다. 이미 있는 날은 건너뛴다."""
    out = []
    for i in range(days):
        d, state = start + timedelta(days=i), State()
        if state.today(d):
            log(f"{d} 이미 있음 → 건너뜀")
            continue
        try:
            rec = {**run(False, day=d), "status": "PREPARED", "post_format": "profile_schedule"}
        except Hold as e:
            log(f"{d} 만들지 못함: {e}")
            continue
        State().put(rec)
        out.append(rec)
        log(f"{d} {rec['title']}")
    return out


def mark(d: date, status: str) -> None:
    state = State()
    rec = state.today(d)
    if not rec:
        raise Hold(f"{d} 기록 없음")
    state.put({**rec, "status": status, "marked_at": now().isoformat(timespec="seconds")})


def summary(r: dict) -> str:
    ok = lambda x: "SUCCESS" if x else "FAILED"
    made = "topic_id" in r and "cards" in r
    st = r.get("status")
    lines = ["# Facebook Auto Media", "", f"실행일: {r.get('date', now().date())}", "예정 시간: 07:00 KST",
             f"선정 분야: {cfg()['categories'].get(r.get('category'), '-')}", f"콘텐츠 제목: {r.get('title', '-')}", "",
             f"본문 생성: {ok(made)}", f"자료 검증: {r.get('fact_verification_status', 'FAILED' if not made else '-')}",
             f"이미지 제작: {ok(made)}", f"디자인 검사: {ok(made)}" + (f" (보정 {r['repairs']}회)" if r.get("repairs") else ""),
             f"Facebook 게시: {'SUCCESS' if st == 'PUBLISHED' else st}" + (" (이미 처리됨, 새로 게시하지 않음)" if r.get("skipped") else ""), "",
             f"이미지: {r.get('cards', 0)}장 / 화풍: {r.get('visual_style', '-')} / 형식: {r.get('post_format', '-')}",
             f"게시 ID: {r.get('facebook_post_id', '-')}", f"게시 URL: {r.get('permalink') or '-'}"]
    if r.get("error"):
        lines.append(f"오류: {r['error']}")
    if r.get("rejected"):
        lines.append("제외한 후보: " + " / ".join(r["rejected"]))
    if r.get("stock"):
        lines.append("남은 주제: " + ", ".join(f"{cfg()['categories'][k]} {v}" for k, v in r["stock"].items()))
    s = int(r.get("seconds", 0))
    return "\n".join(lines + ["", f"총 실행 시간: {s // 60:02d}:{s % 60:02d}"])
