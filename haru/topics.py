"""주제 은행, 분야·주제 선정, 출처 재확인."""
from __future__ import annotations
import random, re
from datetime import date, timedelta
from urllib.parse import urlparse
import httpx, yaml
from bs4 import BeautifulSoup
from .core import ROOT, UA, cfg, log

PEERS = {"KOR": "한국", "JPN": "일본", "USA": "미국", "DEU": "독일", "FRA": "프랑스", "CHN": "중국"}
ASIA = {"KOR": "한국", "JPN": "일본", "CHN": "중국", "VNM": "베트남", "THA": "태국", "SGP": "싱가포르"}


def bank() -> dict[str, list[dict]]:
    out = {}
    for cat in cfg()["categories"]:
        rows = yaml.safe_load((ROOT / f"config/topics/{cat}.yaml").read_text(encoding="utf8"))
        if cat == "data":
            rows = [{**r, "id": f"data_{r['id']}_{m}", "mode": m} for r in rows for m in ("trend", "compare", "asia")]
        out[cat] = [{**r, "category": cat} for r in rows]
    return out


def candidates(day: date, published: list[dict]) -> list[dict]:
    """날짜 시드로 오늘의 후보를 순서대로 돌려준다. 같은 날짜·같은 이력이면 항상 같은 순서."""
    s = cfg()["selection"]
    rng = random.Random(f"haru-{day.isoformat()}")
    past = [p for p in published if p["date"] < day.isoformat()]
    since = lambda n: (day - timedelta(days=n)).isoformat()
    recent = [p for p in past if p["date"] >= since(s["window_days"])]
    cool = {p["topic_id"] for p in past if p["date"] >= since(s["topic_cooldown_days"])}
    # 데이터 분야는 같은 지표의 추이/비교를 2주 안에 잇달아 쓰지 않는다
    stems = {p["topic_id"].rsplit("_", 1)[0] for p in past if p["category"] == "data" and p["date"] >= since(10)}
    yesterday = {p["category"] for p in past if p["date"] == since(1)}
    pool = {}
    for cat, rows in bank().items():
        ok = [r for r in rows if r["id"] not in cool and not (cat == "data" and r["id"].rsplit("_", 1)[0] in stems)]
        rng.shuffle(ok)
        pool[cat] = ok
    order, cats = [], list(pool)
    count = {c: sum(p["category"] == c for p in recent) for c in cats}
    first = [c for c in cats if c not in yesterday]
    while first:
        c = rng.choices(first, [1 / (1 + count[x]) ** 2 for x in first])[0]
        first.remove(c)
        order.append(c)
    order += [c for c in cats if c in yesterday]
    # 첫 분야에서 2개, 나머지 분야에서 1개씩, 그다음 남은 것
    main = pool[order[0]]
    res = main[:2] + [pool[c][0] for c in order[1:] if pool[c]]
    return res[: s["max_attempts"] + 1] if res else []


def stock(day: date, published: list[dict]) -> dict[str, int]:
    cut = (day - timedelta(days=cfg()["selection"]["topic_cooldown_days"])).isoformat()
    used = {p["topic_id"] for p in published if p["date"] >= cut}
    return {c: sum(r["id"] not in used for r in rows) for c, rows in bank().items()}


def allowed(url: str) -> bool:
    host = urlparse(url).hostname or ""
    return urlparse(url).scheme == "https" and any(host == w or host.endswith("." + w) for w in cfg()["whitelist"])


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("‘", "'").replace("\xa0", " ")).lower()


def page_text(html: str) -> str:
    s = BeautifulSoup(html, "html.parser")
    for t in s(["script", "style"]):
        t.decompose()
    return norm(s.get_text(" "))


def check_sources(topic: dict, day: date) -> dict:
    """출처가 살아 있고 근거 문장이 그대로 있는지 다시 본다.
    - 페이지가 열리는데 문장이 사라짐, 404/410 → FAILED (그 주제는 오늘 쓰지 않음)
    - 일시 오류·자동 접속 거부 → 마지막 확인일이 유예 기간 안이면 CACHED"""
    sc = cfg()["sources"]
    status, facts = "VERIFIED", []
    for s in topic["sources"]:
        if not allowed(s["url"]):
            return {"status": "FAILED", "why": f"허용 목록에 없는 출처 {s['url']}"}
        try:
            r = httpx.get(s["url"], headers=UA, timeout=25, follow_redirects=True)
            txt = page_text(r.text) if r.status_code == 200 else ""
            code = r.status_code
        except httpx.HTTPError as e:
            code, txt = type(e).__name__, ""
        if code in (404, 410):
            return {"status": "FAILED", "why": f"출처 없음 {code} {s['url']}"}
        if code == 200 and len(txt) > 800:
            miss = [q for q in s["quotes"] if norm(q) not in txt]
            if miss:
                return {"status": "FAILED", "why": f"근거 문장이 사라짐: {miss[0][:60]}"}
            facts += s["quotes"]
        else:
            age = (day - date.fromisoformat(topic.get("verified_on", sc["verified_on"]))).days
            if age > sc["recheck_grace_days"]:
                return {"status": "FAILED", "why": f"출처를 {age}일째 확인 못 함"}
            log(f"출처 일시 확인 불가({code}) → 마지막 확인 결과 사용: {s['url']}")
            status = "CACHED"
    return {"status": status, "facts": facts}
