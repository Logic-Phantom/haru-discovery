from __future__ import annotations
import argparse, os, sys, json, getpass, subprocess
from collections import Counter
from datetime import date, timedelta
from difflib import SequenceMatcher
from . import facebook, pipeline, render, run_summary, topics, video, worldbank, writer
from .core import ROOT, State, cfg, load_env, log, mask, now


def emit(r: dict) -> None:
    text = pipeline.summary(r)
    print("\n" + text)
    if p := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(p, "a", encoding="utf8") as f:
            f.write(text.replace("\n", "  \n") + "\n")


OUTCOME = {"PUBLISHED": "PASS", "DRY_RUN": "PASS", "TOO_EARLY": "PASS", "SCHEDULED": "PASS", "PREPARED": "PASS",
           "FAILED": "FAIL"}   # 나머지(UNCERTAIN 등 게시 여부가 확실하지 않은 상태)는 PARTIAL


def today_run(live: bool, ignore_window: bool, day: date | None, only: str | None) -> dict:
    """오늘 실행 + 공통 실행 요약 1개 (docs/RUN_SUMMARY_SCHEMA.md). 결과와 예외는 그대로 돌려준다."""
    with run_summary.recording(ROOT / "output" / "run-summary.json", "haru-discovery", "daily-facebook") as facts:
        writer.LAST_CALL.clear()
        try:
            r = pipeline.run(live, ignore_window, day, only)
        except pipeline.Hold:
            facts.update(status="BLOCKED", error_code="hold")
            raise
        except facebook.FBError as e:
            facts.update(status="BLOCKED" if e.kind in ("AUTH", "PERMISSION") else "FAIL", error_code=e.kind)
            raise
        finally:
            facts["model"] = dict(writer.LAST_CALL)
        facts["status"] = OUTCOME.get(r["status"], "PARTIAL")
        if facts["status"] != "PASS":
            facts["error_code"] = r["status"]
        return r


def page() -> facebook.Page:
    return facebook.Page(os.environ.get("FB_PAGE_ID", ""), os.environ.get("FB_PAGE_ACCESS_TOKEN", ""), os.environ.get("FB_GRAPH_API_VERSION") or None)


def setup_auth(repo: str) -> None:
    """사용자가 직접 실행: 짧은 토큰 → 긴 토큰 → 만료 없는 페이지 토큰 → GitHub Secrets. 화면에 토큰을 찍지 않는다."""
    import httpx
    g = f"https://graph.facebook.com/{cfg()['facebook']['version']}"
    app, secret = input("앱 ID: ").strip(), getpass.getpass("앱 시크릿 코드(보이지 않음): ").strip()
    short = getpass.getpass("그래프 API 탐색기의 사용자 토큰(보이지 않음): ").strip()
    r = httpx.post(f"{g}/oauth/access_token", data={"grant_type": "fb_exchange_token", "client_id": app, "client_secret": secret, "fb_exchange_token": short}, timeout=30).json()
    if "access_token" not in r:
        sys.exit("토큰 교환 실패: " + str(r.get("error", {}).get("message")))
    head = {"Authorization": "Bearer " + r["access_token"]}
    pages = httpx.get(f"{g}/me/accounts", params={"fields": "id,name,access_token"}, headers=head, timeout=30).json().get("data", [])
    if not pages:
        sys.exit("관리하는 페이지가 보이지 않습니다. 토큰을 만들 때 페이지를 선택했는지 확인하세요.")
    for i, p in enumerate(pages):
        print(f"  {i + 1}. {p['name']}")
    p = pages[int(input("게시할 페이지 번호: ")) - 1]
    d = httpx.post(f"{g}/debug_token", params={"input_token": p["access_token"]}, headers={"Authorization": f"Bearer {app}|{secret}"}, timeout=30)
    d = (d if d.status_code == 200 else httpx.get(f"{g}/debug_token", params={"input_token": p["access_token"]}, headers={"Authorization": f"Bearer {app}|{secret}"}, timeout=30)).json().get("data", {})
    print("만료:", "없음" if d.get("expires_at") == 0 else d.get("expires_at"), "/ 권한:", ", ".join(d.get("scopes", [])))
    if "pages_manage_posts" not in d.get("scopes", []):
        sys.exit("pages_manage_posts 권한이 없습니다. 탐색기에서 추가한 뒤 다시 실행하세요.")
    for k, v in (("FB_PAGE_ID", p["id"]), ("FB_PAGE_ACCESS_TOKEN", p["access_token"])):
        subprocess.run(["gh", "secret", "set", k, "-R", repo], input=v, text=True, check=True)
    print(f"완료: '{p['name']}' 페이지를 {repo} Secrets에 등록했습니다.")


def main() -> int:
    load_env()
    ap = argparse.ArgumentParser(prog="haru")
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("today", "preview", "video"):
        x = sp.add_parser(n)
        x.add_argument("--date")
        x.add_argument("--topic", help="주제 ID 또는 분야(life·work·data·dog·world)")
    sp.choices["today"].add_argument("--live", action="store_true")
    sp.choices["today"].add_argument("--ignore-window", action="store_true")
    x = sp.add_parser("pick"); x.add_argument("--days", type=int, default=60)
    x = sp.add_parser("history"); x.add_argument("-n", type=int, default=10)
    x = sp.add_parser("dup"); x.add_argument("text")
    x = sp.add_parser("setup-auth"); x.add_argument("--repo", default="Logic-Phantom/haru-discovery")
    x = sp.add_parser("batch"); x.add_argument("--start", required=True); x.add_argument("--days", type=int, default=7)
    x = sp.add_parser("mark"); x.add_argument("date"); x.add_argument("status", choices=["SCHEDULED", "PUBLISHED", "PREPARED"])
    sp.add_parser("verify"); sp.add_parser("auth"); sp.add_parser("stock")
    a = ap.parse_args()
    day = date.fromisoformat(a.date) if getattr(a, "date", None) else None
    try:
        if a.cmd == "today":
            on = os.environ.get("PUBLISH_ENABLED", "").lower() == "true" and os.environ.get("DRY_RUN", "false").lower() != "true"
            live = a.live and on
            if a.live and not on:
                log("PUBLISH_ENABLED 가 true 가 아니거나 DRY_RUN → 만들기만 합니다 (게시 안 함)")
            if live and (a.date or a.topic):
                sys.exit("실제 게시에는 --date/--topic 을 쓸 수 없습니다")
            r = today_run(live, a.ignore_window, day, a.topic)
            emit(r)
            return 0 if r["status"] in ("PUBLISHED", "DRY_RUN", "TOO_EARLY") else 1
        if a.cmd in ("preview", "video"):
            r = pipeline.run(False, day=day, only=a.topic)
            emit(r)
            out = ROOT / "output" / r["date"]
            if a.cmd == "video":
                print(video.build(sorted(out.glob("card_*.jpg")), out / "reel.mp4"))
            print("결과:", out)
        elif a.cmd == "batch":
            print(len(pipeline.batch(date.fromisoformat(a.start), a.days)), "일 치를 만들었습니다 → output/날짜")
        elif a.cmd == "mark":
            pipeline.mark(date.fromisoformat(a.date), a.status)
        elif a.cmd == "pick":
            pub, d0 = [], now().date()
            for i in range(a.days):
                d = d0 + timedelta(days=i)
                c = topics.candidates(d, pub)
                if not c:
                    print(d, "후보 없음"); continue
                pub.append({"date": d.isoformat(), "category": c[0]["category"], "topic_id": c[0]["id"]})
                print(d, cfg()["categories"][c[0]["category"]], c[0]["id"])
            print(Counter(p["category"] for p in pub))
        elif a.cmd == "history":
            for i in State().items[-a.n:]:
                print(i["date"], i["status"], i.get("title"), i.get("permalink", ""), i.get("error", ""))
        elif a.cmd == "dup":
            for rows in topics.bank().values():
                for t in rows:
                    s = SequenceMatcher(None, a.text, t.get("title", t.get("name", ""))).ratio()
                    if s > .4:
                        print(f"{s:.2f}", t["id"], t.get("title", t.get("name")))
        elif a.cmd == "stock":
            print(topics.stock(now().date(), State().published()))
        elif a.cmd == "auth":
            me = page().check()
            print("연결됨:", me["name"])
        elif a.cmd == "setup-auth":
            setup_auth(a.repo)
        elif a.cmd == "verify":
            bad = 0
            for cat, rows in topics.bank().items():
                for t in rows if cat != "data" else []:
                    v = topics.check_sources(t, now().date())
                    bad += v["status"] == "FAILED"
                    print(t["id"], v["status"], v.get("why", ""))
            return 1 if bad else 0
        return 0
    except (pipeline.Hold, facebook.FBError, facebook.Uncertain) as e:
        msg = mask(str(e))
        log(f"중단: {msg}")
        emit({"date": str(now().date()), "status": "HOLD", "error": msg})
        return 1


if __name__ == "__main__":
    sys.exit(main())
