"""HTML/CSS/SVG → Chromium → JPEG 카드. 화풍 7종."""
from __future__ import annotations
import html, os, random, re
from pathlib import Path
from .core import ROOT, cfg

W, H = 1080, 1350
# bg 바탕, ink 글자, ac 강조 면, on 강조 면 위 글자, soft 옅은 면
STYLES: dict[str, dict] = {
    "editorial": dict(bg="#FAF7F0", ink="#1C1B19", ac="#B3261E", on="#FFFFFF", soft="#EFE8DA", layout="top"),
    "flat": dict(bg="#E9F3EE", ink="#12332B", ac="#0B6B57", on="#FFFFFF", soft="#CFE6DC", layout="bottom"),
    "papercut": dict(bg="#FFF3E2", ink="#3A2416", ac="#A8451B", on="#FFFFFF", soft="#FBD9AE", layout="top"),
    "magazine": dict(bg="#FFFFFF", ink="#111111", ac="#111111", on="#FFFFFF", soft="#F0F0F0", layout="center"),
    "dataviz": dict(bg="#0F1B2D", ink="#F2F6FC", ac="#7CC4FF", on="#0F1B2D", soft="#1D2F4A", layout="bottom"),
    "handdrawn": dict(bg="#FFFDF5", ink="#2B2B2B", ac="#1F4E9E", on="#FFFFFF", soft="#E4ECFA", layout="center"),
    "soft3d": dict(bg="#EEEAFB", ink="#2A1F57", ac="#5B3FD1", on="#FFFFFF", soft="#DCD3F9", layout="bottom"),
}
FIT = {"data": ["dataviz", "editorial", "magazine", "flat"], "dog": ["flat", "papercut", "handdrawn", "soft3d"],
       "life": ["editorial", "flat", "papercut", "handdrawn", "soft3d"],
       "work": ["editorial", "magazine", "dataviz", "flat", "handdrawn"],
       "world": ["editorial", "papercut", "magazine", "handdrawn", "soft3d"]}


def pick_style(category: str, seed: str, recent: list[str], skip: set[str] = frozenset()) -> str:
    opts = [s for s in FIT[category] if s not in skip] or FIT[category]
    fresh = [s for s in opts if s not in recent[-2:]] or opts
    return random.Random("style" + seed).choice(fresh)


def e(t: str) -> str:
    return html.escape(t).replace("\n", "<br>")


def icon(name: str, size: int, color: str, sw: float = 1.6) -> str:
    raw = (ROOT / f"assets/icons/{name}.svg").read_text(encoding="utf8")
    body = re.search(r"<svg[^>]*>(.*)</svg>", raw, re.S).group(1)
    return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def dog(rng: random.Random, size: int) -> str:
    """정면을 보는 강아지. 털색·귀·고개·혀·무늬가 시드에 따라 달라진다."""
    coat, dark, light = rng.choice([("#D9A05B", "#A96F32", "#F6E3C5"), ("#8B5E3C", "#5E3B22", "#E7CDB4"),
                                    ("#F1E6D6", "#CDB596", "#FFFFFF"), ("#4A4A52", "#2C2C33", "#D8D2CB"),
                                    ("#C97B4A", "#8F4D25", "#FBE7D6")])
    tilt = rng.choice([-9, -5, 0, 5, 9])
    ear = rng.choice(["flop", "up", "half"])
    collar = rng.choice(["#D94F45", "#2F7FB8", "#2C8C6B"])
    if ear == "flop":
        ears = (f'<path d="M118 120 C60 120 48 220 78 270 C104 286 128 240 138 190Z" fill="{dark}"/>'
                f'<path d="M282 120 C340 120 352 220 322 270 C296 286 272 240 262 190Z" fill="{dark}"/>')
    elif ear == "up":
        ears = (f'<path d="M112 160 L104 40 L188 104Z" fill="{dark}"/><path d="M288 160 L296 40 L212 104Z" fill="{dark}"/>'
                f'<path d="M124 130 L120 70 L162 102Z" fill="{light}"/><path d="M276 130 L280 70 L238 102Z" fill="{light}"/>')
    else:
        ears = (f'<path d="M112 160 L96 64 L188 104Z" fill="{dark}"/><path d="M96 64 L70 128 L128 118Z" fill="{coat}"/>'
                f'<path d="M288 160 L304 64 L212 104Z" fill="{dark}"/><path d="M304 64 L330 128 L272 118Z" fill="{coat}"/>')
    patch = f'<ellipse cx="248" cy="176" rx="44" ry="50" fill="{dark}" opacity=".55"/>' if rng.random() < .5 else ""
    tongue = '<path d="M186 262 Q200 316 214 262Z" fill="#E77A86"/>' if rng.random() < .6 else ""
    return f'''<svg width="{size}" height="{size}" viewBox="0 0 400 480" class="art">
<path d="M300 420 C372 410 380 350 356 318 C350 350 330 372 292 384Z" fill="{dark}"/>
<path d="M108 470 C88 360 130 262 200 262 C270 262 312 360 292 470Z" fill="{coat}"/>
<path d="M156 470 C150 390 172 336 200 336 C228 336 250 390 244 470Z" fill="{light}"/>
<ellipse cx="146" cy="462" rx="40" ry="18" fill="{light}"/><ellipse cx="254" cy="462" rx="40" ry="18" fill="{light}"/>
<g transform="rotate({tilt} 200 200)">{ears}
<ellipse cx="200" cy="186" rx="100" ry="96" fill="{coat}"/>{patch}
<path d="M200 96 C214 130 212 160 200 180 C188 160 186 130 200 96Z" fill="{light}"/>
<ellipse cx="200" cy="232" rx="58" ry="46" fill="{light}"/>{tongue}
<circle cx="158" cy="180" r="15" fill="#221A16"/><circle cx="163" cy="175" r="5" fill="#fff"/>
<circle cx="242" cy="180" r="15" fill="#221A16"/><circle cx="247" cy="175" r="5" fill="#fff"/>
<ellipse cx="200" cy="212" rx="22" ry="16" fill="#221A16"/><ellipse cx="194" cy="207" rx="7" ry="4" fill="#6b5f58"/>
<path d="M200 228 V244 M200 244 Q180 264 162 250 M200 244 Q220 264 238 250" stroke="#221A16" stroke-width="5" fill="none" stroke-linecap="round"/></g>
<path d="M132 296 Q200 334 268 296 L268 314 Q200 352 132 314Z" fill="{collar}"/><circle cx="200" cy="344" r="14" fill="#F2C14E"/>
</svg>'''


def scene(post: dict, st: str, rng: random.Random, big: bool) -> str:
    """표지 그림. 화풍별로 재료와 구성이 다르다."""
    s = STYLES[st]
    w, h = 936, 560 if big else 400
    ics = post["icons"]
    hero = dog(rng, int(h * .92)) if post["category"] == "dog" else icon(ics[0], int(h * .58), s["ac"], 1.3)
    side = [i for i in ics if i != "dog"][-2:]
    tiles = [icon(i, 92, s["ac"] if st != "papercut" else s["ink"], 1.7) for i in side]
    if st == "papercut":
        back = "".join(f'<path d="M0 {y} C{w*.25} {y-d} {w*.45} {y+d} {w*.6} {y} S{w*.9} {y-d} {w} {y} V{h} H0Z" fill="{c}" filter="url(#ps)"/>'
                       for y, d, c in [(h*.30, 70, "#FBD9AE"), (h*.52, -60, "#F3B77A"), (h*.78, 44, "#DE8A4A")])
    elif st == "flat":
        back = (f'<circle cx="{w*.5}" cy="{h*.52}" r="{h*.46}" fill="{s["soft"]}"/><rect x="0" y="{h*.9}" width="{w}" height="8" rx="4" fill="{s["ac"]}"/>'
                f'<circle cx="{w*.14}" cy="{h*.2}" r="36" fill="#F4C95D"/><circle cx="{w*.9}" cy="{h*.34}" r="18" fill="{s["ac"]}"/>')
    elif st == "soft3d":
        back = (f'<defs><radialGradient id="g3" cx=".35" cy=".3"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#B7A5F0"/></radialGradient></defs>'
                f'<circle cx="{w*.5}" cy="{h*.5}" r="{h*.46}" fill="url(#g3)"/><circle cx="{w*.12}" cy="{h*.74}" r="62" fill="url(#g3)"/><circle cx="{w*.89}" cy="{h*.22}" r="44" fill="url(#g3)"/>')
    elif st == "handdrawn":
        back = (f'<g filter="url(#rough)" fill="none" stroke="{s["ink"]}" stroke-width="5"><ellipse cx="{w*.5}" cy="{h*.5}" rx="{w*.27}" ry="{h*.45}" fill="{s["soft"]}"/>'
                f'<path d="M{w*.06} {h*.9} Q{w*.3} {h*.84} {w*.5} {h*.91} T{w*.95} {h*.88}"/><path d="M{w*.1} {h*.14} l24 34 m10 -44 l4 40 m36 -30 l-20 30"/></g>')
    elif st == "magazine":
        back = f'<rect x="{w*.18}" y="0" width="{w*.64}" height="{h}" fill="{s["soft"]}"/><path d="M0 {h*.5} H{w*.18} M{w*.82} {h*.5} H{w}" stroke="{s["ink"]}" stroke-width="3"/>'
    elif st == "dataviz":
        bars = "".join(f'<rect x="{40+i*110}" y="{h-v}" width="64" height="{v}" rx="8" fill="{s["soft"]}"/>' for i, v in enumerate(rng.sample(range(90, int(h * .9), 30), 8)))
        back = bars
    else:
        back = f'<rect x="0" y="0" width="{w}" height="{h}" fill="{s["soft"]}"/><rect x="0" y="0" width="{w*.3}" height="{h}" fill="{s["ac"]}" opacity=".14"/><circle cx="{w*.5}" cy="{h*.5}" r="{h*.4}" fill="{s["bg"]}"/>'
    flip = rng.random() < .5
    pos = [("5%", "56%"), ("81%", "14%")] if flip else [("5%", "14%"), ("81%", "56%")]
    tl = "".join(f'<div class="tile" style="left:{x};top:{y}">{t}</div>' for t, (x, y) in zip(tiles, pos))
    return (f'<div class="scene {st}" style="height:{h}px"><svg class="back" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{back}</svg>'
            f'<div class="hero">{hero}</div>{tl}</div>')


def chart(c: dict, s: dict) -> str:
    w, h, d = 936, 700, c["d"]
    n = lambda v: f"{v:,.{d}f}"
    if c["type"] == "bar":
        top, zero = max(max(c["y"]), 0) or 1, 0
        rows = ""
        step = h / len(c["x"])
        mx = max(abs(v) for v in c["y"]) or 1
        for i, (x, v) in enumerate(zip(c["x"], c["y"])):
            y, bw = i * step, max(8, 560 * abs(v) / mx)
            col = s["ac"] if i == c["hl"] else s["soft"]
            rows += (f'<text x="0" y="{y+step*.6}" font-size="40" font-weight="{800 if i == c["hl"] else 500}" fill="{s["ink"]}">{x}</text>'
                     f'<rect x="150" y="{y+step*.2}" width="{bw}" height="{step*.6}" rx="8" fill="{col}"/>'
                     f'<text x="{150+bw+16}" y="{y+step*.6}" font-size="38" font-weight="700" fill="{s["ink"]}">{n(v)}</text>')
        return f'<svg class="chart" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{rows}</svg>'
    xs, ys = c["x"], c["y"]
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * .2 or 1
    lo, hi = lo - pad, hi + pad
    X = lambda i: 70 + i * (w - 140) / (len(xs) - 1)
    Y = lambda v: 60 + (h - 150) * (1 - (v - lo) / (hi - lo))
    pts = " ".join(f"{X(i):.0f},{Y(v):.0f}" for i, v in enumerate(ys))
    grid = "".join(f'<line x1="40" x2="{w-40}" y1="{60+(h-150)*k/4}" y2="{60+(h-150)*k/4}" stroke="{s["soft"]}" stroke-width="3"/>' for k in range(5))
    dots = "".join(f'<circle cx="{X(i):.0f}" cy="{Y(v):.0f}" r="{14 if i in (0, len(ys)-1) else 8}" fill="{s["ac"]}"/>' for i, v in enumerate(ys))
    lab = "".join(f'<text x="{X(i):.0f}" y="{Y(ys[i])-30:.0f}" text-anchor="{a}" font-size="44" font-weight="800" fill="{s["ink"]}">{n(ys[i])}</text>'
                  f'<text x="{X(i):.0f}" y="{h-20}" text-anchor="{a}" font-size="36" fill="{s["ink"]}">{xs[i]}</text>'
                  for i, a in ((0, "start"), (len(ys) - 1, "end")))
    return (f'<svg class="chart" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{grid}<polyline points="{pts}" fill="none" stroke="{s["ac"]}" '
            f'stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/>{dots}{lab}</svg>')


def slide_html(post: dict, sl: dict, i: int, total: int, st: str, scale: float, seed: str) -> str:
    s, r = STYLES[st], sl["role"]
    rng = random.Random(seed)
    k = f'<div class="kicker">{e(sl["kicker"])}</div>'
    if r == "cover":
        big = len(sl["title"]) < 24
        num = f'<div class="bignum"><b>{e(sl["big"])}</b><span>{e(sl["biglabel"])}</span></div>' if sl.get("big") else ""
        art = "" if num else scene(post, st, rng, big)
        text = f'{k}<h1>{e(sl["title"])}</h1><p class="sub">{e(sl["sub"])}</p>'
        parts = {"top": text + num + art, "bottom": num + art + text, "center": k + num + art + f'<h1>{e(sl["title"])}</h1><p class="sub">{e(sl["sub"])}</p>'}
        body = f'<div class="cover {s["layout"]}">{parts[s["layout"]]}</div>'
    elif r == "why":
        art = dog(rng, 400) if post["category"] == "dog" else icon(post["icons"][1], 380, s["ac"], 1.3)
        body = f'{k}<div class="why"><div class="q">{e(sl["title"]).replace(". ", ".<br><br>")}</div><div class="deco">{art}</div></div>'
    elif r == "chart":
        unit = sl["chart"]["unit"]
        body = f'{k}<h2>{e(sl["title"])}</h2><p class="unit">단위 {e(unit)}</p><div class="fill">{chart(sl["chart"], s)}</div><p class="src">출처 {e(sl["src"])}</p>'
    elif r == "points":
        rows = "".join(f'<div class="pt"><span class="no">{n}</span><div><h3>{e(p["h"])}</h3><p>{e(p["t"])}</p></div></div>' for n, p in enumerate(sl["points"], 1))
        body = f'{k}<h2>{e(sl["title"])}</h2><div class="pts">{rows}</div>'
    else:
        ic = "triangle-alert" if r == "caution" else "check"
        rows = "".join(f'<div class="it">{icon(ic, 56, s["ac"], 2.2)}<p>{e(x)}</p></div>' for x in sl["items"])
        extra = ""
        if r == "summary":
            mini = dog(rng, 230) if post["category"] == "dog" else icon(post["icons"][0], 150, s["on"], 1.4)
            extra = f'<div class="cta"><div>{mini}</div><p>{e(sl["cta"])}</p></div><p class="src">출처 {e(sl["src"])}</p>'
        body = f'{k}<h2>{e(sl["title"])}</h2><div class="its">{rows}</div>{extra}'
    font = (ROOT / "assets/fonts/NotoSansKR.ttf").as_uri()
    sh = {"papercut": "0 10px 22px rgba(90,40,10,.22)", "soft3d": "0 18px 34px rgba(80,60,170,.22), inset 0 4px 0 rgba(255,255,255,.7)"}.get(st, "none")
    rad = {"magazine": 0, "editorial": 0, "soft3d": 40, "papercut": 22}.get(st, 20)
    bd = {"handdrawn": f"4px solid {s['ink']}", "magazine": f"3px solid {s['ink']}"}.get(st, "0")
    card = "#FFFFFF" if st in ("soft3d", "papercut") else (s["bg"] if st in ("magazine", "handdrawn") else s["soft"])
    z = lambda px: f"{max(28, px*scale):.0f}px"
    return f'''<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:"Noto Sans KR";src:url("{font}");font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:{W}px;height:{H}px;background:{s["bg"]};color:{s["ink"]};font-family:"Noto Sans KR","NanumGothic","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere;overflow:hidden}}
#card{{width:{W}px;height:{H}px;padding:72px 72px 64px;display:flex;flex-direction:column}}
#main{{flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden}}
.kicker{{align-self:flex-start;background:{s["ac"]};color:{s["on"]};font-weight:700;font-size:{z(34)};padding:10px 26px;border-radius:{rad and 40}px;margin-bottom:30px}}
h1,h2,.q,.it p,.cta p{{text-wrap:balance}}
h1{{font-size:{z(92)};line-height:1.22;font-weight:900;letter-spacing:-.03em}}
h2{{font-size:{z(60)};line-height:1.28;font-weight:900;letter-spacing:-.02em;margin-bottom:34px}}
.sub{{font-size:{z(42)};line-height:1.4;margin-top:22px;font-weight:500}}
.cover{{flex:1;display:flex;flex-direction:column;min-height:0}}
.cover.top .scene,.cover.top .bignum{{margin-top:auto}} .cover.bottom .kicker{{margin-top:auto;margin-bottom:24px}}
.cover.center{{justify-content:space-between}} .cover.center .kicker{{align-self:center;margin-bottom:0}} .cover.center h1,.cover.center .sub{{text-align:center}}
.scene{{position:relative;width:936px;flex:none}} .back{{position:absolute;inset:0}}
.hero{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center}}
.tile{{position:absolute;width:150px;height:150px;background:{"#fff" if st != "dataviz" else s["bg"]};border-radius:{30 if rad else 0}px;display:flex;align-items:center;justify-content:center;box-shadow:{sh};border:{bd if bd != "0" else ("3px solid "+s["ac"] if st=="dataviz" else "0")}}}
.soft3d .hero svg,.papercut .hero svg{{filter:drop-shadow(0 14px 14px rgba(60,30,20,.28))}}
.handdrawn .hero svg{{filter:url(#rough)}}
.bignum{{flex:1;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;gap:8px}}
.cover.center .bignum{{align-items:center}} .bignum b{{font-size:{z(190)};line-height:1;font-weight:900;color:{s["ac"]};letter-spacing:-.05em;white-space:nowrap}} .bignum span{{font-size:{z(44)};font-weight:700}}
.why{{flex:1;display:flex;flex-direction:column;justify-content:space-between;min-height:0}}
.q{{font-size:{z(68)};line-height:1.45;font-weight:700;letter-spacing:-.02em;border-left:12px solid {s["ac"]};padding-left:36px;margin-top:30px}}
.deco{{align-self:flex-end}}
.unit{{font-size:{z(34)};margin-top:-18px}} .fill{{flex:1;display:flex;align-items:center}}
.pts,.its{{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;gap:18px;min-height:0}}
.pt,.it{{display:flex;gap:28px;align-items:center;background:{card};border:{bd};border-radius:{rad}px;box-shadow:{sh};padding:26px 32px}}
.no{{flex:none;width:76px;height:76px;border-radius:{rad and 38}px;background:{s["ac"]};color:{s["on"]};font-size:{z(42)};font-weight:900;display:flex;align-items:center;justify-content:center}}
h3{{font-size:{z(44)};line-height:1.3;font-weight:800}} .pt p{{font-size:{z(36)};line-height:1.45;margin-top:4px}}
.it p{{font-size:{z(44)};line-height:1.4;font-weight:600}} .it svg{{flex:none}}
.cta{{display:flex;align-items:center;gap:30px;background:{s["ac"]};color:{s["on"]};border-radius:{rad}px;padding:20px 40px;margin-top:22px}} .cta p{{font-size:{z(42)};font-weight:800;line-height:1.35}} .cta svg{{display:block}}
.src{{font-size:{z(28)};margin-top:20px;line-height:1.4}}
footer{{display:flex;justify-content:space-between;font-size:30px;font-weight:700;padding-top:26px}}
</style><body><svg width="0" height="0" style="position:absolute"><filter id="ps" x="-10%" y="-20%" width="120%" height="150%"><feDropShadow dx="0" dy="-6" stdDeviation="8" flood-opacity=".25"/></filter>
<filter id="rough"><feTurbulence type="turbulence" baseFrequency=".025" numOctaves="2" seed="4"/><feDisplacementMap in="SourceGraphic" scale="7"/></filter></svg>
<div id="card"><div id="main">{body}</div><footer><span>{e(cfg()["brand"]["name"])}</span><span>{i+1} / {total}</span></footer></div></body>'''


AUDIT = """() => {
 const out=[]; const m=document.querySelector('#main');
 if(m.scrollHeight>m.clientHeight+2||m.scrollWidth>m.clientWidth+2) out.push('본문이 카드 밖으로 넘침');
 const mr=m.getBoundingClientRect();
 for(const el of document.querySelectorAll('#card h1,#card h2,#card h3,#card p,#card b,#card .q,#card .kicker,#card footer span,#card svg.chart text')){
  const r=el.getBoundingClientRect(), fs=parseFloat(getComputedStyle(el).fontSize);
  if(r.left<-1||r.right>1081||r.top<-1||r.bottom>1351) out.push('화면 밖: '+el.textContent.slice(0,20));
  if(!el.closest('footer')&&(r.bottom>mr.bottom+2||r.right>mr.right+2)) out.push('영역 밖: '+el.textContent.slice(0,20));
  if(fs<MINFONT) out.push('글자가 작음 '+fs+'px: '+el.textContent.slice(0,20));
 }
 if(![...document.fonts].some(f=>f.family.includes('Noto Sans KR')&&f.status==='loaded')) out.push('한글 글꼴을 불러오지 못함');
 return out }"""


def render(post: dict, style: str, out: Path, scale: float = 1.0, seed: str = "") -> tuple[list[Path], list[str]]:
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("card_*.jpg"):
        old.unlink()
    files, problems = [], []
    audit = AUDIT.replace("MINFONT", str(cfg()["quality"]["min_font_px"] - 1))
    with sync_playwright() as p:
        b = p.chromium.launch(channel=os.environ.get("HARU_CHROME", "chrome"))
        pg = b.new_page(viewport={"width": W, "height": H})
        for i, sl in enumerate(post["slides"]):
            f = out / f"_{i}.html"
            f.write_text(slide_html(post, sl, i, len(post["slides"]), style, scale, seed + post["id"]), encoding="utf8")
            pg.goto(f.as_uri())
            pg.evaluate("document.fonts.ready.then(()=>1)")
            problems += [f"{i+1}장 {x}" for x in pg.evaluate(audit)]
            jpg = out / f"card_{i+1}.jpg"
            pg.screenshot(path=str(jpg), type="jpeg", quality=92)
            files.append(jpg)
            f.unlink()
        b.close()
    return files, problems
