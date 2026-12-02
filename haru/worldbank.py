"""세계은행 공개 API → 데이터 콘텐츠. 문장 속 숫자는 모두 API 값에서만 만든다."""
from __future__ import annotations
import httpx
from .core import UA
from .topics import ASIA, PEERS


def fetch(code: str, group: dict[str, str]) -> tuple[dict[str, dict[int, float]], str]:
    url = f"https://api.worldbank.org/v2/country/{';'.join(group)}/indicator/{code}"
    for i in range(3):  # 조회만 하므로 다시 물어도 안전
        try:
            r = httpx.get(url, params={"format": "json", "per_page": 400, "mrv": 12}, headers=UA, timeout=30)
            break
        except httpx.TransportError:
            if i == 2:
                raise
    r.raise_for_status()
    meta, rows = r.json()
    out: dict[str, dict[int, float]] = {}
    for x in rows or []:
        if x["value"] is not None:
            out.setdefault(x["countryiso3code"], {})[int(x["date"])] = float(x["value"])
    return out, meta["lastupdated"].replace("-", ".")


def build(t: dict) -> dict:
    group = ASIA if t["mode"] == "asia" else PEERS
    what = "아시아 여섯 나라" if t["mode"] == "asia" else "여섯 나라"
    data, updated = fetch(t["code"], group)
    kor = data.get("KOR", {})
    if len(kor) < 5:
        raise ValueError("한국 자료가 5개 연도 미만")
    f = lambda v: f"{v:,.{t['d']}f}{t['unit']}"
    num = lambda v: f"{v:,.{t['d']}f}"
    name, src_url = t["name"], f"https://data.worldbank.org/indicator/{t['code']}?locations=KR"
    base = {"id": t["id"], "category": "data", "icons": [t["icon"], "chart-line", "chart-bar"],
            "updated": updated,
            "sources": [{"title": f"세계은행 {t['code']}", "url": src_url, "quotes": []}]}
    if t["mode"] == "trend":
        ys = sorted(kor)
        a, b = ys[0], ys[-1]
        diff = kor[b] - kor[a]
        du = "%p" if t["unit"] == "%" else t["unit"]
        dtxt = f"{abs(diff):,.{t['d']}f}{du} " + ("높아졌습니다" if diff > 0 else "낮아졌습니다")
        if float(num(abs(diff)).replace(",", "")) == 0:
            dtxt = "거의 같습니다"
        hi, lo = max(ys, key=kor.get), min(ys, key=kor.get)
        return {**base, "ref": f"{b}년",
                "title": f"한국 {name}, {a}년과 {b}년", "hook": f"{name},\n{b - a}년 동안 얼마나?",
                "sub": f"한국 {a}~{b}년 공개 통계", "big": f(kor[b]), "biglabel": f"한국 {b}년",
                "intro": f"한국의 {name}, {b - a}년 사이 어떻게 달라졌을까요?",
                "why": (f"{name}은 " if _batchim(name) else f"{name}는 ") + f"{t['mean']}입니다.",
                "chart": {"type": "line", "x": ys, "y": [kor[y] for y in ys], "unit": t["unit"], "d": t["d"], "title": f"한국 {name} 변화"},
                "points": [{"h": f"{a}년 {f(kor[a])}", "t": "비교를 시작한 해의 값입니다."},
                           {"h": f"{b}년 {f(kor[b])}", "t": f"{a}년과 비교해 {dtxt}."},
                           {"h": f"가장 높은 해 {hi}년", "t": f"이 기간 최고값은 {f(kor[hi])}입니다."},
                           {"h": f"가장 낮은 해 {lo}년", "t": f"{f(kor[lo])}까지 내려갔던 해입니다."}],
                "caution": [f"기준연도는 {b}년, 자료 갱신일은 {updated}입니다", "이 숫자만으로 원인을 알 수는 없습니다", "나중에 값이 수정될 수 있습니다"],
                "action": "뉴스에서 이 숫자를 보면 몇 년 기준인지부터 확인해 보세요.",
                "summary": [f"{a}년 {f(kor[a])}", f"{b}년 {f(kor[b])}", "기준연도와 갱신일은 다릅니다"],
                "tags": ["통계", "데이터", name.replace(" ", "")]}
    common = sorted(set.intersection(*(set(data.get(c, {})) for c in group)))
    if not common:
        raise ValueError("여섯 나라가 같은 연도 값을 갖지 않음")
    y = common[-1]
    rank = sorted(group, key=lambda c: -data[c][y])
    top, low, pos = rank[0], rank[-1], rank.index("KOR") + 1
    return {**base, "ref": f"{y}년",
            "title": f"{name}, {what} 비교", "hook": f"{name},\n" + ("아시아에서 보면?" if t["mode"] == "asia" else "한국은 몇 번째?"),
            "sub": f"{what}를 같은 {y}년으로 비교", "big": f(data["KOR"][y]), "biglabel": f"한국 {y}년",
            "intro": f"{name}, 다른 나라와 나란히 놓으면 한국은 어디쯤일까요?",
            "why": (f"{name}은 " if _batchim(name) else f"{name}는 ") + f"{t['mean']}입니다.",
            "chart": {"type": "bar", "x": [group[c] for c in rank], "y": [data[c][y] for c in rank], "hl": pos - 1, "unit": t["unit"], "d": t["d"], "title": f"{y}년 {name}"},
            "points": [{"h": f"한국 {f(data['KOR'][y])}", "t": f"높은 순서로 여섯 나라 중 {pos}번째입니다."},
                       {"h": f"가장 높은 나라 {group[top]}", "t": f"{f(data[top][y])}입니다."},
                       {"h": f"가장 낮은 나라 {group[low]}", "t": f"{f(data[low][y])}입니다."}],
            "caution": [f"모두 {y}년 값으로 맞춰 비교했습니다", "여섯 나라 안의 순서이며 세계 순위가 아닙니다", f"자료 갱신일은 {updated}입니다"],
            "action": "나라 비교를 볼 때는 같은 해, 같은 기준인지 먼저 확인해 보세요.",
            "summary": [f"한국 {f(data['KOR'][y])}", f"여섯 나라 중 {pos}번째", f"모두 {y}년 기준"],
            "tags": ["통계", "데이터", name.replace(" ", "")]}


def _batchim(w: str) -> bool:
    c = ord(w[-1])
    return 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 > 0
