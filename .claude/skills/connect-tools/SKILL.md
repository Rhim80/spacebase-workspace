---
name: connect-tools
description: 스페이스베이스 사내 도구(네이버웍스 WORKS MCP · 네이버웍스 API 2.0 · 카카오톡 kakao-read · Aside · AutoCAD/SketchUp) 연결을 대화형으로 도와주고 실제 동작을 검증한다. "사내 도구 연결", "외부 도구 연결", "네이버웍스 연결", "WORKS MCP 연결", "카톡 연결", "Aside 연결", "connect-tools" 등을 언급하면 자동 실행.
allowed-tools:
  - Read
  - Bash
  - Write
  - Edit
---

# connect-tools — 스페이스베이스 사내 도구 연결 도우미

1회차·2회차 현장에서 스페이스베이스 사내 도구를 안전하고 빠르게 연결하고, **등록만 하고 끝내지 않고 실제 동작까지 확인**하는 스킬입니다.
전체 배경과 제약은 `00-system/03-guides/사내도구-연동-가이드.md`가 원본입니다.

## 사전 조건 (윈도우 공통)

윈도우 PC에서는 **Git for Windows(Git Bash)** 설치가 필수입니다. Claude Code가 Git Bash 대신 PowerShell 모드로 열리면 이 스킬과 워크스페이스 훅의 Bash 명령이 동작하지 않습니다. 먼저 아래 한 줄로 Bash 실행 환경을 확인합니다.

```bash
echo "Shell: ${BASH_VERSION:-not-bash} | OS: $(uname -s)"
```

## 먼저 할 일

사용자가 특정 도구를 지목했으면 그 도구 절차로 바로 갑니다.
- "네이버웍스 연결해줘" → 아래 **1. WORKS MCP**가 기본입니다.
- "네이버웍스 API 연결해줘" / 연차·결재 연동 → **2. `naver-works` 스킬**로 바로 갑니다.
- 도구를 지목하지 않았으면 아래 네 가지 중 무엇부터 연결할지 하나만 고르게 합니다.

1. **네이버웍스 WORKS MCP** — 메일·캘린더·드라이브·게시판·할 일 (가장 빠름)
2. **네이버웍스 API 2.0 (`naver-works`)** — 연차·부재일정·전자결재·배치 자동화
3. **카카오톡 읽기 (`kakao-read`)** — 내 윈도우 PC 카톡 단톡방 읽기
4. **Aside 브라우저** — 네이버 밴드 일정·API 없는 사내/거래처 웹 화면 연동

---

## 1. 네이버웍스 WORKS MCP 연결 (공식 원격 HTTP MCP)

공식 가이드(`https://mcp.worksmobile.com/llm-setup-guide` v1.4)와 Anthropic Claude Team 공식 절차(`Organization settings > Connectors`)를 따릅니다.

### 1-1. 관리자 사전 설정 2가지 (1회 · 일반 직원은 할 수 없음)
사용자에게 아래 두 항목이 먼저 끝났는지 확인합니다.
1. **네이버웍스 Admin:** `Admin > Apps > WORKS MCP` 추가 → 허용 구성원 및 기능별 읽기/쓰기 권한 설정
2. **Claude Team Owner / Primary Owner:** Claude Team 관리 화면 **`Organization settings > Connectors > Add > Custom > Web`**에서 아래 값으로 조직 공용 커넥터 사전 등록
   - Name: `works-mcp`
   - URL: `https://mcp.worksmobile.com/mcp`
   *(Anthropic Team 요금제 공식 규정상 커스텀 커넥터 URL 추가는 Owner만 할 수 있으며, 일반 직원 화면에는 URL 추가 메뉴가 없습니다.)*

### 1-2. 클라이언트 확인 및 기존 등록·충돌 점검 (읽기 전용 · 덮어쓰기 금지)
실행 중인 클라이언트(Claude 데스크탑 앱 Code 탭 vs 터미널 Claude Code CLI)와 확인 가능한 설정 범위를 먼저 구분합니다.

```bash
if command -v claude >/dev/null 2>&1; then
  if out=$(claude mcp list 2>&1); then
    printf '%s\n' "$out"
  else
    echo "CLI_CHECK_FAILED: $out"
  fi
else
  echo "CLI_NOT_FOUND: Claude 데스크탑 앱 커넥터 화면에서 직접 확인"
fi
```
- `CLI_CHECK_FAILED`는 "미등록"이 아니라 **CLI 조회 실패**로 보고합니다.
- `works-mcp`가 이미 `https://mcp.worksmobile.com/mcp`로 등록돼 있으면 다시 등록하지 않고 1-4 검증으로 갑니다.
- `works-mcp` 이름으로 **다른 주소**가 등록돼 있으면 절대 덮어쓰지 않고 즉시 멈춰 `BLOCKED`(기존 등록 충돌 + 충돌 주소)로 보고합니다.
- 확인할 수 없는 설정 범위(예: 데스크탑 앱 조직 커넥터 UI)가 있으면 그 범위를 확인하지 못했다고 명시합니다.

### 1-3. 직원 연결 (환경별 분기 — 중복 등록 금지)
- **A. Claude 데스크탑 앱 (Code 탭 · 스페이스베이스 일반 직원 1순위):**
  - 설정 파일을 직접 고치거나 `claude mcp add`를 실행하지 않습니다.
  - 일반 직원에게 아래 순서를 안내합니다:
    1. Claude 데스크탑 앱의 `Connectors` 화면(또는 `Customize → Connectors`)에서 팀 소유자가 미리 등록해 둔 **`works-mcp`**를 찾습니다(안 보이면 팀 소유자에게 1-1 등록 요청 → `BLOCKED`).
    2. **`Connect`**를 누릅니다.
    3. 브라우저 OAuth 동의 화면에서 **발급자·도메인·본인 스페이스베이스 계정·요청 권한**을 직접 확인한 뒤 승인합니다.
    4. 완료 후 **새 대화(Code 탭)**를 열어 연결과 도구 목록을 확인합니다.
- **B. 터미널 Claude Code CLI (`claude` 명령을 직접 쓰는 경우 · 2순위):**
  - 데스크탑 앱 조직 커넥터에 없는 CLI 단독 환경에서만 사용자(user) 범위로 등록합니다:
  ```bash
  claude mcp add --transport http --scope user works-mcp https://mcp.worksmobile.com/mcp
  ```
  - 실제 설치 범위(`user`)를 보고하고, **새 세션**에서 `/mcp` → `works-mcp` 선택 → 브라우저 OAuth 동의 화면 확인 후 로그인합니다.
- *(공식 주소 `https://mcp.worksmobile.com/mcp` 외 다른 프록시·대체 주소는 절대 등록하지 않습니다.)*

### 1-4. 완료 판정 (공식 가이드 v1.4 §2 — 3항목 개별 보고 + 5개 상태)
설정 추가만으로 완료라 하지 않고 아래 세 항목을 각각 보고합니다(Desktop 환경은 실제 Code 탭 세션에 전달된 커넥터·도구 목록이 최종 기준):
1. **등록:** 클라이언트가 `works-mcp`를 인식해 표시함
2. **인증:** 클라이언트에서 `authenticated`/연결됨 상태 확인
3. **도구 목록:** `works-mcp` 도구 목록이 비어 있지 않음

최종 상태는 반드시 아래 다섯 토큰 중 하나로 명시합니다.
- `NOT_STARTED` · `REGISTERED_UNAUTHENTICATED` · `AUTHENTICATED_TOOLS_UNVERIFIED` · `COMPLETE` · `BLOCKED`
- 인증 상태를 클라이언트에서 직접 확인할 수 없으면 `REGISTERED_UNAUTHENTICATED`로 보고합니다.
- **설치 검증 단계에서는 읽기 도구도 호출하지 않습니다.** 실제 메일·일정 조회는 사용자가 별도로 요청할 때 진행합니다.

---

## 2. 네이버웍스 API 2.0 연결 (`naver-works` 스킬)

연차·부재일정·전자결재 API 연동이나 자동화는 `.claude/skills/naver-works/SKILL.md`를 열어 그 절차대로 진행합니다.
- OAuth 2.0 기본 모드는 파이썬 3.9+ 표준 라이브러리만 쓰므로 `.venv`나 추가 패키지 없이 바로 실행됩니다.
- 네이버웍스 공식 규격상 Redirect URL은 **HTTPS**(`https://127.0.0.1:8789/callback`)가 기본이며, `login --prepare` → 브라우저 로그인·동의 화면 확인 → `~/.config/naver-works/callback.txt` 저장(또는 터미널 숨김 입력) → `login --complete`로 `state`를 대조해 토큰을 발급합니다. **인증 코드가 든 리다이렉트 주소는 Claude 대화창에 붙여 넣지 않습니다.**

---

## 3. 카카오톡 단톡방 읽기 (`kakao-read` — 윈도우 · Mac)

### 3-1. 실행 전 고지 및 확인 (필수)
윈도우에서 `kakao_win.py`를 처음 돌리기 전에 아래 세 가지를 사용자에게 짧게 알리고 진행 동의를 받습니다.
- 실행 중인 카카오톡 프로세스 메모리를 잠시 읽어 열려 있는 대화방을 추출하며, **임시 덤프 파일(`kt_kakao*.dmp`)은 스캔 직후 즉시 삭제**되고 추출된 대화만 워크스페이스 밖 `~/.config/kakao-read/store.db`에 저장됩니다.
- 카카오톡에 열어 둔 개인 대화도 메모리에 함께 올라올 수 있습니다.
- `procdump64.exe`(Microsoft Sysinternals)는 공식 지원 표기가 **Windows 11 이상**이므로 Windows 10 PC에서는 동작 여부를 직접 확인해야 합니다.

### 3-2. 파이썬 3.9+ 확인 및 OS별 자가진단·동기화
매 명령마다 `.claude/scripts/find_python.sh`로 파이썬을 같은 셸 안에서 잡습니다(앞 명령의 변수는 다음 명령에 남지 않습니다).

```bash
PY=$(bash .claude/scripts/find_python.sh) && "$PY" --version
```
파이썬 3.9+가 없으면 윈도우는 `winget install --id Python.Python.3.12 -e` 설치를 시도합니다(`winget`이 없는 Windows 10 PC는 `https://www.python.org/downloads/windows/`에서 설치). 설치 후 Claude 앱을 완전히 닫았다가 다시 엽니다.

- **윈도우 (`MINGW*`/`MSYS*`/`CYGWIN*`) 또는 WSL (`/mnt/c` 존재):**
  1. 자가진단:
     ```bash
     PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/kakao-read/scripts/win/kakao_win.py doctor
     ```
  2. 카카오톡이 꺼져 있으면 **카카오톡 PC 앱을 켜고 읽을 업무 대화방을 1개 이상 열어 스크롤**하도록 안내합니다.
  3. 동기화 실행(최초 1회 `procdump64.exe` 자동 다운로드, 스캔 후 임시 덤프 즉시 삭제):
     ```bash
     PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/kakao-read/scripts/win/kakao_win.py sync
     ```
     - 방화벽·백신·관리자 권한 오류가 나면 권한을 우회하지 말고 오류를 그대로 알리고 멈춥니다.
     - **완료 판정 기준:** `sync` 명령이 오류 없이 끝나고(종료 코드 0, 임시 덤프 파일 삭제 확인 완료) 출력에서 **`이번 덤프 스캔: 메시지 N건`이 0보다 커야** 이번 연결이 성공한 것입니다(`rooms`는 과거 누적 DB를 읽으므로 `sync`가 0건인데 옛 방이 뜬 것을 성공으로 오판하지 않습니다). 임시 덤프 삭제 실패 오류가 나면 연결 완료로 처리하지 않고 수동 삭제를 먼저 안내합니다.
  4. 방 목록 확인(읽기 전용 — 윈도우 방 라벨은 실제 방 제목이 아니라 참여자 이름 기준이며, `카톡 체크`는 Mac 전용입니다):
     ```bash
     PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/kakao-read/scripts/win/kakao_win.py rooms
     ```
- **Mac (`Darwin`):**
  ```bash
  command -v sqlcipher >/dev/null 2>&1 && echo "sqlcipher OK" || echo "sqlcipher 미설치 (brew install sqlcipher)"
  PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/kakao-read/scripts/kakao_read.py chats 5
  ```

---

## 4. Aside 브라우저 연결

CLI 설치, 로컬 브라우저 실제 접근, Claude Code 스킬 연결, 대상 서비스 로그인, AI 모델 구독 연결의 **다섯 상태를 따로 판정**합니다(`typeof page`는 `null`도 `object`로 나와 쓰지 않습니다).

```bash
if command -v aside >/dev/null 2>&1; then
  echo "Aside CLI: $(aside --version 2>&1)"
  aside repl --host local << 'EOF'
const tab = await openTab('https://docs.aside.com/');
const title = await tab.title();
await closeTab(tab);
console.log('ASIDE_LOCAL_TAB_OK:', title);
EOF
else
  echo "Aside CLI 미설치"
fi
```
- **CLI 미설치:** `https://aside.com/download` 설치(Windows 10 22H2+·11 / macOS 15+) → 로그인 → `Settings > Developers`에서 Aside CLI 설치 + Claude Code 스킬 추가 → Claude 데스크탑 앱 완전 종료 후 재실행 순서를 안내합니다.
- **CLI는 있는데 `aside repl --host local`이 실패:** Aside 앱 미실행, 개발자 연결 미완료, 또는 **Windows에서 브라우저와 CLI가 서로 다른 Windows 사용자/권한으로 실행되어 설치 키 오류**가 난 경우입니다. Aside 앱을 같은 일반 사용자 권한으로 켜고 다시 확인합니다.
- **`ASIDE_LOCAL_TAB_OK:` + 실제 제목 출력:** 로컬 브라우저 연결은 확인 완료입니다. 이후 네이버 밴드·거래처 웹 등을 쓰려면 Aside 브라우저에서 해당 사이트에 직접 로그인하면 되고, Aside 내장 AI 에이전트(`aside "<지시>"`)까지 쓸 때만 `Settings > Models > Providers` 구독 연결을 추가로 안내합니다.

---

## 5. 설계팀 · 관리부 추가 도구

AutoCAD(DXF `ezdxf` · Windows COM MCP), SketchUp(Ruby+TCP MCP), Higgsfield, 통장·홈택스·볼타 연동은 `00-system/03-guides/사내도구-연동-가이드.md`를 열어 단계별로 안내합니다. 실기 미테스트 항목(AutoCAD/SketchUp MCP)은 반드시 테스트 파일 사본으로 PC 1대에서 먼저 시험합니다.

## 안전 규칙

- API 키·비밀번호·토큰·OAuth 리다이렉트 주소(코드 포함)는 대화창·노트·`CLAUDE.md`에 남기지 않고 `.env` 또는 `~/.config/`에만 보관합니다.
- `.mcp.json`에 특정 직군 전용 로컬 MCP(AutoCAD·SketchUp)나 중복 `works-mcp`를 임의로 추가하지 않습니다.
