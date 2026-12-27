---
name: connect-tools
description: 스페이스베이스 사내 도구(네이버웍스 WORKS MCP · 네이버웍스 API 2.0 · 카카오톡 kakao-read · Aside · AutoCAD/SketchUp) 연결을 대화형으로 도와주고 실제 동작을 검증한다. "사내 도구 연결", "외부 도구 연결", "네이버웍스 연결", "카톡 연결", "Aside 연결", "connect-tools" 등을 언급하면 자동 실행.
allowed-tools:
  - Read
  - Bash
  - Write
  - Edit
---

# connect-tools — 스페이스베이스 사내 도구 연결 도우미

1회차·2회차 현장에서 스페이스베이스 사내 도구를 안전하고 빠르게 연결하고, **등록만 하고 끝내지 않고 실제 동작까지 확인**하는 스킬입니다.
전체 배경과 제약은 `00-system/03-guides/사내도구-연동-가이드.md`가 원본입니다.

## 먼저 할 일

사용자가 특정 도구를 지목했으면 그 도구 절차로 바로 갑니다. 그냥 "외부 도구 연결해줘"라고 했으면 아래 네 가지 중 무엇부터 연결할지 하나만 고르게 합니다.

1. **네이버웍스 WORKS MCP** — 메일·캘린더·드라이브·게시판·할 일 (가장 빠름)
2. **네이버웍스 API 2.0 (`naver-works`)** — 연차·부재일정·전자결재·배치 자동화
3. **카카오톡 읽기 (`kakao-read`)** — 내 윈도우 PC 카톡 단톡방 읽기
4. **Aside 브라우저** — 네이버 밴드 일정·API 없는 사내/거래처 웹 화면 연동

---

## 1. 네이버웍스 WORKS MCP 연결 (공식 원격 HTTP MCP)

### 1-1. 사전 관리자 확인 (막히면 여기서 바로 잡는다)
사용자에게 아래 두 항목이 켜져 있는지 한 번 묻습니다.
- 네이버웍스 관리자: `Admin > Apps > WORKS MCP` 추가 및 구성원 허용
- Claude Team 관리자: Claude Team 관리 화면에서 커스텀 커넥터(`https://mcp.worksmobile.com/mcp`) 허용

### 1-2. 기존 등록 충돌 확인 (덮어쓰기 금지)
```bash
if command -v claude >/dev/null 2>&1; then
  claude mcp list 2>&1
else
  echo "claude CLI 없음 — Claude 데스크탑 앱 커넥터 화면에서 직접 등록"
fi
```
- 이미 `works-mcp`가 `https://mcp.worksmobile.com/mcp`로 등록돼 있으면 다시 등록하지 않고 1-4 검증으로 갑니다.
- `works-mcp`라는 이름으로 다른 주소가 등록돼 있으면 덮어쓰지 않고 멈춰 사용자에게 알립니다.

### 1-3. 등록 (환경별 공식 경로)
- **Claude 데스크탑 앱 (커넥터 UI — 팀 관리자 허용 시 가장 쉬움):**
  1. 앱 `Settings → Connectors` (또는 `Customize → Connectors → +`) → `Add custom connector`
  2. Name: `works-mcp` / URL: `https://mcp.worksmobile.com/mcp`
  3. `Connect` 클릭 → 브라우저에서 스페이스베이스 네이버웍스 계정으로 OAuth 로그인
- **Claude Code CLI (`claude` 명령 사용 가능 시):**
  ```bash
  claude mcp add --transport http --scope user works-mcp https://mcp.worksmobile.com/mcp
  ```
  등록 후 **새 대화**를 열어 `/mcp` → `works-mcp` 선택 → 브라우저에서 네이버웍스 OAuth 로그인을 마칩니다.
  *(공식 주소 `https://mcp.worksmobile.com/mcp` 외 다른 프록시·대체 주소는 절대 등록하지 않습니다.)*

### 1-4. 완료 판정 (셋을 따로 확인)
설정 파일만 고치고 "완료"라고 하지 않습니다. 아래 셋을 각각 확인해 보고합니다.
1. **등록:** `claude mcp list` 또는 커넥터 목록에 `works-mcp`가 보임
2. **인증:** OAuth 로그인 뒤 상태가 연결됨(authenticated)
3. **도구 목록:** `works-mcp` 도구가 비어 있지 않음

---

## 2. 네이버웍스 API 2.0 연결 (`naver-works` 스킬)

연차·부재일정·전자결재 API 연동이나 자동화가 필요하면 `.claude/skills/naver-works/SKILL.md`를 열어 그 절차대로 진행합니다.

---

## 3. 카카오톡 단톡방 읽기 (`kakao-read` — 윈도우)

### 3-1. 환경 확인
```bash
PY=""
for c in python3 python py; do
  v=$("$c" --version 2>&1) || continue
  case "$v" in Python\ 3.*) PY="$c"; break ;; esac
done
echo "Python: ${PY:-없음}"
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    tasklist 2>/dev/null | grep -qi "KakaoTalk" && echo "KakaoTalk: 실행 중" || echo "KakaoTalk: 미실행 — 카톡 PC 앱을 먼저 켜세요" ;;
  Darwin)
    command -v sqlcipher >/dev/null 2>&1 && echo "sqlcipher: 설치됨" || echo "sqlcipher: 미설치 (brew install sqlcipher)" ;;
esac
```

### 3-2. 실제 읽기 1회 시험
환경이 정상이면 `kakao-read` 스킬 절차대로 최근 대화방 목록을 1회 읽어 연결을 확인합니다(읽기 전용). 방 목록이 나오면 완료입니다.

---

## 4. Aside 브라우저 연결

```bash
command -v aside >/dev/null 2>&1 && aside --version || echo "Aside CLI 미설치"
```
- 미설치면 안내합니다: `https://aside.com/download` 설치 → 로그인 → `Settings > Models > Providers`에서 AI 구독 연결 → `Settings > Developers`에서 Aside CLI 설치 + Claude Code 스킬 추가 → Claude 데스크탑 앱 완전 종료 후 재실행.
- 설치됐으면 `aside guide`를 읽고 네이버 페이지 제목만 읽기 1회 시험(클릭·쓰기 금지)으로 연결을 확인합니다.

---

## 5. 설계팀 · 관리부 추가 도구

AutoCAD(DXF `ezdxf` · Windows COM MCP), SketchUp(Ruby+TCP MCP), Higgsfield, 통장·홈택스·볼타 연동은 `00-system/03-guides/사내도구-연동-가이드.md`를 열어 단계별로 안내합니다. 실기 미테스트 항목(AutoCAD/SketchUp MCP)은 반드시 테스트 파일 사본으로 PC 1대에서 먼저 시험합니다.

## 안전 규칙

- API 키·비밀번호·토큰·OAuth 콜백 코드는 대화창·노트·`CLAUDE.md`에 남기지 않고 `.env` 또는 `~/.config/`에만 보관합니다.
- `.mcp.json`에 특정 직군 전용 로컬 MCP(AutoCAD·SketchUp)나 중복 `works-mcp`를 임의로 추가하지 않습니다.
