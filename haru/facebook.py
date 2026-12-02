"""Meta 공식 Graph API 게시. 토큰은 Authorization 헤더로만 보내 주소·로그에 남지 않는다."""
from __future__ import annotations
import json, time
from datetime import date, datetime, timedelta
from pathlib import Path
import httpx
from .core import KST, cfg, log


class FBError(RuntimeError):
    """확실히 실패한 요청."""

    def __init__(self, kind: str, msg: str):
        super().__init__(f"{kind}: {msg}")
        self.kind = kind


class Uncertain(RuntimeError):
    """요청이 처리됐는지 알 수 없음. 다시 보내면 안 된다."""


def classify(status: int, err: dict) -> str:
    code = err.get("code")
    if code == 190 or status == 401:
        return "AUTH"
    if code in (10, 200, 298) or status == 403:
        return "PERMISSION"
    if code in (4, 17, 32, 613, 368) or status == 429:
        return "RATE_LIMIT"
    return "TRANSIENT" if status >= 500 else "VALIDATION"


class Page:
    def __init__(self, page_id: str, token: str, version: str | None = None, http: httpx.Client | None = None):
        if not page_id or not token:
            raise FBError("CONFIG", "FB_PAGE_ID 또는 FB_PAGE_ACCESS_TOKEN 이 없습니다")
        self.id = page_id
        self.base = f"https://graph.facebook.com/{version or cfg()['facebook']['version']}"
        self.http = http or httpx.Client(timeout=90)
        self.head = {"Authorization": f"Bearer {token}"}

    def call(self, method: str, path: str, **kw) -> dict:
        try:
            r = self.http.request(method, f"{self.base}/{path}", headers=self.head, **kw)
        except httpx.ConnectError as e:
            raise FBError("TRANSIENT", type(e).__name__) from None
        except httpx.HTTPError as e:
            raise Uncertain(type(e).__name__) from None
        try:
            data = r.json()
        except ValueError:
            data = {}
        if r.status_code >= 500 and method == "POST":
            raise Uncertain(f"HTTP {r.status_code}")
        if r.status_code >= 400 or "error" in data:
            err = data.get("error", {})
            raise FBError(classify(r.status_code, err), f"HTTP {r.status_code} code={err.get('code')} {err.get('message', '')[:200]}")
        return data

    def check(self) -> dict:
        me = self.call("GET", "me", params={"fields": "id,name"})
        if me["id"] != self.id:
            raise FBError("AUTH", "토큰이 이 페이지의 것이 아닙니다 (페이지 토큰이 필요합니다)")
        self.recent()
        return me

    def recent(self, limit: int = 15) -> list[dict]:
        return self.call("GET", f"{self.id}/published_posts", params={"fields": "id,message,created_time,permalink_url", "limit": limit})["data"]

    def find_today(self, day: date) -> dict | None:
        """오늘(KST) 이 프로그램이 올린 게시물. 본문 표식 해시태그로 알아본다."""
        tag = cfg()["brand"]["marker_tag"]
        for p in self.recent():
            t = datetime.strptime(p["created_time"], "%Y-%m-%dT%H:%M:%S%z").astimezone(KST)
            if t.date() == day and tag in p.get("message", "").split():
                return p
        return None

    def confirm(self, day: date, tries: int = 4, wait: float = 10) -> dict | None:
        for i in range(tries):
            try:
                if p := self.find_today(day):
                    return p
            except (FBError, Uncertain) as e:
                log(f"게시 확인 조회 실패: {e}")
            if i < tries - 1:
                time.sleep(wait)
        return None

    def _upload(self, f: Path, alt: str) -> str:
        """비공개 업로드라 다시 보내도 게시물이 늘지 않는다 → 1회 재시도."""
        for i in range(2):
            try:
                return self.call("POST", f"{self.id}/photos", data={"published": "false", "alt_text_custom": alt[:100]},
                                 files={"source": (f.name, f.read_bytes(), "image/jpeg")})["id"]
            except (FBError, Uncertain) as e:
                if i or (isinstance(e, FBError) and e.kind != "TRANSIENT"):
                    raise FBError(getattr(e, "kind", "TRANSIENT"), f"사진 올리기 실패 {e}") from None
                time.sleep(5)
        raise AssertionError

    def post_photos(self, files: list[Path], message: str, alts: list[str]) -> str:
        ids = [self._upload(f, a) for f, a in zip(files, alts)]
        data = {"message": message}
        data |= {f"attached_media[{i}]": json.dumps({"media_fbid": x}) for i, x in enumerate(ids)}
        return self.call("POST", f"{self.id}/feed", data=data)["id"]

    def post_photo(self, f: Path, message: str) -> str:
        r = self.call("POST", f"{self.id}/photos", data={"message": message}, files={"source": (f.name, f.read_bytes(), "image/jpeg")})
        return r.get("post_id") or r["id"]

    def post_text(self, message: str) -> str:
        return self.call("POST", f"{self.id}/feed", data={"message": message})["id"]

    def post_video(self, f: Path, message: str) -> str:
        return self.call("POST", f"{self.id}/videos", data={"description": message}, files={"source": (f.name, f.read_bytes(), "video/mp4")})["id"]

    def post_reel(self, f: Path, message: str) -> str:
        s = self.call("POST", f"{self.id}/video_reels", data={"upload_phase": "start"})
        size = f.stat().st_size
        r = self.http.post(f"https://rupload.facebook.com/video-upload/{self.base.rsplit('/', 1)[1]}/{s['video_id']}",
                           headers={"Authorization": self.head["Authorization"].replace("Bearer", "OAuth"), "offset": "0", "file_size": str(size)},
                           content=f.read_bytes(), timeout=300)
        if r.status_code != 200:
            raise FBError("TRANSIENT", f"Reel 올리기 HTTP {r.status_code}")
        self.call("POST", f"{self.id}/video_reels", data={"upload_phase": "finish", "video_id": s["video_id"], "video_state": "PUBLISHED", "description": message})
        return s["video_id"]

    def permalink(self, post_id: str) -> str:
        try:
            return self.call("GET", post_id, params={"fields": "permalink_url"}).get("permalink_url", "")
        except (FBError, Uncertain):
            return ""
