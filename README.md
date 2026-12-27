# Spacebase Workspace (Do Better Workspace)

> 스페이스베이스 AX 프로그램 전용 AI 업무 워크스페이스
> 비개발자를 위한 Claude Code 작업 환경 (실제 파일 대입 · 검증 포함)
>
> Made by Do Better Things

---

## What is Do Better Workspace?

Claude Code와 Johnny Decimal 시스템을 결합한 **실전 PKM 워크스페이스**입니다.

**핵심 특징:**
- F&B 16년 + AI 활용 전문가의 **실제 운영 시스템** 기반
- 워크숍/교육용으로 정리된 **배포판 버전**
- 바로 clone해서 사용 가능한 **즉시 활용형** 구조
- **Skills 기반** — 자연어로 호출, 키워드 자동 트리거 (구 슬래시 커맨드 방식 대체)
- **Wiki 복리 시스템** — 지식이 쌓일수록 가치가 증가 (Karpathy LLM Wiki 아이디어)

## Quick Start

### 1. 저장소 내려받기
스페이스베이스 **비공개 GitHub 저장소**를 내 PC로 내려받습니다.
```bash
git clone https://github.com/Rhim80/spacebase-workspace.git
cd spacebase-workspace
```
(스페이스베이스 업무 파일이 쌓이므로 **공개 GitHub 저장소에 올리지 않습니다.** 처음 내려받기만 GitHub로 하고, 이후 동기화와 백업은 사내 맥미니 서버에 Corgi를 설치하면 자동으로 이어집니다.)

### 2. Claude Code에서 열기
Claude 데스크탑 앱의 Code 탭에서 이 `spacebase-workspace` 폴더를 엽니다.

### 3. 초기 설정

Claude에게:
```
워크스페이스 세팅해줘
```

`setup-workspace` 스킬이 대화형으로 다음을 진행합니다:

1. **프로필 작성** — CLAUDE.md의 "내 프로필" 섹션을 질문 7개로 채움
2. **Python 환경** — 엑셀·CSV(`pandas`·`openpyxl`·`xlrd`), 도면(`ezdxf`), API(`requests`), `pdf-to-md`용 `.venv` 생성 + 패키지 설치 (원할 때만)
3. **선택 도구 체크** — `git`, `node`, Aside, 네이버웍스(`works-mcp`·`naver-works`), 카카오톡 실행 상태 확인 및 안내
4. **저장 위치 확인** — git 원격(GitHub 등)이 공개(public)면 비공개로 바꿀 때까지 여기서 멈춤
5. **첫 Daily Note** — 오늘의 기록 시작

저장 위치 확인 말고는 건너뛸 수 있고, 이미 세팅된 항목은 자동 스킵됩니다.

### 4. 일상 루틴

명령어를 외울 필요 없이 한국어로 말하면 됩니다:

```
오늘 daily note 만들어줘       # 하루 기록 시작 (구글 캘린더 커넥터가 있으면 일정 포함)
할 일 추가해줘: 이메일 답장    # todo 스킬
새 프로젝트 시작               # do-better-drive로 목적→완료 7단계 진행
카톡 읽어줘                    # 본인 카톡 요약·검색 (Mac·윈도우 / 카톡 체크는 Mac 전용)
네이버웍스 연결해줘            # connect-tools로 공식 WORKS MCP 연결 (관리자 사전 등록 → 직원 Connect)
네이버웍스 API 연결해줘        # naver-works API 2.0 스킬 (연차·부재일정·전자결재)
주간 리뷰                      # weekly-synthesis로 한 주 종합
```

**실제 파일 대입 · 검증 실습 → [`00-system/scenarios/scenario-01_spacebase-real-file.md`](00-system/scenarios/scenario-01_spacebase-real-file.md)** — 노드웍스 참고 구조(약 82KB)를 10분 확인한 뒤, 스페이스베이스 실제 완료 파일 1건을 넣어 검증하고 내 스킬로 확정하는 순서.

**출발점 기준 문서 → [`00-system/01-templates/spacebase-demo/`](00-system/01-templates/spacebase-demo/)** — 견적·정산 검산 기준, 공정·도면 점검 기준, 주간보고·현장 정리 기준, 실제 파일 스킬 검증 기준 4종.

**첫 주 과제 → [`00-system/03-guides/첫-주-과제.md`](00-system/03-guides/첫-주-과제.md)** — 12/30(수)~1/6(수) 날짜별 체크, 실제 파일로 첫 스킬 만들기 5단계, 1/7(목) 2회차에 가져올 것.

**스킬·에이전트가 뭘 하는지 → [`00-system/03-guides/스킬-안내/index.html`](00-system/03-guides/스킬-안내/index.html)** — 브라우저로 여는 안내 페이지. 스킬·에이전트마다 한 장(무엇을 해 주는지, 부르는 말, 쓰는 장면, 조심할 것).

**사내 도구 연동 가이드 → [`00-system/03-guides/사내도구-연동-가이드.md`](00-system/03-guides/사내도구-연동-가이드.md)** — 카카오톡(`kakao-read`), 네이버웍스(WORKS MCP · `naver-works` API 2.0 스킬), 네이버 밴드, 시놀로지 NAS, AutoCAD·SketchUp·Higgsfield, 통장·볼타 연결 방법. (`connect-tools` 스킬로 바로 연결·검증 가능)

**보안이 걱정되면 → [`00-system/03-guides/보안-안내.md`](00-system/03-guides/보안-안내.md)** — 내 자료가 어디로 가는지, 비밀값은 어디에 두는지, 회사 자료는 무엇부터 넣는지.

**처음이라면 → [`00-system/03-guides/do-better-drive-사용법.md`](00-system/03-guides/do-better-drive-사용법.md)** — 프로젝트를 목적→완료까지 미는 7단계를, 클로드코드가 처음인 분 기준으로 예시와 함께 설명합니다.

추가 패키지가 필요한 Python 스킬을 쓸 때는 가상환경 활성화 (Mac·윈도우 Git Bash 공통):
```bash
source .claude/venv.sh
```

## Philosophy

1. **AI amplifies thinking**, not just writing
2. **File system = AI memory**
3. **Structure enables creativity**
4. **Iteration over perfection**
5. **Knowledge compounds** (via Wiki)

## Folder Structure

Johnny Decimal 시스템 기반.

```
spacebase-workspace/
├── .claude/
│   ├── agents/        # 전용 서브에이전트
│   └── skills/        # 프로젝트 스킬 (키워드 자동 트리거)
├── 00-inbox/          # 빠른 캡처 공간 (20개 미만 유지)
├── 00-system/         # 시스템 설정, 템플릿, 가이드
├── 10-projects/       # 활성 프로젝트 (시한부)
├── 20-operations/     # 지속적 운영 업무
├── 30-knowledge/
│   └── 00-wiki/       # 지식 위키 (복리 축적)
├── 40-personal/
│   ├── 41-daily/      # Daily Notes (월별)
│   ├── 42-weekly/     # Weekly Reviews
│   ├── 43-ideas/      # 아이디어
│   ├── 44-reflections/ # 회고/학습
│   └── 46-todos/      # active-todos.md
├── 50-resources/      # 참고 자료, 첨부
└── 90-archive/        # 완료/중단 항목
```

## Skills vs Slash Commands

이 워크스페이스는 **Skills 기반**입니다. 구 `/slash-command` 방식과 달리:

| Slash Command (구) | Skill (신) |
|---|---|
| `/daily-note` 수동 입력 | "오늘 노트 만들어줘" 자연어 호출 |
| 이름을 외워야 함 | 키워드로 자동 트리거 |
| 빠르지만 경직됨 | 유연하고 대화적 |

스킬 목록은 `.claude/skills/README.md` 참조.

## Wiki System

`30-knowledge/00-wiki/`는 **지식이 복리로 축적되는 위키**입니다.

- 주제에 대해 물으면 Claude가 여기부터 확인
- 새 소스(회의록, 영상, 기사)를 여기에 통합 (`wiki-ingest` 스킬)
- 주기적 헬스체크 (`wiki-lint` 스킬)

상세: `30-knowledge/00-wiki/SCHEMA.md`

위키는 같은 근거를 다시 넣지 않고, 같은 출처의 새 근거는 통합합니다. 출처·갱신일·기록 형식은 `30-knowledge/00-wiki/SCHEMA.md`, 읽기 전용 검사 명령은 `.claude/skills/wiki-lint/SKILL.md`를 따릅니다. 검사에는 Python 3.9 이상만 필요합니다. 의미와 사실값은 원문 대조로 따로 점검합니다.


## Credits

- [Claudesidian](https://github.com/heyitsnoah/claudesidian) by Noah Brier — PKM 아이디어 원형
- [Karpathy on LLM Wiki](https://x.com/karpathy) — Wiki 복리 구조 영감
- F&B 16년 + AI 실전 워크플로우

## License

MIT — 자유롭게 사용하고 수정하세요.

---

**Made by hovoo (이림)**
Do Better Things with Sense & AI
