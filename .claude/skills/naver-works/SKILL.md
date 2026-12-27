---
name: naver-works
description: 네이버웍스 API 2.0(OAuth 2.0 및 서비스 계정 JWT)을 직접 연결해 구성원·메일·캘린더·연차·부재일정·전자결재 문서를 조회하고, 승인된 결재 기안을 작성한다. "네이버웍스 API", "네이버웍스 연차", "부재 일정 조회", "네이버웍스 결재", "결재 문서 조회", "naver-works" 등을 언급하면 자동 실행.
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
- **의존성:** OAuth 2.0 기본 모드는 **파이썬 3 표준 라이브러리만 사용**하므로 `.venv`나 `pip install` 없이 바로 실행됩니다(서비스 계정 JWT 모드를 쓸 때만 `requirements-jwt.txt` 설치).

---

## 1. 최초 연결 (1회 설정)

### 1-1. Developer Console에서 앱 준비 (네이버웍스 관리자)
1. [NAVER WORKS Developer Console](https://developers.worksmobile.com/) → **API 2.0 → App 추가**
2. **OAuth Scopes**에서 필요한 범위 선택:
   - 기본 조회: `user.read`, `mail.read`, `calendar.read`
   - 경영지원(연차·부재·출퇴근): `businessSupport.attendance.read` (쓰기 필요 시 `businessSupport.attendance`)
   - 경영지원(전자결재): `businessSupport.approval.read` (기안 작성 필요 시 `businessSupport.approval`)
3. **Redirect URL**에 아래 주소 등록:
   ```
   http://127.0.0.1:8789/callback
   ```
4. 발급된 `Client ID`와 `Client Secret` 확인.
   *(서비스 계정 JWT 방식을 쓸 때만 Service Account 생성 및 `.key` 개인키 내려받기 — 단 메일·드라이브·할 일·노트 API는 JWT로 쓸 수 없고 OAuth 2.0 사용자 인증이 필요합니다.)*

### 1-2. `.env` 파일 만들기 (비밀값은 git에 절대 커밋 금지)
`.claude/skills/naver-works/scripts/.env.example`을 같은 폴더의 `.env`로 복사해 채웁니다. `.env`와 `*.key`는 `.gitignore`로 이미 차단되어 있습니다.
- 비밀값(`Client Secret`, 토큰, 개인키 내용)은 대화창에 붙여 넣지 말고 사용자가 `.env` 파일을 직접 열어 채우도록 안내합니다.

### 1-3. 로그인 · 상태 확인
아래 명령의 `python`은 윈도우·가상환경 기준입니다(Mac 기본 셸에서는 `python3`, 윈도우에 스텁이 걸리면 `py -3`).

```bash
python .claude/skills/naver-works/scripts/naver_works.py status
python .claude/skills/naver-works/scripts/naver_works.py login
```
- **`login` 실행 전 미리 알리기:** 브라우저가 열리면 **90초 안에** 네이버웍스 로그인과 2차 인증을 마쳐야 합니다(Claude Code 명령 제한 시간 안에 안전하게 끝나도록 기본 90초로 설정).
- 완료되면 토큰이 워크스페이스 밖 `~/.config/naver-works/tokens.json`에 자동 저장됩니다.
- **90초를 넘겼거나 로컬 포트(8789)가 막힌 경우 (수동 전환):**
  1. `python .claude/skills/naver-works/scripts/naver_works.py login --url-only` 실행 → 출력된 주소를 브라우저에서 열어 로그인
  2. 로그인 뒤 브라우저 주소창에 뜬 **리다이렉트 주소 전체**(`http://127.0.0.1:8789/callback?code=...`) 또는 `code` 값을 넘겨 토큰 발급(주소 전체를 넣어도 `code`만 자동 추출합니다):
     ```bash
     python .claude/skills/naver-works/scripts/naver_works.py login --code "<리다이렉트 주소 또는 코드>"
     ```
- **서비스 계정 JWT 모드(선택):**
  ```bash
  source .claude/venv.sh
  python -m pip install -r .claude/skills/naver-works/scripts/requirements-jwt.txt
  ```

### 1-4. 연결 검증 (1회 읽기)
```bash
python .claude/skills/naver-works/scripts/naver_works.py me
```
본인 계정 정보가 나오면 연결 완료입니다. 만료된 Access Token은 `refresh_token`으로 자동 갱신됩니다.

---

## 2. 자주 쓰는 명령

OAuth 2.0 기본 모드는 워크스페이스 루트에서 바로 `python .claude/skills/naver-works/scripts/naver_works.py ...`로 실행합니다(Mac 기본 셸은 `python3`).

### 구성원 · 메일 · 캘린더
```bash
python .claude/skills/naver-works/scripts/naver_works.py me
python .claude/skills/naver-works/scripts/naver_works.py users --count 50
python .claude/skills/naver-works/scripts/naver_works.py mail-folders
python .claude/skills/naver-works/scripts/naver_works.py mails --folder-id <폴더ID> --unread --count 20
python .claude/skills/naver-works/scripts/naver_works.py mail --mail-id <메일ID>
python .claude/skills/naver-works/scripts/naver_works.py events --from 2026-12-29 --until 2027-01-05
```

### 경영지원 — 연차 · 부재일정 (Attendance API)
```bash
# 본인 또는 특정 구성원 잔여 연차 조회
python .claude/skills/naver-works/scripts/naver_works.py annual-leaves --user-id <userId> --base-date 2026-12-29

# 결재 승인된 휴가 · 부재 일정 조회 (네이버 밴드 일정 반영 원재료)
python .claude/skills/naver-works/scripts/naver_works.py absences --from 2027-01-01 --to 2027-01-31
```

### 경영지원 — 전자결재 (Approval API)
```bash
# 내 결재 문서 목록 (type: pending | upcoming | approved | completed)
python .claude/skills/naver-works/scripts/naver_works.py approvals --from 2026-12-01 --until 2026-12-31 --type pending

# 관리자 전체 결재 문서 목록
python .claude/skills/naver-works/scripts/naver_works.py approvals --admin --from 2026-12-01 --until 2026-12-31

# 결재 문서 상세 조회
python .claude/skills/naver-works/scripts/naver_works.py approval --doc-id <approvalDocumentId>

# 결재 문서 기안 (기본 dry-run 미리보기 → 사용자 승인 후에만 --apply)
python .claude/skills/naver-works/scripts/naver_works.py approval-create --body-file <요청JSON파일>
python .claude/skills/naver-works/scripts/naver_works.py approval-create --body-file <요청JSON파일> --apply
```
*(주의: 네이버웍스 공식 사양상 결재 기안 API는 회사 생성 서식(`documentFormId`)만 지원합니다.)*

### 범용 API 호출 (공식 문서의 모든 API 2.0 엔드포인트)
```bash
# GET 조회
python .claude/skills/naver-works/scripts/naver_works.py api GET /v1.0/business-support/approval/categories

# POST/PATCH/DELETE (기본 dry-run → 승인 후 --apply)
python .claude/skills/naver-works/scripts/naver_works.py api POST /v1.0/... --body-file payload.json --apply
```

---

## 3. 안전 규칙 (필수)

1. **쓰기 작업 승인 게이트:** `approval-create`와 `POST/PUT/PATCH/DELETE` 요청은 먼저 `--apply` 없이 실행해 요청 대상과 본문을 사용자에게 보여 주고, 사용자가 승인한 다음 턴에만 `--apply`를 붙여 실행합니다.
2. **비밀값 노출 금지:** `Client Secret`, `access_token`, `refresh_token`, `.key` 파일 내용은 절대 출력하거나 문서에 적지 않습니다.
3. **권한 부족 오류(403/401) 시:** 요금제(경영지원 상품 활성화 여부)나 Developer Console의 Scope 설정을 먼저 확인하고, 권한이 안 열리는 항목은 `Aside` 브라우저 경로로 우회할지 사용자에게 묻습니다.
