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

- KRX 는 자동화 대량 조회를 이용약관 위반으로 보고 IP 를 1일 차단한다 (2026-12-19, 약 3분에 300회 호출 후). 차단되면 KRX 를 쓰는 모든 조회가 멈추고 `KrxBlockedError` 가 난다 (#285).

### 호출 예산이 있는 vendor 의 호출 수

호출 예산이 정해진 vendor(지금은 KRX, 에픽 #221 "KRX 호출 예산")를 부르는 기능은 호출 수를 **HTTP 요청 수**로 셉니다. 라이브러리 공개 함수 하나가 안에서 요청을 더 보낼 수 있기 때문입니다. pykrx `get_index_ohlcv_by_date` 는 기본값으로 지수 목록을 4회 더 조회해, "2회" 로 기록된 #226 지수 국면이 실제로는 6회였습니다 (#233). 예산이 없는 vendor(DART·ECOS·네이버)는 세지 않아도 됩니다.

- **실제 확인**: 실제로 돌릴 때 요청 수를 URL 별로 세어 `work_history/` "검증 결과" 에 남깁니다. 로그인 요청은 따로 적습니다.
- **호출 수 테스트**: 라이브러리 공개 함수가 아니라 HTTP 에 가까운 층을 모의해 셉니다. pykrx 는 `pykrx.website.krx.*` 함수와 KRX 웹 조회 클래스(`pykrx.website.krx.market.core` 의 클래스)의 `fetch` 입니다. 라이브러리 안의 캐시(pykrx `IndexTicker` 싱글턴 등)는 테스트에서 비웁니다. KRX 기능의 호출 수 테스트는 이 준비를 모은 `tests/conftest.py` 의 `krx_web` fixture 를 씁니다 (#353). 호출 수는 fixture 가 돌려준 모의 전체를 더해 세고, 목록에 없는 웹 조회 함수를 부르는 기능이면 테스트 파일에서 따로 모의하지 않고 fixture 목록에 더합니다.

요청 수를 세는 조각 (확인 스크립트 맨 앞, 조회 코드를 import 하기 전에 둡니다):

```python
import collections, requests

urls = collections.Counter()
_request = requests.Session.request
def _counting(self, method, url, *args, **kwargs):
    urls[url.split("?")[0]] += 1
    return _request(self, method, url, *args, **kwargs)
requests.Session.request = _counting
# ... 조회 실행 뒤
for url, count in urls.items():
    print(count, url)
```

- `.env` 의 사용자 계정은 **읽기 조회에만** 씁니다. 계정 설정을 바꾸거나 무언가를 보내는 호출은 하지 않습니다.
- `claude` 호출은 Max 플랜 쿼터를 씁니다. 전체 분석 그래프보다 바뀐 노드나 프롬프트만 돌려 보는 좁은 확인을 우선합니다. `claude` 를 직접 돌릴 때는 CLAUDE.md §4.5 의 플래그를 씁니다.
- 자격증명이 없어 돌릴 수 없으면, 무엇이 없는지 사용자에게 알리고 PR 확인 때 실제 확인을 요청합니다.

### 화면 확인

- 브라우저 자동화 도구(agent-browser, 브라우저 확장 등)와 그 밖에 사용자 화면에 무언가를 열 수 있는 도구는 **모드와 관계없이**(headless 라도) 사용자가 요청하거나 허락하기 전에는 실행하지 않습니다. 설정에 따라 headless 인 줄 알았던 실행이 창을 띄울 수 있습니다 (#276).
- 웹 화면 확인이 필요하면 서버를 띄우고, URL 과 볼 것을 알려 사용자에게 확인을 부탁합니다. API 로 확인할 수 있는 것(`curl` 등)은 직접 확인합니다.
- 허락받아 띄운 도구가 실패를 알리면, 다시 실행하기 전에 실제로 무엇이 떴는지(프로세스·창) 확인합니다.

## 수치 목표 측정

이슈의 완료 조건에 수치 목표(시간·크기·개수를 어떤 값으로 바꾸기)가 있으면, 바꾸기 전에 아래를 합니다. 수치 목표가 없으면 건너뜁니다.

1. **측정 상황을 정한다.** 사용자가 그 수치를 겪는 상황(언제, 어떤 데이터로)을 이슈에서 찾아 적는다. 다른 상황을 재면 잰 것이 아니다. 예: "분석 한 번에 몇 초" 를 재야 하는데 같은 프로세스의 두 번째 호출(캐시 적중)만 재는 경우.
2. **바꾸기 전 값**을 재고, 쓴 명령·방법과 함께 `work_history/` 에 적는다.
3. 작업이 끝나면 **같은 방법으로 후 값**을 재어 적는다. 두 값과 측정 방법(무엇을, 어떤 상황에서, 어떤 데이터로)을 PR Evidence 에 남긴다.

사용자만 잴 수 있으면(사용자의 기기·데이터) 전 값은 작업 전에 묻고, 후 값은 PR 확인 때 요청합니다. 그때까지 PR 의 후 값은 "PR 확인 때 사용자 측정" 으로 씁니다.
