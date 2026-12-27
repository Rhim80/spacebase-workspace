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

### 1-2. 기존 등록·충돌 확인 (읽기 전용 · 덮어쓰기 금지)
```bash
if command -v claude >/dev/null 2>&1; then
  claude mcp list 2>&1
else
  echo "claude CLI 없음 — Claude 데스크탑 앱 커넥터 화면에서 확인·등록 진행"
fi
```
- `works-mcp`(또는 `claude.ai works-mcp`)가 이미 `https://mcp.worksmobile.com/mcp`로 등록돼 있으면 다시 등록하지 않고 1-4 검증으로 갑니다.
- `works-mcp`라는 이름으로 **다른 주소**가 등록돼 있으면 덮어쓰지 않고 즉시 멈춰 `BLOCKED`(기존 등록 충돌)로 알립니다.
- `claude` CLI가 없어도 오류가 아닙니다(윈도우 Claude 데스크탑 앱 기본 환경). 바로 1-3-A로 진행합니다.

### 1-3. 등록 (환경별 우선순위 — 중복 등록 금지)
- **A. Claude 데스크탑 앱 (Code 탭 · 스페이스베이스 기본 1순위):**
  - 설정 파일을 직접 고치거나 `claude mcp add`를 중복 실행하지 않습니다. 앱 커넥터에 한 번 붙이면 Chat 탭과 Code 탭 모두에서 동작합니다.
  - 사용자에게 아래 4단계를 안내합니다:
    1. 앱 `Customize → Connectors → + → Add custom connector` (또는 `Settings → Connectors → Add custom connector`)
    2. Name: `works-mcp` / URL: `https://mcp.worksmobile.com/mcp`
    3. `Connect` 클릭 → 브라우저에서 스페이스베이스 네이버웍스 계정으로 OAuth 로그인
    4. 로그인 완료 후 **새 대화**를 열어 연결 확인
- **B. 터미널 Claude Code CLI (`claude` 명령을 직접 쓰는 환경 · 2순위):**
  - 데스크탑 앱 커넥터에 등록하지 않은 CLI 사용자에게만 실행합니다:
  ```bash
  claude mcp add --transport http --scope user works-mcp https://mcp.worksmobile.com/mcp
  ```
  - 등록 후 **새 세션**을 열어 `/mcp` → `works-mcp` 선택 → 브라우저에서 네이버웍스 OAuth 로그인을 마칩니다.
- *(공식 주소 `https://mcp.worksmobile.com/mcp` 외 다른 프록시·대체 주소는 절대 등록하지 않습니다.)*

### 1-4. 완료 판정 (공식 가이드 기준 — 3항목 개별 보고)
설정만 추가하고 "완료"라고 하지 않습니다. 아래 셋을 각각 확인해 보고합니다.
1. **등록:** 커넥터 화면 또는 `claude mcp list`에 `works-mcp`가 보임
2. **인증:** OAuth 로그인 뒤 상태가 연결됨(authenticated)
3. **도구 목록:** `works-mcp` 도구 목록이 비어 있지 않음

최종 상태는 `COMPLETE` / `REGISTERED_UNAUTHENTICATED` / `AUTHENTICATED_TOOLS_UNVERIFIED` / `BLOCKED` 중 하나로 분명히 적습니다. 설치 검증 단계에서는 읽기 도구도 임의로 호출하지 않고, 실제 메일·일정 조회는 사용자가 따로 요청할 때 실행합니다.

---

## 2. 네이버웍스 API 2.0 연결 (`naver-works` 스킬)

연차·부재일정·전자결재 API 연동이나 자동화가 필요하면 `.claude/skills/naver-works/SKILL.md`를 열어 그 절차대로 진행합니다.
- OAuth 2.0 기본 모드는 파이썬 표준 라이브러리만 쓰므로 `.venv`나 추가 패키지 없이 바로 실행됩니다.
- `login` 명령을 실행하기 전에 사용자에게 **"브라우저가 열리면 90초 안에 네이버웍스 로그인·2차 인증을 마쳐 주세요"**라고 먼저 알립니다. 시간이 지나거나 포트가 막히면 `login --url-only`로 주소를 열고, 로그인 뒤 주소창 전체를 `login --code "<리다이렉트 주소>"`로 넘깁니다.

---

## 3. 카카오톡 단톡방 읽기 (`kakao-read` — 윈도우 · Mac)

### 3-1. 파이썬 찾기 (윈도우 Microsoft Store 가짜 스텁 회피)
```bash
PY=""
for c in python3 python py; do
  v=$("$c" --version 2>&1) || continue
  case "$v" in Python\ 3.*) PY="$c"; break ;; esac
done
if [ -z "$PY" ] && [ -n "${LOCALAPPDATA:-}" ]; then
  for exe in "$LOCALAPPDATA"/Programs/Python/Python3*/python.exe; do
    [ -x "$exe" ] && PY="$exe" && break
  done
fi
echo "Python: ${PY:-없음}"
```
파이썬 3이 없으면 윈도우는 `winget install --id Python.Python.3.12 -e` 설치 후 Claude 앱을 완전히 닫았다가 다시 열게 안내합니다.

### 3-2. OS별 자가진단과 첫 동기화
- **윈도우 (`MINGW*`/`MSYS*`/`CYGWIN*`) 또는 WSL (`/mnt/c` 존재):**
  1. 자가진단 실행:
     ```bash
     "$PY" .claude/skills/kakao-read/scripts/win/kakao_win.py doctor
     ```
  2. 카카오톡이 꺼져 있으면 사용자에게 **카카오톡 PC 앱을 켜고 읽을 대화방을 1개 이상 열어 스크롤해 달라**고 안내합니다(윈도우는 메모리에 올라온 방만 읽습니다).
  3. 첫 동기화 실행(최초 1회 `procdump64.exe` 자동 다운로드 → `~/.config/kakao-read/store.db` 저장):
     ```bash
     "$PY" .claude/skills/kakao-read/scripts/win/kakao_win.py sync
     ```
     - 방화벽·윈도우 디펜더·관리자 권한 오류가 나면 권한을 우회하지 말고 오류 내용을 그대로 알려 주고 멈춥니다.
  4. 방 목록 1회 확인(읽기 전용):
     ```bash
     "$PY" .claude/skills/kakao-read/scripts/win/kakao_win.py rooms
     ```
     방 목록이 나오면 완료입니다. 0건이면 카톡에서 방을 열어 스크롤한 뒤 `sync`를 한 번 더 돌립니다.
- **Mac (`Darwin`):**
  - `command -v sqlcipher` 확인(없으면 `brew install sqlcipher`) → `"$PY" .claude/skills/kakao-read/scripts/kakao_read.py chats 5` 실행(초기 미설정이면 `kakao-read`의 `setup` 절차 진행).

---

## 4. Aside 브라우저 연결

### 4-1. CLI와 로컬 브라우저 브리지 확인 (2단계 분리)
```bash
if command -v aside >/dev/null 2>&1; then
  echo "Aside CLI: $(aside --version 2>&1)"
  aside repl << 'EOF'
console.log('ASIDE_BROWSER_OK', typeof page);
EOF
else
  echo "Aside CLI 미설치"
fi
```
- **CLI 미설치:** `https://aside.com/download` 설치(Windows 10 22H2+·11 / macOS 15+) → 로그인 → `Settings > Developers`에서 Aside CLI 설치 + Claude Code 스킬 추가 → Claude 데스크탑 앱 완전 종료 후 재실행 순서를 안내합니다.
- **CLI는 있는데 `aside repl`이 실패:** Aside 브라우저 앱이 꺼져 있거나 개발자 연결이 덜 끝난 상태입니다. Aside 앱을 먼저 켠 뒤 다시 확인합니다.
- **`ASIDE_BROWSER_OK object` 출력:** 로컬 브라우저 연결은 완료입니다(이 단계는 AI 모델 구독 연결 여부와 무관하게 무료로 확인됩니다). 사용자가 Aside 내장 AI 브라우저 작업(`aside "<지시>"`)까지 쓰고 싶어 할 때만 `Settings > Models > Providers`에서 구독 연결을 추가로 안내합니다.

---

## 5. 설계팀 · 관리부 추가 도구

AutoCAD(DXF `ezdxf` · Windows COM MCP), SketchUp(Ruby+TCP MCP), Higgsfield, 통장·홈택스·볼타 연동은 `00-system/03-guides/사내도구-연동-가이드.md`를 열어 단계별로 안내합니다. 실기 미테스트 항목(AutoCAD/SketchUp MCP)은 반드시 테스트 파일 사본으로 PC 1대에서 먼저 시험합니다.

## 안전 규칙

- API 키·비밀번호·토큰·OAuth 콜백 코드는 대화창·노트·`CLAUDE.md`에 남기지 않고 `.env` 또는 `~/.config/`에만 보관합니다.
- `.mcp.json`에 특정 직군 전용 로컬 MCP(AutoCAD·SketchUp)나 중복 `works-mcp`를 임의로 추가하지 않습니다.
