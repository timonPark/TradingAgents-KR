# 실제 실행 확인과 수치 목표 측정

테스트는 외부 의존을 가짜(mock·fake)로 바꿔 돌리므로, 테스트가 통과해도 실제 응답 형식이나 인증·네트워크 동작은 확인되지 않습니다. 이 문서는 PR 전에 실제로 돌려 보는 규칙과, 수치 목표를 재는 절차를 정합니다. 공통 하네스(`timonPark/issue-harness`)의 FEAT "실제 확인" 과 "수치 목표는 바꾸기 전에 측정" 을 이 저장소에 맞춰 옮겼습니다 (#240).

## 실제 실행 확인

테스트에서 가짜로 바꾼 외부 의존이 있는 기능은 **PR 전에 실제 의존으로 끝까지 돌려** 결과가 맞는지 봅니다.

- 가짜로 본 결과로 대신할 수 없고, "확인 안 함" 으로 넘길 수 없습니다.
- 외부 의존이 없는 변경이면 `work_history/` "검증 결과" 에 "외부 의존 없음" 이라고 씁니다.
- 결과는 `work_history/` "검증 결과" 와 PR Evidence 에 남깁니다: 돌린 명령이나 입력(종목코드·분석일), 받은 값의 발췌, 원본과 대조한 내용, 걸린 시간.

이 저장소의 외부 의존:

| 의존 | 위치 | 자격증명 (`.env`) |
|---|---|---|
| Claude Code 헤드리스 (`claude -p`) | `tradingagents/llm_clients/claude_code_client.py` | 없음 (OAuth, Max 플랜) |
| pykrx · KRX 로그인 세션 | `tradingagents/dataflows/vendors/pykrx.py`, `krx_session.py` | `KRX_ID`, `KRX_PW` |
| DART 공시 | `tradingagents/dataflows/vendors/dart.py` | `DART_API_KEY` |
| 한국은행 ECOS | `tradingagents/dataflows/vendors/ecos.py` | `ECOS_API_KEY` |
| 네이버 뉴스 · 투자자 · API Hub | `tradingagents/dataflows/vendors/naver_*.py` | `NAVER_API_HUB_CLIENT_ID`, `NAVER_API_HUB_CLIENT_SECRET` |
| FinanceDataReader (종목 검색) | `tradingagents/dataflows/krx_symbol_search.py` | 없음 |

- `.env` 의 사용자 계정은 **읽기 조회에만** 씁니다. 계정 설정을 바꾸거나 무언가를 보내는 호출은 하지 않습니다.
- `claude` 호출은 Max 플랜 쿼터를 씁니다. 전체 분석 그래프보다 바뀐 노드나 프롬프트만 돌려 보는 좁은 확인을 우선합니다. `claude` 를 직접 돌릴 때는 CLAUDE.md §4.5 의 플래그를 씁니다.
- 자격증명이 없어 돌릴 수 없으면, 무엇이 없는지 사용자에게 알리고 PR 확인 때 실제 확인을 요청합니다.

## 수치 목표 측정

이슈의 완료 조건에 수치 목표(시간·크기·개수를 어떤 값으로 바꾸기)가 있으면, 바꾸기 전에 아래를 합니다. 수치 목표가 없으면 건너뜁니다.

1. **측정 상황을 정한다.** 사용자가 그 수치를 겪는 상황(언제, 어떤 데이터로)을 이슈에서 찾아 적는다. 다른 상황을 재면 잰 것이 아니다. 예: "분석 한 번에 몇 초" 를 재야 하는데 같은 프로세스의 두 번째 호출(캐시 적중)만 재는 경우.
2. **바꾸기 전 값**을 재고, 쓴 명령·방법과 함께 `work_history/` 에 적는다.
3. 작업이 끝나면 **같은 방법으로 후 값**을 재어 적는다. 두 값과 측정 방법(무엇을, 어떤 상황에서, 어떤 데이터로)을 PR Evidence 에 남긴다.

사용자만 잴 수 있으면(사용자의 기기·데이터) 전 값은 작업 전에 묻고, 후 값은 PR 확인 때 요청합니다. 그때까지 PR 의 후 값은 "PR 확인 때 사용자 측정" 으로 씁니다.
