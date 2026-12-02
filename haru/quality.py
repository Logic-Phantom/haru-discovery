"""게시 전 자동 검사. 하나라도 걸리면 게시하지 않는다."""
from __future__ import annotations
import re
from difflib import SequenceMatcher
from pathlib import Path
from PIL import Image, ImageStat
from .core import cfg
from .render import STYLES, W, H
from .topics import allowed

BANNED = ["충격", "경악", "무조건", "100% 보장", "반드시 낫", "완치", "댓글 남기면", "좋아요 누르", "꿀팁 대방출", "아무도 모르는"]


def text_check(post: dict, published: list[dict]) -> list[str]:
    q, body, bad = cfg()["quality"], post["body"], []
    if not q["body_min"] <= len(body) <= q["body_max"]:
        bad.append(f"본문 길이 {len(body)}자")
    if len(post["title"]) > q["title_max"]:
        bad.append(f"제목이 김 {len(post['title'])}자")
    bad += [f"금지 표현 '{w}'" for w in BANNED if w in body]
    if re.search(r"�|undefined|None|nan\b|\{\w+\}", body):
        bad.append("깨진 글자나 빈 값")
    if len(re.findall(r"[가-힣]", body)) < 150:
        bad.append("한글이 너무 적음")
    if not 3 <= len(re.findall(r"#\S+", body)) <= 5:
        bad.append("해시태그 3~5개 아님")
    if not post["sources"] or any(not allowed(s["url"]) for s in post["sources"]):
        bad.append("허용되지 않은 출처")
    lines = [x for x in re.split(r"[\n]", body) if len(x) > 12]
    if len(lines) != len(set(lines)):
        bad.append("같은 문장 반복")
    items = [x for s in post["slides"] for x in s.get("items", [])] + [p["t"] for s in post["slides"] for p in s.get("points", [])]
    for i, a in enumerate(items):
        if any(SequenceMatcher(None, a, b).ratio() > .9 for b in items[i + 1:]):
            bad.append(f"카드 내용 중복: {a[:20]}")
    for p in published[-60:]:
        if SequenceMatcher(None, p["title"], post["title"]).ratio() > .9 and p["topic_id"] != post["id"]:
            bad.append(f"최근 제목과 비슷함: {p['title']}")
    return bad


def _lum(hexc: str) -> float:
    v = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def contrast(a: str, b: str) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def dhash(path: Path) -> str:
    im = Image.open(path).convert("L").resize((9, 8))
    px = list(im.tobytes())
    bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
    return f"{int(bits, 2):016x}"


def image_check(files: list[Path], style: str, published: list[dict]) -> list[str]:
    bad, s = [], STYLES[style]
    if not 4 <= len(files) <= 7:
        bad.append(f"카드 {len(files)}장")
    for f in files:
        im = Image.open(f)
        if im.size != (W, H):
            bad.append(f"{f.name} 규격 {im.size}")
        if ImageStat.Stat(im.convert("L")).stddev[0] < 8:
            bad.append(f"{f.name} 거의 빈 화면")
        if f.stat().st_size > 4_000_000:
            bad.append(f"{f.name} 파일이 큼")
    for a, b in ((s["ink"], s["bg"]), (s["on"], s["ac"]), (s["ink"], s["soft"])):
        if contrast(a, b) < 4.5:
            bad.append(f"대비 부족 {a}/{b}")
    h = int(dhash(files[0]), 16)
    for p in published[-14:]:
        if p.get("cover_hash") and bin(h ^ int(p["cover_hash"], 16)).count("1") < cfg()["quality"]["similar_cover_bits"]:
            bad.append(f"표지가 {p['date']} 게시물과 비슷함")
    return bad
