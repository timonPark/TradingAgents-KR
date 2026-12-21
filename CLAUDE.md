# CLAUDE.md

TradingAgents-KR 포크를 위한 Claude Code 작업 지침서. 이 디렉터리에서 Claude Code 세션 시작 시 자동 로드됩니다.

## 프로젝트 요지

- TauricResearch/TradingAgents 의 한국 증시(KOSPI/KOSDAQ) 전용 **하드 포크**. upstream 추적 안 함.
- LLM 백엔드: Claude Code 헤드리스 **단일**. Anthropic/OpenAI/Gemini 등 외부 LLM API SDK 는 전부 제거 대상.
- 분석가 노드는 **"사전조회 + 프롬프트 주입"** 패턴 (LangGraph ToolNode/MCP 미사용).
- 설계 문서:
  - `code_artifact.md` — 12개 Task 실행 계획
  - `GLOSSARY.md` — 도메인 용어집
  - `docs/adr/` — 중대 결정 기록 (ADR)

## 작업 흐름

### 1. 이슈 등록 (상위 에픽 + 하위 이슈)

모든 작업은 GitHub 이슈로 등록합니다.

- **상위 에픽**: `code_artifact.md` 의 하나의 Task 와 1:1 대응. 예: "Task 1: Claude Code 헤드리스 LLM 어댑터 구현".
- **하위 이슈**: 에픽을 실행 가능한 단위로 쪼갠 서브태스크. 예:
  - `1a. ChatClaudeCodeHeadless BaseChatModel subprocess 래퍼`
  - `1b. 세마포어 + 타임아웃 + 재시도 정책`
  - `1c. with_structured_output / --json-schema 매핑`
  - `1d. 어댑터 유닛 테스트 (tests/test_claude_code_client.py)`
- 에픽 본문에 하위 이슈를 `- [ ] #NN` 체크리스트로 연결합니다.
- 라벨: `epic`, `task-N`, 영역 라벨(`llm`, `data`, `cli`, `docker`, `test`) 사용.
- 등록 절차: 요청 되짚기 → 하위 이슈는 세로로 자르고(혼자 검증되는 크기) 완료 조건은 작업 전에 실패할 수 있게 → 초안 점검·새 눈 검토 → 사용자 확인 후 발행. 단계·양식: [`docs/workflow/registration.md`](docs/workflow/registration.md).

### 2. 브랜치 → 커밋 → 푸시 → PR → 승인

- **이슈 1개당 브랜치 1개.** 브랜치 이름 규칙: `{type}/{issue-number}-{slug}`
  - type: `feat` (기능), `fix` (버그), `refactor` (리팩터), `test` (테스트만), `docs` (문서), `chore` (설정)
  - 예: `feat/42-claude-code-adapter`, `refactor/51-remove-provider-registry`
  - 종류마다 거칠 단계(feat 테스트 먼저, fix 수정 전 실패 출력 기록, refactor 시작 전 통과 수 기록 등): [`docs/workflow/branch-types.md`](docs/workflow/branch-types.md).
- **이슈마다 worktree.** `.claude/worktrees/{issue-number}-{slug}` 에 만들어 그 안에서만 작업하고 원래 폴더는 건드리지 않습니다. 그 안에서는 `tradingagents` 명령이 원래 폴더 코드를 돌리므로 `python -m cli.main` 으로 실행합니다. 절차: [`docs/workflow/worktree.md`](docs/workflow/worktree.md).
- **여러 이슈 동시 처리는 `open-issue`.** 여러 이슈를 동시에(멀티 에이전트로) 처리하라고 하면 이슈마다 `/open-issue <번호>` 로 새 세션에 넘기고, 메인 세션은 그 이슈를 직접 작업하지 않습니다. 서브에이전트(Agent 도구)는 한 이슈 안의 보조 작업(코드 리뷰, 새 눈 검토, 문서 비교 조사)에만 쓰고 이슈를 통째로 맡기지 않습니다. 절차: [`docs/workflow/parallel-issues.md`](docs/workflow/parallel-issues.md).
- **처리 시작.** 구현 전에 선행 이슈 확인 → 브레인스토밍 → 완료 조건별 검증 수단 점검 → 지난 기록 확인 → 계획과 과설계·부족·적당 판정을 하고 결과를 work_history 에 남깁니다. 절차: [`docs/workflow/issue-start.md`](docs/workflow/issue-start.md).
- 작업 완료 후 `commit → push → PR` 순서로 진행하고 **머지는 사용자 승인을 기다립니다.**
- 머지 전에 `gh pr checks <n> --watch` 로 CI 통과를, `gh pr view <n> --json mergeable` 로 `MERGEABLE` 을 확인합니다. main 브랜치 보호가 CI 통과 전 머지를 거부합니다 (#280). 머지는 `--squash`, 충돌은 rebase 가 아니라 `git merge origin/main` 으로 풀고 리뷰를 다시 요청합니다. 머지 뒤 worktree 와 작업 브랜치(로컬·원격)를 지웁니다.
- PR 본문: 첫 줄 `Closes #<하위 이슈>` 로 하위 이슈만 닫고 에픽은 `에픽 #N` 으로 참조만 합니다. 이어서 `## 변경`(첫 줄은 화면 변화, 없으면 "화면 변화 없음") · `## 근거`(실제로 돌린 명령과 결과) · `## 지금 머지하면 생기는 위험`(§4.8 판단 근거 포함) · `code_artifact.md` 와 달라진 지점. 여러 이슈를 묶은 PR 은 close·fix·resolve 계열 키워드를 본문 어디에도(백틱 안도) 쓰지 않습니다. 양식: [`docs/workflow/commit-pr.md`](docs/workflow/commit-pr.md).
- 웹 화면 확인용 리뷰 서버는 `scripts/review-server.sh start` / `stop` 으로만 켜고 끕니다 (프로세스를 이름·포트로 찾아 죽이지 않음). PR 을 보고할 때 화면이 바뀌었으면 무엇이 보이는지와 여는 URL 을, 아니면 "화면 변화 없음" 을 말합니다. PR 보고는 PR 마다 링크·핵심 한 문장·확인 필요로 시작합니다: [`docs/workflow/commit-pr.md`](docs/workflow/commit-pr.md) "PR 보고".
- **PR 을 올리면 멈추고 사용자 지시를 기다립니다.** 같은 브랜치를 더 다듬지도 다음 이슈를 시작하지도 않습니다. 승인은 그 말이 가리킨 일 하나에만 해당하고, 다음 이슈는 따로 지시를 받습니다. 멈추는 곳 목록: [`docs/workflow/progress-log.md`](docs/workflow/progress-log.md).
- 에픽의 마지막 하위 이슈 PR 이 머지되면 에픽 본문 체크리스트를 `- [x] #NN` 으로 갱신하고, 에픽 완료 조건을 하나씩 확인해 결과를 알립니다. 모두 채워졌으면 에픽을 닫고(`gh issue close`), 못 채운 조건이 있으면 열어 둡니다. 그 뒤, 또는 사용자가 `/structure` 를 부르면 구조 점검을 합니다: 코드 전체에서 깊게 만들 후보를 찾아 추천과 함께 보고하고, 코드는 고치지 않습니다. 고른 후보만 `refactor` 이슈로 등록합니다. 구조 점검에서 나온 에픽이면 점검 전에 그 점검 날짜를 알리고 지시를 기다립니다. 절차: [`docs/workflow/structure-review.md`](docs/workflow/structure-review.md).

### 3. 작업 이력 기록 (`work_history/`)

각 브랜치에서 작업 시작 시 `work_history/yyyy-mm-dd-{이슈식별제목}.md` 파일을 생성해 **작업과 함께 커밋**합니다.

- 파일명 규칙:
  - `yyyy-mm-dd`: 작업 시작일 (ISO 8601, 로컬 KST 기준)
  - `{이슈식별제목}`: `{이슈번호}-{브랜치slug}`
  - 예: `work_history/2026-11-02-42-claude-code-adapter.md`
- 파일 내용 구조:
  ```markdown
  # [#42] Claude Code 헤드리스 LLM 어댑터 구현

  - 이슈: https://github.com/<repo>/issues/42
  - PR: https://github.com/<repo>/pull/<n>
  - 브랜치: feat/42-claude-code-adapter
  - 작업 기간: 2026-11-02 ~ 2026-11-03

  ## 수행한 변경

  - `tradingagents/llm_clients/claude_code_client.py` 신규 (XXX줄), `factory.py` 수정 (claude-code 분기 추가)

  ## 설계 결정 변경 사항

  (code_artifact.md 와 달라진 지점이 있다면 이유 기술. 없으면 "없음".)

  ## 검증 결과

  - `pytest tests/test_claude_code_client.py`, `ruff check tradingagents` — 통과
  - 수동 smoke: `claude -p "..."` 응답 정상

  ## 다음 작업 핸드오프

  (연결된 다음 서브태스크나 발견한 후속 이슈)

  ## 회고

  (작업 환경 개선 제안 또는 "없음", 그리고 "제기하지 않음")

  ## 진행 이력 (`- 2026-11-02 10:05 계획 확정` 처럼 단계마다 끝에 더함, 양식: docs/workflow/progress-log.md)
  | 멈춤 시각 | 이유 | 다시 시작 시각 |
  |---|---|---|
  ```
- `work_history/` 는 `.gitignore` 대상이 **아님**. PR 과 함께 머지합니다.
- PR 을 올린 뒤 "회고" 절에 작업 환경(문서·규칙·검사·도구)을 되돌아본 제안을 씁니다. 제안만 하고 고치지 않습니다. PR 을 보고할 때 회고 제안을 보여 주고 이슈로 등록할지 묻습니다. 에이전트의 잘못된 행동은 `work_history/mistakes.md` 에 쌓고, 작업 규칙을 바꾸는 이슈는 관련 항목이 막히는지 채점합니다. 절차: [`docs/workflow/retrospective.md`](docs/workflow/retrospective.md).

### 4. 그 외 작업 규칙

#### 4.1 i18n 경계 (설계 결정)

- **표준 출력 = 한국어** — 사용자에게 노출되는 모든 텍스트 (리포트, CLI UI, 진행 메시지, 에러 메시지, work_history 내용, 커밋 메시지, PR 설명).
- **내부 코드값 = 영어** — enum, 파싱 상수 (`BUY`/`SELL`/`HOLD`), CLI 플래그 이름, 환경변수 이름, 함수/변수/파일명 등 코드 식별자.
- 혼합 케이스: 등급 값은 내부에서 영어(`Buy`/`Underweight` …), 화면에는 한국어(`매수`/`비중 축소` …)로 표기. 파서가 두 표기를 모두 읽는다 (ADR-0004).
- 코드 주석은 영어 또는 한국어 모두 허용. 한국어가 더 명확하면 한국어 우선.

#### 4.2 커밋 규칙

- **한 커밋 = 한 논리적 변경**. 리뷰 가능한 단위로 쪼갭니다.
- 커밋 메시지는 한국어. 첫 줄 요약(50자 이내), 본문은 세 부분: 변경(코드를 안 읽어도 아는 말로, 화면 변화 없으면 "화면 변화 없음") · 근거(실제로 돌린 명령과 결과, 안 한 것은 "확인 안 함") · 지금 머지하면 생기는 위험(없으면 "없음" 과 이유). 기록 파일만 바꾸는 커밋은 제목만. 예시: [`docs/workflow/commit-pr.md`](docs/workflow/commit-pr.md).
- `--no-verify`, `--no-gpg-sign`, `--amend` **금지** (사용자가 명시 요청한 경우 제외).
- pre-commit 훅 실패 시 **원인을 수정하고 새 커밋**을 추가 — 훅 우회 시도 금지.
- `.env`, 자격증명 파일, 대용량 바이너리 커밋 금지. `git add .` / `git add -A` 피하고 파일을 명시적으로 지정.

#### 4.3 코드 품질 체크

- 커밋 전: `ruff check tradingagents cli tests` 통과.
- 변경한 영역 관련 테스트 통과: `pytest tests/test_<관련>.py`. PR 전에는 `ruff` 와 전체 `pytest tests` 를 돌립니다.
- 결과는 이번에 돌린 것만 말하고 기록의 결과는 "기록에 따르면 (날짜)" 로 구분합니다. skipped·deselected 는 통과가 아니므로 개수와 이유를 적고, 이름을 바꾸거나 지웠으면 문서에서 옛 이름을 grep 합니다. 절차: [`docs/workflow/result-report.md`](docs/workflow/result-report.md).
- 에이전트 셸은 가상환경이 켜지지 않아 위 명령이 "command not found" 로 실패합니다. `.venv/bin/` 접두사를 붙여 실행합니다: `.venv/bin/ruff check tradingagents cli tests`, `.venv/bin/pytest tests/test_<관련>.py`. worktree 안에서는 `../../../.venv/bin/` 입니다.
- 어댑터/vendor 신규 작성 시: 해당 유닛 테스트도 **같은 PR 에 포함** (Task 11 의 DoD 규칙).
- 코드 리뷰 지적은 세 조건(사실이다 · 이슈 범위 안 · 문서에 맞는다)을 모두 확인한 것만 반영하고, 반영하며 더한 테스트는 실제로 실패할 수 있는지 확인한다. 절차와 기록 표: [`docs/workflow/code-review.md`](docs/workflow/code-review.md).
- 외부 의존(`claude`, pykrx·KRX, DART, ECOS, 네이버, FinanceDataReader)이 있는 기능은 PR 전에 실제로 돌려 결과를 확인한다 (가짜로 본 결과로 대신 불가). 수치 목표는 같은 방법으로 잰 전·후 값을 남긴다. 브라우저 등 화면에 무언가를 여는 도구는 허락 없이 실행하지 않고, 웹 화면은 서버와 URL 을 알려 사용자에게 확인을 부탁한다. 절차: [`docs/workflow/real-check.md`](docs/workflow/real-check.md).

#### 4.4 설계 문서 유지

- 도메인 용어가 새로 등장하거나 재정의되면 **즉시** `GLOSSARY.md` 업데이트 (해당 PR 에 포함).
- 되돌리기 어려운 결정이 추가로 발생하면 `docs/adr/NNNN-<slug>.md` 신규 작성.
- `code_artifact.md` 는 "계획" 문서입니다. 실행 중 바뀐 결정은:
  1. `work_history/` 에 기록 (즉시)
  2. 해당 PR 머지 시점에 `code_artifact.md` 본문에도 반영 (**계획과 실제의 간극 방지**)
- **`CLAUDE.md` 분량**: `CLAUDE.md`, 이 파일이 `@` 로 가져오는 모든 파일(중첩 포함), `paths` 가 없는 `.claude/rules/` 파일을 합쳐 200줄 이하로 둡니다 (적을수록 좋음). 더하면 넘을 때는 자세한 내용을 링크하는 문서(`docs/workflow/` 등)나 `paths` 가 있는 `.claude/rules/` 파일로 옮기고, 여기에는 요약과 링크만 둡니다.

#### 4.5 Claude Code 어댑터 운영 (자기참조 주의)

이 프로젝트의 LLM 어댑터는 다음 플래그로 Claude Code 를 호출합니다:
```
claude -p "<프롬프트>" \
  --output-format json \
  --no-session-persistence \
  --permission-mode plan \
  --disable-slash-commands \
  --exclude-dynamic-system-prompt-sections
```
로컬 수동 디버깅 시 같은 플래그를 쓰면 **이 CLAUDE.md 가 결과를 오염시키지 않습니다** (자동 발견 차단). 어댑터 동작을 재현/디버깅 할 때 활용하세요.

#### 4.6 금지 사항

- `main` 브랜치 직접 커밋/푸시 **금지**. 모든 변경은 PR 경유.
- 강제 푸시(`git push --force`), `git reset --hard origin/*`, 사용자 승인 없는 PR 머지 **금지**.
- 상류 추적 재개(`git remote add upstream TauricResearch/TradingAgents`) **금지** (하드 포크 결정).
- Anthropic/OpenAI/Gemini 등 **외부 LLM API 키 `.env` 추가 금지** (Max 플랜 쿼터 사용).
- `tradingagents/llm_clients/` 아래에 **새 LLM provider 추가 금지** (하드 포크 결정, ADR-0001).
- `tradingagents/agents/analysts/turn.py` 의 LangGraph ToolNode 바인딩 **복원 금지** (ADR-0002, 사전조회 패턴 유지).
- Claude Code `--bare` 모드로 어댑터 운영 변경 **금지** — OAuth 접근이 끊어져 Max 플랜 쿼터 활용이 불가능해집니다. 디버깅용 escape hatch (`TRADINGAGENTS_CLAUDE_BARE=1`) 는 API 키가 명시 설정된 경우에만 사용.

#### 4.7 작업 태도 원칙 (Karpathy 지침 기반)

LLM 코딩의 흔한 실수(조용한 가정, 과설계, 무관한 수정, 모호한 완료 기준)를 줄이기 위한 원칙입니다. 속도보다 신중함 쪽으로 치우친 지침이므로, 오타 수정 같은 사소한 작업은 판단해서 가볍게 적용하세요.

**① 코딩 전에 생각하기**

- 계획이나 착수를 말할 때 답 첫 줄에 `목적:` (사용자가 왜 시키는지 한 줄)과 `방식:` (이 프로젝트에서 그 일을 하는 방식과 확인한 파일·스킬)을 씁니다. 계획이 목적을 이루는지 보고, 규칙이 목적을 막으면 목적을 앞세우고 그 사실을 말합니다.
- 가정을 명시합니다. 불확실하면 추측하지 말고 **먼저 확인**합니다 (문서·이슈·내린 결정이 답하나, 도구로 확인할 수 있나, 구현 세부인가). 답에 따라 **만드는 것이 달라질 때만 묻고**, 구현 세부(비교 규칙·데이터 모양·한도 등)는 정한 뒤 정한 것·이유·버린 대안을 짧게 알립니다. 절차: [`docs/workflow/asking.md`](docs/workflow/asking.md).
- 묻는 것은 **사용자만 정할 것**으로 한정합니다: 비용(Max 쿼터, 외부 vendor 호출 수), 요구보다 범위를 좁히는 결정(시장·종목·기간), 사용자가 보는 화면과 문구, 되돌리기 어려운 결정(ADR 대상), 사용자 계정·키로 무언가를 바꾸거나 보내는 실제 행동(정해진 절차의 푸시·PR, 읽기 조회 제외).
- 해석이 여러 개면 조용히 하나를 고르지 말고 제시합니다. 등록·구조 점검뿐 아니라 **모든 질문**에서 추천과 한 줄 이유를 먼저 쓰고, 선택지만 늘어놓아 고르는 일을 통째로 넘기지 않습니다.
- 이슈 범위나 `code_artifact.md` 계획이 모호하거나 서로 어긋나 보이면 구현 전에 멈추고 확인합니다 (구현 후 수정보다 싸다).
- 더 단순한 방법이 있으면 말하고, 필요하면 반박합니다.

**② 단순함 우선**

- 이슈가 요구한 것만 구현합니다. 요청하지 않은 기능·설정·"유연성"을 넣지 않습니다.
- 한 곳에서만 쓰는 코드에 추상화를 만들지 않습니다.
- 일어날 수 없는 상황의 에러 처리를 넣지 않습니다. (외부 경계 — `claude` subprocess, 데이터 vendor 응답 — 는 실제로 실패하므로 예외)
- 200줄이 50줄로 줄면 다시 씁니다.

**③ 외과적 변경**

- 인접 코드·주석·포맷을 "개선"하지 않고, 기존 스타일을 따릅니다.
- 내 변경으로 안 쓰이게 된 import/변수/함수만 지웁니다. 원래부터 있던 dead code 는 지우지 말고 PR 설명이나 `work_history/` 핸드오프에 언급만 합니다.
- 변경된 모든 줄은 해당 이슈에서 직접 추적 가능해야 합니다. 범위 밖 발견은 **새 이슈 후보**로 기록합니다 (§1, §2 의 "이슈 1개 = 브랜치 1개" 와 같은 맥락).
- 단, 외부 LLM SDK 제거처럼 이슈가 **명시적으로 삭제를 요구한 경우**는 이 원칙의 대상이 아닙니다.

**④ 목표 기반 실행**

- 작업을 검증 가능한 목표로 바꿉니다: "버그 수정" → "재현 테스트 작성 후 통과", "리팩터" → "전후 테스트 통과 확인".
- 여러 단계 작업은 `1. [단계] → 검증: [확인 방법]` 형태로 짧게 계획을 세우고 진행합니다.
- 검증 수단은 §4.3 (`ruff`, `pytest`) 을 따르고, 결과를 PR 설명과 `work_history/` "검증 결과" 에 그대로 기록합니다.
- 결과 보고의 "했다" 는 주장마다 근거(돌린 명령과 출력 요약, 또는 읽어 확인한 파일·값)를 붙이고, 근거가 없으면 "확인 안 함" 으로 씁니다. 절차: [`docs/workflow/result-report.md`](docs/workflow/result-report.md) "주장마다 근거".

#### 4.8 위험 영역 인지

변경의 위험도는 줄 수가 아니라 ① 파급 범위(이게 깨지면 영향받는 범위), ② 변경 주기(자주 바뀌는 코드인지 오래 안정적이던 핵심 코드인지), ③ 민감도(LLM 어댑터 호출 경로, 자격증명/API 키 처리, 데이터 vendor 연동처럼 민감한 영역인지)로 가늠합니다. 이 중 해당하는 개수로 PR에 라벨을 붙입니다 — 1개 `risk:low`, 2개 `risk:medium`, 3개 `risk:high`. 그 판단 근거는 PR 설명이나 `work_history/`에 남깁니다. 이 항목은 참고용 인지 기준이며, 작업이나 머지를 강제로 막지 않습니다.

## 참조 문서

- `code_artifact.md` — 12개 Task 실행 계획 (요구사항·범위·대상 파일)
- `GLOSSARY.md` — 도메인 용어집 (종목코드, 사전조회 패턴, i18n 경계 등)
- `docs/adr/` — 중대 결정 기록 (ADR)
- `docs/workflow/` — 작업 절차 상세 (공통 하네스에서 이식, Task 19)
- `README.md` — 사용자 대상 소개 (Task 완료 후 한국어화 예정)
- `work_history/` — 브랜치별 작업 이력 (per-issue 기록)
