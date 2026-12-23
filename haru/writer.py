"""본문·카드 구성. Gemini는 도입 문장만 바꿔 쓰며(선택), 사실·숫자는 건드리지 않는다."""
from __future__ import annotations
import os, random, re, json
import httpx
from .core import cfg, log

LAST_CALL: dict = {}   # 마지막 Gemini 호출 결과(모델 이름만, 프롬프트·키 없음)


def gemini_intro(t: dict, recent: list[str]) -> str | None:
    g, key = cfg()["gemini"], os.environ.get("GEMINI_API_KEY")
    if not (g["enabled"] and key):
        return None
    prompt = ("페이스북 생활 정보 글의 첫 문장을 한국어로 하나만 새로 써라. 독자가 겪을 법한 상황이나 질문, 15~60자. "
              "숫자·통계·새로운 사실·과장·이모지 금지. JSON {\"intro\":\"...\"} 만 출력.\n"
              f"주제: {t['title']}\n기존 문장: {t['intro']}\n최근 쓴 문장(비슷하면 안 됨): {recent[-10:]}")
    # 공식 가격표에서 무료 등급을 확인한 모델만 차례로 부른다. 모두 안 되면 준비된 문장을 쓴다
    models = [g["model"], *g.get("fallback_models", [])][:g["max_calls"]]
    s = None
    for model in models:
        used = None
        try:
            r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                           headers={"x-goog-api-key": key}, timeout=60,
                           json={"contents": [{"parts": [{"text": prompt}]}],
                                 "generationConfig": {"responseMimeType": "application/json"}})   # temperature는 3.x에서 폐지
            if r.status_code == 200:
                data = r.json()
                used = data.get("modelVersion")   # 지원이 끝난 모델은 오류 없이 다른 모델로 넘어간다
                # 생각(thought) 조각은 빼고, 나뉜 답변은 이어 붙인다
                text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
                s = json.loads(text)["intro"].strip()
            else:
                log(f"Gemini {model} {r.status_code}")
        except Exception as e:  # 보조 기능: 어떤 오류든 계속
            log(f"Gemini {model} 실패({type(e).__name__})")
        LAST_CALL.clear()
        LAST_CALL.update(model_requested=g["model"], model_actual=used, fallback_used=model != g["model"], status="PASS" if s else "FAIL")
        log("Gemini 결과: " + json.dumps(LAST_CALL))
        if s:
            break
    if not s:
        log("준비된 문장 사용 (유료 전환 없음)")
        return None
    bad = re.search(r"\d|충격|무조건|100%|[\U0001F300-\U0001FAFF]", s)
    return s if 12 <= len(s) <= 70 and not bad and s not in recent else None


def compose(t: dict, day: str, recent: list[str]) -> dict:
    c = cfg()
    rng = random.Random(f"{day}-{t['id']}")
    intro = gemini_intro(t, recent)
    ai = bool(intro)
    intro = intro or t["intro"]
    cta = rng.choice(c["ctas"])
    mark = rng.choice(["▪", "•", "✔", "–"])
    lines = [t["hook"].replace("\n", " "), "", intro, t["why"], ""]
    lines += [f"{mark} {p['h']}: {p['t']}" for p in t["points"]]
    lines += ["", f"주의할 점: {t['caution'][0]}.", "", t["action"], "", "한 줄 정리: " + " / ".join(t["summary"]), "", cta, ""]
    lines += [f"출처: {s['title']}\n{s['url']}" for s in t["sources"]]
    if t.get("ref"):
        lines.append(f"기준 {t['ref']} · 자료 갱신 {t['updated']}")
    lines += ["", " ".join([c["brand"]["marker_tag"]] + ["#" + x for x in t["tags"]][:4])]
    cat = c["categories"][t["category"]]
    src = " · ".join(s["title"] for s in t["sources"])
    slides = [{"role": "cover", "kicker": cat, "title": t["hook"], "sub": t["sub"], "big": t.get("big"), "biglabel": t.get("biglabel")},
              {"role": "why", "kicker": "왜 알아야 할까", "title": t["why"]}]
    if t.get("chart"):
        slides.append({"role": "chart", "kicker": "숫자로 보기", "title": t["chart"]["title"], "chart": t["chart"], "src": src})
    slides.append({"role": "points", "kicker": "핵심", "title": t["title"], "points": t["points"]})
    slides.append({"role": "caution", "kicker": "주의할 점", "title": "이것만은 확인하세요", "items": t["caution"]})
    slides.append({"role": "summary", "kicker": "한눈에 정리", "title": "기억할 것", "items": t["summary"], "cta": cta, "src": src})
    return {"id": t["id"], "category": t["category"], "title": t["title"], "intro": intro, "body": "\n".join(lines).strip(), "slides": slides,
            "icons": t["icons"], "sources": t["sources"], "ai_written": ai, "ref": t.get("ref")}
