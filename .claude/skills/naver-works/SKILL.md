---
name: naver-works
description: 네이버웍스 API 2.0(OAuth 2.0 및 서비스 계정 JWT)을 직접 연결해 구성원·메일·캘린더·연차·부재일정·전자결재 문서를 조회하고, 승인된 결재 기안을 작성한다. "네이버웍스 API", "네이버웍스 API 연결", "네이버웍스 연차", "부재 일정 조회", "네이버웍스 결재", "결재 문서 조회", "naver-works" 등을 언급하면 자동 실행.
allowed-tools:
  - Read
  - Bash
  - Write
  - Edit
---

# naver-works — 네이버웍스 API 2.0 연동 스킬

네이버웍스 공식 API 2.0 (`https://www.worksapis.com/v1.0/`)을 파이썬 CLI(`scripts/naver_works.py`)로 직접 호출하는 스킬입니다.
- **일상 메일 · 캘린더 · 드라이브 검색**은 공식 `WORKS MCP`가 더 간편합니다(`connect-tools` 참고).
- **전자결재 · 연차 · 부재일정 · 배치 자동화**처럼 WORKS MCP에 없는 기능과 API 2.0 직접 호출은 이 스킬을 씁니다.
- **의존성:** OAuth 2.0 기본 모드는 **파이썬 3.9+ 표준 라이브러리만 사용**하므로 `.venv`나 `pip install` 없이 바로 실행됩니다(서비스 계정 JWT 모드를 쓸 때만 `requirements-jwt.txt` 설치).

---

## 1. 최초 연결 (1회 설정)

### 1-1. Developer Console에서 앱 준비 (네이버웍스 관리자)
1. [NAVER WORKS Developer Console](https://developers.worksmobile.com/) → **API 2.0 → App 추가**
2. **OAuth Scopes**에서 필요한 범위 선택:
   - OAuth 2.0 기본 조회: `user.read`, `mail.read`, `calendar.read`
   - 경영지원(연차·부재·출퇴근): `businessSupport.attendance.read` (쓰기 필요 시 `businessSupport.attendance`)
   - 경영지원(전자결재): `businessSupport.approval.read` (기안 작성 필요 시 `businessSupport.approval`)
   - *(서비스 계정 JWT 모드를 쓸 때는 `mail`·`mail.read`를 제외해야 합니다 — 네이버웍스 공식 규격상 메일·드라이브·할 일·노트는 JWT 미지원.)*
3. **Redirect URL (공식 규격: HTTPS 필수):**
   ```text
   https://127.0.0.1:8789/callback
   ```
   *(네이버웍스 공식 문서는 Redirect URL에 HTTPS 등록을 요구합니다. 회사에서 보유한 HTTPS 콜백 주소가 있다면 그 주소를 써도 됩니다. 실제 콘솔이 `http://127.0.0.1:8789/callback`을 예외 허용하는지는 실기 확인 전입니다.)*
4. 발급된 `Client ID`와 `Client Secret` 확인.

### 1-2. `.env` 파일 만들기 (비밀값은 git에 절대 커밋 금지)
`.claude/skills/naver-works/scripts/.env.example`을 같은 폴더의 `.env`로 복사해 채웁니다. `.env`·`.env.txt`·`*.key`는 `.gitignore`로 차단되어 있으며, 윈도우 메모장이 붙이는 UTF-8 BOM도 안전하게 읽습니다.
- 비밀값(`Client Secret`, 토큰, 개인키 내용, OAuth 리다이렉트 주소)은 **Claude 대화창에 붙여 넣지 않습니다.** 사용자가 `.env` 파일을 직접 열어 채우도록 안내합니다.

### 1-3. 로그인 · 상태 확인 (OAuth 2.0 — HTTPS 기본 2단계)
매 실행마다 `.claude/scripts/find_python.sh`로 파이썬 3.9+ 경로를 같은 명령 안에서 잡습니다.

```bash
PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/naver-works/scripts/naver_works.py status
```

**HTTPS Redirect URL 기본 로그인 (`--prepare` → `--complete`, state 검증 포함):**
1. 인가 URL 생성 및 일회성 `state` 저장(10분 유효 — 기본 브라우저가 자동으로 열립니다):
   ```bash
   PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/naver-works/scripts/naver_works.py login --prepare
   ```
2. 자동으로 열린 브라우저(안 열렸을 때만 출력된 `authorize_url`을 직접 열기)에서 스페이스베이스 네이버웍스 계정으로 로그인하고 권한 화면(발급자·도메인·계정·권한 범위)을 직접 확인한 뒤 승인합니다.
3. 브라우저 주소창이 `https://127.0.0.1:8789/callback?code=...&state=...`로 바뀝니다(로컬 서버가 없으므로 페이지 자체는 "연결할 수 없음"으로 떠도 정상입니다 — **주소창 전체 URL**을 복사합니다).
4. **인증 코드가 Claude 대화창이나 명령 기록에 남지 않도록** 아래 둘 중 하나로 완료합니다:
   - **방법 A (파일 전달 — 가장 쉬움):** 복사한 주소 전체를 `%USERPROFILE%\.config\naver-works\callback.txt`(Mac은 `~/.config/naver-works/callback.txt`, 메모장 저장 시 `callback.txt.txt`가 되지 않도록 파일 형식 "모든 파일" 확인)에 저장한 뒤 실행(`--complete`가 `state`를 검증해 토큰을 발급하고, 성공·만료·오류 여부와 무관하게 `callback.txt`를 즉시 삭제합니다):
     ```bash
     PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/naver-works/scripts/naver_works.py login --complete
     ```
   - **방법 B (터미널 숨김 입력):** 사용자 터미널에서 직접 `login --complete`를 실행해 화면에 보이지 않는 숨김 입력으로 주소 전체를 붙여 넣습니다.

*(참고: 실제 콘솔이 `http://127.0.0.1:8789/callback`을 허용하거나 `NAVER_WORKS_TLS_CERT`·`NAVER_WORKS_TLS_KEY`를 설정한 경우 `login` 단독 실행으로 로컬 콜백 서버를 먼저 열고 90초간 자동 수신합니다. 토큰은 앱(`Client ID`)·인증 방식별로 `~/.config/naver-works/tokens_<해시>.json`에 분리 저장됩니다.)*

**서비스 계정 JWT 모드 (선택 — OAuth와 분리):**
- `.env`에서 `NAVER_WORKS_AUTH_MODE=jwt`, `NAVER_WORKS_SCOPES`에서 `mail`/`mail.read` 제거, `NAVER_WORKS_SERVICE_ACCOUNT`·`NAVER_WORKS_PRIVATE_KEY_PATH` 입력.
- 패키지 설치 및 토큰 발급:
  ```bash
  source .claude/venv.sh && python -m pip install -r .claude/skills/naver-works/scripts/requirements-jwt.txt
  source .claude/venv.sh && python .claude/skills/naver-works/scripts/naver_works.py login
  ```

### 1-4. 연결 검증 (인증 방식별 분기)
- **OAuth 2.0 모드:**
  ```bash
  PY=$(bash .claude/scripts/find_python.sh) && "$PY" .claude/skills/naver-works/scripts/naver_works.py me
  ```
- **서비스 계정 JWT 모드 (`me` 사용 불가 — 공식 규격):**
  ```bash
  source .claude/venv.sh && python .claude/skills/naver-works/scripts/naver_works.py users --count 1
  ```
OAuth는 구성원 정보(`userId`)가, JWT는 구성원 목록 JSON이 돌아오면 연결 완료입니다(HTML 오류 페이지나 빈 응답은 실패로 처리됩니다). 만료된 OAuth Access Token은 `refresh_token`으로 자동 갱신되며, `.env`에 새 권한(Scope)을 추가해 `status`의 `reauth_recommended`가 `true`이면 다시 로그인합니다.

---

## 2. 자주 쓰는 명령

아래 예시의 대문자 ID(`FOLDER_ID`, `MAIL_ID`, `USER_ID`, `DOC_ID`)는 실제 조회한 값으로 바꿔 씁니다.

### 구성원 · 메일 · 캘린더
```bash
PY=$(bash .claude/scripts/find_python.sh)
"$PY" .claude/skills/naver-works/scripts/naver_works.py me
"$PY" .claude/skills/naver-works/scripts/naver_works.py users --count 50
"$PY" .claude/skills/naver-works/scripts/naver_works.py mail-folders
"$PY" .claude/skills/naver-works/scripts/naver_works.py mails --folder-id FOLDER_ID --unread --count 20
"$PY" .claude/skills/naver-works/scripts/naver_works.py mail --mail-id MAIL_ID
"$PY" .claude/skills/naver-works/scripts/naver_works.py events --from 2026-12-29 --until 2027-01-05
```

### 경영지원 — 연차 · 부재일정 (Attendance API)
```bash
PY=$(bash .claude/scripts/find_python.sh)
"$PY" .claude/skills/naver-works/scripts/naver_works.py annual-leaves --user-id USER_ID --base-date 2026-12-29
"$PY" .claude/skills/naver-works/scripts/naver_works.py absences --from 2027-01-01 --to 2027-01-31
```

### 경영지원 — 전자결재 (Approval API)
*(공식 규격: 목록 조회 기간 최대 1개월, `count` 10~50, 기안은 회사 생성 서식만 지원하며 `title`·`documentFormId`·`documentBody` 필수)*
```bash
PY=$(bash .claude/scripts/find_python.sh)
"$PY" .claude/skills/naver-works/scripts/naver_works.py approvals --from 2026-12-01 --until 2026-12-31 --type pending
"$PY" .claude/skills/naver-works/scripts/naver_works.py approvals --admin --from 2026-12-01 --until 2026-12-31
"$PY" .claude/skills/naver-works/scripts/naver_works.py approval --doc-id DOC_ID
"$PY" .claude/skills/naver-works/scripts/naver_works.py approval-create --body-file draft.json
"$PY" .claude/skills/naver-works/scripts/naver_works.py approval-create --body-file draft.json --apply --confirm-hash CONFIRM_HASH
```

### 범용 API 호출 (JSON 기반 API 2.0 엔드포인트 — 멀티파트 파일 업로드 제외)
윈도우 Git Bash에서는 `/v1.0/...` 경로가 자동 변환되지 않도록 `MSYS_NO_PATHCONV=1`을 함께 붙입니다.
```bash
PY=$(bash .claude/scripts/find_python.sh)
MSYS_NO_PATHCONV=1 "$PY" .claude/skills/naver-works/scripts/naver_works.py api GET /v1.0/business-support/approval/categories
MSYS_NO_PATHCONV=1 "$PY" .claude/skills/naver-works/scripts/naver_works.py api POST /v1.0/example/path --body-file payload.json
MSYS_NO_PATHCONV=1 "$PY" .claude/skills/naver-works/scripts/naver_works.py api POST /v1.0/example/path --body-file payload.json --apply --confirm-hash CONFIRM_HASH
```

---

## 3. 안전 규칙 (필수)

1. **쓰기 작업 승인 게이트 (해시 일치 강제):** `approval-create`와 `POST/PUT/PATCH/DELETE` 요청은 먼저 `--apply` 없이 실행해 대상·본문·`confirm_hash`를 사용자에게 보여 주고, 사용자가 승인한 다음 턴에만 `--apply --confirm-hash <해시>`를 붙여 실행합니다. 승인 뒤 본문이 바뀌면 CLI가 전송을 거부합니다.
2. **비밀값 노출 금지:** `Client Secret`, `access_token`, `refresh_token`, `.key` 파일 내용, OAuth `code`가 담긴 리다이렉트 주소는 절대 대화창·로그·문서에 남기지 않습니다.
3. **권한 부족 오류(403/401) 시:** 요금제(경영지원 상품 활성화 여부)나 Developer Console의 Scope 설정을 먼저 확인하고, 권한이 안 열리는 항목은 `Aside` 브라우저 경로로 우회할지 사용자에게 묻습니다.
