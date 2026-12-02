"""설정·시간·로그·상태 저장."""
from __future__ import annotations
import json, os, re, hashlib
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "content-source-check/1.0"}


def load_env() -> None:
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf8").splitlines():
            k, sep, v = line.partition("=")
            if sep and not k.strip().startswith("#") and k.strip() not in os.environ:
                os.environ[k.strip()] = v.strip()


def cfg() -> dict:
    return yaml.safe_load((ROOT / "config/settings.yaml").read_text(encoding="utf8"))


def now() -> datetime:
    return datetime.now(KST)


def mask(text: str) -> str:
    """로그에 토큰·키가 찍히지 않게 가린다."""
    for k in ("FB_PAGE_ACCESS_TOKEN", "GEMINI_API_KEY", "FB_APP_SECRET"):
        v = os.environ.get(k)
        if v:
            text = text.replace(v, "***")
    return re.sub(r"(access_token=|key=)[^&\s\"']+", r"\1***", text)


def log(msg: str) -> None:
    print(mask(f"[{now():%H:%M:%S}] {msg}"), flush=True)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


class State:
    """state 브랜치(.state 폴더)에 저장하는 게시 이력. 공개돼도 되는 정보만 담는다."""

    def __init__(self, folder: Path | None = None):
        self.dir = folder or Path(os.environ.get("HARU_STATE_DIR", ROOT / ".state"))
        self.file = self.dir / "history.json"
        self.items: list[dict] = json.loads(self.file.read_text(encoding="utf8")) if self.file.exists() else []

    def today(self, d: date) -> dict | None:
        return next((i for i in reversed(self.items) if i["date"] == d.isoformat()), None)

    def put(self, rec: dict) -> None:
        self.items = [i for i in self.items if i["date"] != rec["date"]] + [rec]
        self.items.sort(key=lambda i: i["date"])
        cut = (now().date() - timedelta(days=cfg()["selection"]["history_keep_days"])).isoformat()
        self.items = [i for i in self.items if i["date"] >= cut]
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf8")
        tmp.replace(self.file)

    def published(self) -> list[dict]:
        return [i for i in self.items if i["status"] in ("PUBLISHED", "SCHEDULED", "PREPARED")]
