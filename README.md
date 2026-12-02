# 하루발견 (haru-discovery)

매일 아침 **07:00(한국시간)** 에 카드뉴스 1개를 만들어 **Facebook 페이지**에 올리는 프로그램입니다.
GitHub 서버에서 돌아가므로 **PC를 꺼도** 동작합니다. 유료 API는 쓰지 않습니다.

## 1. 현재 상태 (2026-12-02)

| 항목 | 상태 |
|---|---|
| 5개 분야, 날짜 기반 선정, 60일 안 재사용 금지 | 통과 (200일 모의 실행) |
| 출처 재확인 | 통과 (주제 25개의 근거 문장을 실제 페이지에서 확인) |
| 세계은행 공개 데이터 → 그래프 | 통과 (실제 API 조회) |
| 카드 렌더링·자동 검사 | 통과 (36개 주제 실제 렌더링, 5개 분야 이미지 눈으로 확인) |
| 세로 영상 제작 | 통과 (24초, 1080×1920) / Facebook Reel 올리기는 **미확인** |
| 중복 게시 방지 | 통과 (가짜 서버 시험: 응답 끊김·이력 유실·중간 종료) |
| Gemini 도입 문장 | **미확인** (키 없음. 없어도 준비된 문장으로 동작) |
| Facebook 페이지 연결·실제 게시 | **아직 안 됨** (아래 4번을 마쳐야 함) |
| GitHub 서버에서 제작 (게시 없는 시험 실행) | 통과 (PC 없이 8초) |
| 06:45 Claude 예약 작업 | 만들어 둠, 첫 실행은 **미확인** |
| 07:00 실제 자동 게시 | **미확인** (연결 뒤 첫 실행에서 확인) |

## 1-1. 지금 쓰는 방식: 하루발견 프로필 + 예약 게시

하루발견은 개인 프로필이라 공식 API로 글을 올릴 수 없습니다. 그래서 프로페셔널 모드의 **예약 게시**를 씁니다.

1. 여러 날 치를 미리 만듭니다.

```powershell
.venv\Scripts\python -m haru batch --start 2026-12-03 --days 29
```

2. 크롬에서 글마다 카드와 본문을 넣고 "전체 공개", 07:00으로 예약합니다. 예약한 글은 Facebook이 올리므로 PC를 꺼도 됩니다.
3. 예약한 날을 기록합니다.

```powershell
.venv\Scripts\python -m haru mark 2026-12-03 SCHEDULED
```

- 예약 확인: Facebook → 크리에이터 대시보드 → 콘텐츠 라이브러리 → 예약됨
- 2026-12-02 기준 달력에서 12월 31일까지(29일 뒤까지) 고를 수 있었습니다.
- **완전 자동은 아닙니다.** 예약이 떨어지기 전에 PC를 켜고 다시 예약해야 합니다.
- 상태: 29일 치 제작 통과 / 예약은 **7건(12월 3일~9일)** 확인 / 실제로 올라가는 것은 아직 미확인

## 2. 원래 프롬프트에서 바꾼 것

| 원래 | 바꾼 것 | 이유 |
|---|---|---|
| 07:00에 시작 | **06:35에 시작해 미리 만들고 07:00에 게시**. 07:10·12:40에 백업 | 팩폭·이슈플로우에서 GitHub 예약이 몇 시간씩 늦었습니다. 07:00에 시작하면 만드는 시간만큼 또 늦습니다 |
| AI가 원고를 모두 작성 | **출처의 실제 문장에 묶어 둔 주제 은행**을 쓰고, Gemini는 첫 문장만 바꿈 | AI가 사실·숫자를 지어낼 길을 막습니다 |
| 출처 확인 | 게시 전에 출처를 다시 열어 **근거 문장이 남아 있는지** 확인. 사라졌으면 다른 주제 | 정보가 바뀐 글을 올리지 않습니다 |
| 데이터 분야 | 숫자는 세계은행 API 값만 사용. 나라 비교는 **같은 연도끼리만** | 가짜 통계와 잘못된 비교를 막습니다 |
| 토큰을 주소에 붙임 | 토큰을 요청 머리글로만 전송 | 로그에 토큰이 남지 않습니다 |
| 이력 JSON | `state` 브랜치에 저장. **게시 직전과 직후 두 번** 저장 | 중간에 끊겨도 두 번 올리지 않습니다 |
| 이력만 보고 중복 판단 | **페이지의 실제 게시물도 조회** (`#하루발견` 표식) | 이력이 사라져도 안전합니다 |
| 비공개 저장소 | 만들어 두신 **공개 저장소** 유지 | 공개 저장소는 Actions 시간이 무료입니다. 이력에는 공개 게시물 정보만 담습니다 |
| 화풍 8종 | **7종** (사진 화풍 제외) | 아래 3번 참고 |

## 3. 구현하지 않은 것

- **Wikimedia 사진**: Wikimedia는 자동 프로그램에 운영자 연락처를 요구합니다. 개인 정보를 동의 없이 보낼 수 없어, 직접 그린 SVG와 아이콘(Lucide, ISC)만 씁니다.
- **Gemini로 새 주제 만들기**: 하지 않습니다. 새 주제는 `config/topics`에 추가합니다.
- **맞춤법 검사기**: 무료이면서 믿을 만한 API가 없어 사람이 쓴 문장을 그대로 씁니다.
- **Edge TTS 음성, Telegram 알림**: 넣지 않았습니다. 영상은 무음이고, 실패하면 GitHub가 알림을 보냅니다.
- **AI 생성 표시**: Page 게시 API 문서에서 해당 값을 찾지 못해 넣지 않았습니다.
- **주제 수**: 글 주제 25개 + 데이터 42개. 처음 한 달은 고르게 나오지만, **그 뒤 60일 규칙이 풀릴 때까지 데이터 분야가 많아집니다.** 글 주제를 추가하면 해결됩니다.

## 4. Facebook 연결 (한 번만)

> **API로 자동 게시하려면 페이지가 꼭 필요합니다.** 2026-12-02에 확인한 "하루발견" 계정은 개인 프로필입니다. Meta는 2018년에 개인 프로필 게시 API 권한(`publish_actions`)을 없앴습니다. 로그인 쿠키를 서버에 두고 브라우저로 올리는 방식은 계정이 막힐 수 있어 쓰지 않습니다. 개인 프로필에는 1-1번의 예약 게시를 씁니다. 이 4번은 나중에 페이지를 쓸 때만 필요합니다.

1. **페이지 만들기**: facebook.com/pages/create (예: "하루발견")
2. **앱 준비**: developers.facebook.com/apps 에서 앱을 만들고 이용 사례 "페이지 관리"를 추가합니다.
3. **앱을 게시(라이브)** 로 바꿉니다. "개발 중" 앱이 올린 글은 앱 관리자 말고는 보지 못할 수 있습니다. 첫 게시 뒤 로그아웃한 창에서 글이 보이는지 꼭 확인하세요.
4. **그래프 API 탐색기**에서 앱을 고르고 `pages_show_list`, `pages_read_engagement`, `pages_manage_posts` 를 추가해 사용자 토큰을 만듭니다. 이때 하루발견 페이지를 선택합니다.
5. 아래 명령을 실행하고 앱 ID·앱 시크릿·토큰을 넣습니다. 토큰은 화면에 보이지 않고, 만료 없는 페이지 토큰으로 바뀌어 GitHub Secrets에 저장됩니다.

```powershell
.venv\Scripts\python -m haru setup-auth
```

6. 연결 확인

```powershell
gh workflow run daily-facebook.yml -R Logic-Phantom/haru-discovery -f mode=auth
```

7. 확인이 끝나면 게시를 켭니다 (기본은 꺼짐).

```powershell
gh variable set PUBLISH_ENABLED -R Logic-Phantom/haru-discovery --body true
```

| 이름 | 위치 | 필수 |
|---|---|---|
| `FB_PAGE_ID`, `FB_PAGE_ACCESS_TOKEN` | Secrets | 예 |
| `GEMINI_API_KEY` | Secrets | 아니오 (무료 한도 안에서만 사용) |
| `PUBLISH_ENABLED` | Variables | `true`일 때만 게시 |
| `FB_GRAPH_API_VERSION` | Variables | 아니오 (기본 v26.0) |

`DRY_RUN=true` 이면 항상 만들기만 합니다.

## 5. 동작 순서

```
06:35 GitHub Actions 시작 (PC 불필요)
 → state 브랜치에서 이력 읽기 → 오늘 이미 게시했나? (이력 + 페이지 조회)
 → 분야·주제 선정 → 출처 재확인 → 본문·카드 제작 → 자동 검사 (최대 2회 보정)
 → 07:00까지 대기 → '게시 중' 기록 → 사진 올리기 → 게시물 1개 → 결과 기록
```

- 검사에 떨어지면 다른 주제로 바꿉니다. 모두 떨어지면 **게시하지 않고** 실패로 기록합니다.
- 응답이 끊기면 다시 보내지 않고 페이지를 조회합니다. 그래도 모르면 `UNCERTAIN`으로 멈춥니다.
- 여러 장 게시가 **확실히** 실패했을 때만 요약 카드 1장으로 올립니다.
- 23:00 이후에는 게시하지 않습니다.

**07:00을 더 정확히 맞추려고** Claude 클라우드 예약 작업 "하루발견 06:45 Facebook 게시 트리거"가 매일 아래 명령을 실행합니다 (관리: https://claude.ai/code/routines). 중복 실행은 스스로 막습니다.

```powershell
python scripts/dispatch_daily.py --repo Logic-Phantom/haru-discovery
```

## 6. 명령

설치:

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install -r requirements.txt
```

Chrome이 설치돼 있어야 합니다 (GitHub 서버에는 이미 있음).

| 명령 (`.venv\Scripts\python -m haru …`) | 하는 일 |
|---|---|
| `preview [--date 2026-12-10] [--topic dog]` | 미리보기 만들기 (게시 안 함) |
| `video --topic dog_bodylang` | 카드 + 세로 영상 |
| `today` / `today --live` | 시험 실행 / 실제 실행 (스위치가 켜져 있을 때만) |
| `pick --days 60` | 앞으로의 분야·주제 모의 선정 |
| `verify` | 모든 출처 다시 확인 |
| `auth` / `setup-auth` | 연결 확인 / 토큰 등록 |
| `history`, `stock`, `dup "제목"` | 게시 이력 / 남은 주제 / 비슷한 주제 찾기 |

시험: `.venv\Scripts\python -m pytest -q`

GitHub Actions에서 `daily-facebook`을 직접 실행할 때는 `today`, `dry-run`, `publish-now`, `auth` 중에서 고릅니다.

## 7. 폴더

```
haru/       core(설정·이력) topics(선정·출처) worldbank writer render quality video facebook pipeline
config/     settings.yaml, topics/(life work dog world data).yaml
assets/     fonts(Noto Sans KR, OFL) icons(Lucide, ISC)
scripts/    state_push.sh, dispatch_daily.py
tests/      자동 시험
.github/    daily-facebook.yml(매일), ci.yml(시험)
state 브랜치  history.json (최근 120일)
```

기술: Python 3.12, Playwright(Chrome), Pillow, FFmpeg, GitHub Actions.

## 8. 주제 추가

`config/topics/분야.yaml`에 같은 모양으로 추가합니다. `sources.quotes`에는 출처 페이지에 **실제로 있는 문장**을 넣고, 새 사이트면 `settings.yaml`의 `whitelist`에 추가합니다. 새 아이콘은 Lucide에서 `assets/icons`에 넣습니다. 그다음 `verify`와 시험을 돌립니다.

## 9. 무료 한도

- GitHub Actions: 공개 저장소는 무료. 하루 약 30분(대부분 대기).
- Gemini: 하루 최대 1번 호출. 한도를 넘으면 준비된 문장을 쓰고 유료로 넘어가지 않습니다. 개인정보는 보내지 않습니다.
- 세계은행 API: 키 없이 무료.

## 10. 문제가 생기면

| 증상 | 조치 |
|---|---|
| `AUTH` | 토큰이 만료·취소됨 → 4번의 4~5를 다시 |
| `PERMISSION` | 권한 3개와 페이지 관리 권한 확인 |
| `UNCERTAIN` | 페이지에서 오늘 글을 직접 확인. 그날은 다시 올리지 않습니다 |
| `HOLD` | Actions 요약에서 제외된 주제의 이유 확인 |
| 예약이 안 돎 | 공개 저장소는 60일 동안 활동이 없으면 예약이 꺼집니다. Actions 탭에서 다시 켭니다 |
| 글이 나에게만 보임 | 앱이 "개발 중"인지 확인 |

## 11. 작업 내역

- **2026-12-02**: 첫 구현. 기존 프로젝트(팩폭선배·기묘한 기록·이슈플로우) 분석, 콘텐츠·카드·검사·게시·자동 실행·시험 작성.
- **2026-12-02**: GitHub 서버 시험 실행 성공. 06:45 예약 작업 추가. "하루발견"이 개인 프로필임을 확인해 실제 게시 연결은 보류.
- **2026-12-02**: 프로필 예약 방식 추가(`batch`, `mark`). 프로페셔널 모드를 켜고 12월 3일 07:00 글을 예약.
- **2026-12-02**: 12월 4일~9일 글 6개를 전체 공개 07:00으로 예약. 예약 목록에서 7건 확인.
- **2026-12-02**: 하루발견 프로필에 첫 글(라바시)을 15:27에 전체 공개로 바로 게시. 프로필에서 글과 카드 5장 확인.
