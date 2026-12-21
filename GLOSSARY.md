# GLOSSARY

TradingAgents-KR 포크 전용 도메인 용어집. 코드 식별자나 구현 세부가 아니라, 설계 대화에서 **의미가 서로 다른 개념**을 가리키는 용어들을 모읍니다.

---

## 티커 (Ticker) / 종목코드

한국거래소(KRX) 가 상장 종목에 부여하는 **대문자 영숫자 6자 식별자** (`^[0-9A-Z]{6}$`, 코드 상수 `KRX_TICKER_PATTERN`). 보통주/우선주/ETF/ETN 은 대부분 숫자 6자리이고, 신규 상장 종목은 영숫자 코드를 받는다 (#181).

- 숫자 예: `005930` (삼성전자), `000660` (SK하이닉스), `005935` (삼성전자우)
- 영숫자 예: `0126Z0` (삼성에피스홀딩스), `0088M0` (메쥬), `00680K` (우선주). 2026-11-08 기준 상장 2,876종목 중 98개.
- 소문자는 받지 않는다 (보고서 폴더명·같은 종목 중복 실행 막기에 쓰는 키가 대소문자로 갈리는 것을 막는다).
- 데이터 공급자별 동작: pykrx·네이버는 그대로 받고, DART 는 코드표에서 `corp_code` 로 바꿔 조회한다 (`vendors/dart.py::_dart_company`). 우선주(`00680K`, `005935`)는 DART 에 별도 회사가 없어 공시 조회는 수집 실패(`DATA_UNAVAILABLE`, #264)로, 재무제표는 "조회된 … 없습니다"로 표시된다.
- 상위 포크의 미국식 영문 티커(`AAPL`), 홍콩식(`0700.HK`), 상해식(`600519.SH`) 패턴은 이 포크에서 지원하지 않습니다.
- 심볼 정규화(`dataflows/symbols.py`) 의 Yahoo/HK/상해 변환 테이블은 삭제됩니다.

## 에이전트 분류 (Agent taxonomy)

TradingAgents 그래프의 노드는 다섯 종류로 나뉘고, 각 종류는 LLM 호출 비용/깊이가 다릅니다.

- **분석가 (Analyst)**: 재무·시세·뉴스·감성 네 종류. 데이터 수집과 1차 분석. 이 포크에서는 [[사전조회 패턴]] 으로 Python 이 데이터를 미리 조회해 프롬프트에 주입합니다 — LLM 이 툴을 호출하지 않습니다.
- **리서처 (Researcher)**: Bull / Bear 두 종류. 분석가 산출물을 모아 매수/매도 논거를 토론합니다.
- **디베이터 (Debator / Risk)**: Aggressive / Conservative / Neutral 세 종류. 리서처 산출물을 기반으로 리스크 관점에서 재토론.
- **매니저 (Manager)**: Research Manager (토론 종결), Portfolio Manager (포지션 결정).
- **트레이더 (Trader)**: 최종 거래 제안 생성.

## 추론 티어 (Thinking tier)

LLM 호출 깊이를 두 단계로 나눈 구분. 어댑터가 티어별로 다른 모델/effort 를 사용합니다.

- **깊은 추론 (Deep think)**: 리서처·디베이터·매니저·트레이더. 디폴트는 `sonnet` + `--effort high`.
- **빠른 추론 (Quick think)**: 분석가 (사전조회 데이터로 보고서 작성). 디폴트는 `haiku` + `--effort medium`.

## 사전조회 패턴 (Pre-fetch pattern)

이 포크의 핵심 설계 패턴. LLM 이 툴 콜로 데이터를 가져오는 전통적 흐름 대신, **분석가 노드 진입 전에 Python 이 필요한 모든 데이터를 미리 조회해 프롬프트에 주입**합니다.

- 대안이었던 "MCP 서버 브리지" 는 Claude Code 헤드리스의 subprocess 비용 때문에 포기했습니다 ([[ADR-0002]] 참조).
- 분석가당 LLM 호출이 **3~5회 → 1회** 로 감소합니다.
- 반대 급부: LLM 이 "어떤 지표를 뽑을지" 동적으로 선택하지 못합니다 — 고정 메뉴만 주어집니다.

## 수집 실패 문구 (Fetch failure text)

사전조회한 데이터 자리에 데이터 대신 들어가는 실패 표시. 분석가 프롬프트와 리포트 차트가 읽으며, "데이터가 없다" 와 구분됩니다. 판정은 `tradingagents/dataflows/failures.py::failure_reason` 한 곳에서 합니다 (#265).

- `[prefetch failed: …]` — 분석가 사전조회에서 예외가 남 (예: DART 키 없음)
- `DATA_UNAVAILABLE: …` — 라우터: vendor 가 응답하지 못함 (호출 실패, 선택 카테고리의 키 없음)
- `NO_DATA_AVAILABLE: …` — 라우터: vendor 가 답했지만 쓸 데이터가 없음 (잘못된 종목 등)
- `[KRX 수급 조회 실패: …]` — 투자자 수급의 KRX·네이버가 모두 실패
- 정상적으로 비어 있는 결과("최근 30일간 공시가 없습니다" 등)는 수집 실패가 **아닙니다**. 차트는 수집 실패면 그 사유를, 정말 관측값이 없을 때만 "데이터가 없어 그리지 못했습니다" 를 보여 줍니다.

## 헤드리스 LLM 어댑터 (Headless LLM adapter)

Claude Code CLI 를 subprocess 로 호출해 LangChain `BaseChatModel` 인터페이스로 포장한 어댑터. 외부 API SDK 를 통한 provider 추상화는 이 포크에서 전부 제거됩니다 ([[ADR-0001]] 참조).

- 입력: LangChain messages → `claude -p "..." --output-format json`
- 출력: JSON 파싱 → LangChain `AIMessage`
- 구조화 출력(`with_structured_output`): `--json-schema` 로 매핑
- 툴 바인딩(`bind_tools`): 지원하지 않음 (`NotImplementedError`). [[사전조회 패턴]] 으로 우회.

## 표준 출력 vs 내부 코드값 (Standard output vs internal code value)

i18n 경계를 정의하는 이원 구분.

- **표준 출력**: 사용자가 보는 모든 텍스트 — 에이전트 리포트 본문, CLI UI 메시지, 진행 메시지, 에러 메시지. **한국어** 로 생성/표기.
- **내부 코드값**: 코드가 파싱하거나 enum 으로 처리하는 상수 — 거래 결정(`BUY`/`SELL`/`HOLD`), CLI 플래그 이름, 환경변수 이름, 코드 식별자. **영어** 유지.
- 혼합 케이스: [[최종 결정 라벨]] (라벨·화면 값은 한국어, 내부 값은 영어 — ADR-0004).

## 최종 결정 라벨 (Final decision label)

리포트의 **기계 판독용 결정 라인**. 라벨과 화면 값은 한국어, 내부 값은 영어 (ADR-0004).

- `**등급**: BUY/SELL/HOLD` — `tradingagents/agents/rating.py` 가 파싱.
- `**최종 거래 제안**: BUY/SELL/HOLD` — `tradingagents/agents/schemas.py` 가 렌더링.
- 화면 표기: 매수/비중 확대/보유/비중 축소/매도 (`rating.py::display_rating`). 파서가 한국어 표기를 내부 값(`Buy`/`Overweight`/`Hold`/`Underweight`/`Sell`)으로 되돌리므로 백테스트·메모리 로그 등 다운스트림은 영어 값을 그대로 쓴다.

## Max 플랜 쿼터 (Max plan quota)

이 포크의 LLM 결제 모델. Anthropic Max/Pro 구독에 포함된 Claude Code 사용 쿼터로 추론을 수행합니다. 토큰 종량제 API 결제는 사용하지 않습니다.

- [[헤드리스 LLM 어댑터]] 의 세마포어(`TRADINGAGENTS_CLAUDE_CONCURRENCY`, 디폴트 2) 가 쿼터 소진 속도를 제어합니다.
- 429 응답 시 60초 대기 후 1회 재시도, 그 뒤 명확히 실패 전파.

## 하드 포크 (Hard fork)

`TauricResearch/TradingAgents` 상류 추적을 포기하는 포크 전략. provider 추상화·미사용 vendor 코드·관련 pyproject 의존성을 전면 삭제합니다. 상류의 신규 기능/버그 수정은 자동으로 받지 않습니다.

## 에이전트 레지스트리 (Agent registry)

에이전트 12명의 내부 키(`market`·`bull`·`aggressive` …), LangGraph 노드 이름(`Market Analyst` …), 한국어 표시명, 소속 팀(리포트 섹션 순서·폴더), 리포트 파일명, state 경로를 한 번만 적는 표 (`tradingagents/agent_registry.py`, #254). 리포트 트리·[[에이전트별 등급]]·백테스트·진행 라벨·CLI·차트가 여기서 값을 가져옵니다.

- **리포트 경로**(`report_path`): 리포트에 쓰는 state 값. 토론 에이전트는 누적 history(`bull_history` 등).
- **진행 본문 경로**(`live_path`): 진행 화면에 보이는 이번 호출의 출력. 토론 에이전트는 `current_response` 등.
- 감성 분석가의 키는 레지스트리에서 `sentiment`, 분석가 선택·저장 설정에서는 `social` 입니다 (기존 설정 호환).
- **분석가 출력 키**(`AnalystNodeSpec.output_keys`, #255): 분석가가 부모 상태로 내보내는 키 — 리포트 키(레지스트리)와 차트 원본 데이터 키(`ANALYST_NODE_SPECS` 의 `data_key`·`extra_data_keys`). 분석가 서브그래프의 output_schema 가 이것으로 만들어지므로, 분석가가 새 키를 돌려주면 여기에 올려야 최종 상태에 남습니다. 모두 `AgentState` 필드여야 하고, 분석가 반환값과 같아야 합니다 (테스트가 검사).

## 에이전트별 등급 (Agent ratings)

리포트에서 에이전트 **10개**(시장·뉴스·재무 분석가, 강세·약세 리서처, 리서치 매니저, 공격적·보수적·중립 분석가, 포트폴리오 매니저)가 각각 낸 5단계 [[최종 결정 라벨]] (#174). 감성 분석가와 트레이더의 글에는 5단계 등급이 없어 제외합니다. 리포트 트리의 섹션 파일(`1_analysts/market.md` 등, 경로는 [[에이전트 레지스트리]])에서 읽고 (`tradingagents/agent_ratings.py`), `GET /api/reports` 와 `GET /api/reports/{id}` 의 `agent_ratings` 로 줍니다 — 에이전트 이름(`market`, `news`, `fundamentals`, `bull`, `bear`, `research_manager`, `aggressive`, `conservative`, `neutral`, `portfolio_manager`) → 내부 등급 값.

- `**등급**`(리서치 매니저는 `**추천**` 도) 라벨만 읽습니다. `최종 거래 제안` 은 3단계(BUY/HOLD/SELL)로 뭉갠 값이라 읽지 않고, 글 속 "컨센서스 등급" 같은 문장도 읽지 않습니다.
- 읽지 못하거나 한 글에 서로 다른 값이 나오면 그 에이전트만 **비웁니다** (등급을 지어내지 않음).
- 같은 응답의 `trade_date` 는 **분석 기준일**(헤더 "분석일")이고, `stamp` 는 분석을 돌려 저장한 시각이라 다릅니다.

## 회사 개요 (Company overview)

보고서 맨 앞 섹션. 회사명·시장·대표이사·설립일과 DART 사업보고서 "사업의 개요" **원문 발췌**를 출처와 함께 보여줍니다. 모델이 쓴 글이 아니라 조회한 공시를 그대로 옮긴 것이라 지어낸 내용이 들어갈 수 없습니다 (`dart.get_business_overview` → `fundamentals_data["business"]` → `report_html.company_overview_html`).

- 재무 분석가에게도 같은 발췌를 근거 자료로 주입하고, 발췌에 없는 사업 내용은 학습 지식으로 채우지 못하게 지시합니다.
- 공시를 못 구하면 "회사 개요 없음 — 사유"로 표시합니다 (추정하지 않음).

## 소속 테마 (Company theme)

회사 개요 섹션의 "소속 테마" 블록 (#165). 투자자가 종목을 묶어 부르는 이름(예: 바이오 플랫폼)이며, 모델이 사업 개요 발췌에서 고르되 **각 테마마다 발췌에서 그대로 옮긴 근거 문장**을 함께 내야 합니다. 코드가 그 문장이 발췌에 실제로 있는지 검사해 확인되지 않는 테마는 버립니다 (최대 3개). 근거가 없으면 "확인되지 않음 — 사유"로 표시합니다 (`company_themes.extract_themes` → `fundamentals_data["themes"]`). 테마 이름은 모델이 붙인 것이고, 인용문만 원문임이 보증됩니다.

## 현재 핵심 이슈 (Key issues)

회사 개요 섹션의 "현재 핵심 이슈" 블록 (#166). 뉴스 분석가가 사전조회한 종목 뉴스 헤드라인(N1..)과 DART 최근 30일 공시 제목(D1..)에 번호를 붙여 모델에 주고, 이슈마다 **근거 번호와 그 제목에서 그대로 옮긴 인용구**를 내게 합니다. 코드가 번호의 실재와 인용구의 일치를 검사해 통과한 이슈(최대 3개)만 싣고, 출처의 제목·링크는 모델이 아니라 **조회한 데이터**에서 붙입니다. 이슈 제목·요약 문장은 모델이 쓰므로 기계 검증되지 않고, 출처와 대조해 읽는 용도입니다 (`company_issues.extract_issues` → `company_issues` 상태 키). 근거가 없으면 "확인되지 않음 — 사유".

## 시장 국면 (Market regime)

Market Analyst 사전조회는 종목 하나만 보므로, 시장 전체의 맥락을 모델 없이 계산해 프롬프트에 넣는 블록 (Task 17, 에픽 #221). 한 블록에 지수 국면, [[시장 폭]], [[업종 상대강도]] 를 담아 사전조회 끝에 "시장 국면" 절로 붙입니다 ([[사전조회 패턴]], `market_analyst._prefetch_market_regime`, #228). 종목 판단의 **맥락으로만** 쓰고, 시장 국면으로 등급을 강제로 바꾸는 규칙은 두지 않습니다.

- **지수 국면**: KOSPI·KOSDAQ 지수 일봉에서 종가, 20·60·200일 이동평균과 종가의 위치(위·아래, 거리 %), 최근 25거래일 [[분산일]] (`tradingagents/dataflows/market_regime.py`, #226). 이동평균을 낼 만큼 데이터가 없으면 "데이터 부족".
- **두 갈래 구분**: 백테스트의 국면별 적중률(#232)은 분석일 **KOSPI 종가가 200일선 위인지 아래인지** 로만 나눕니다 (`market_regime.trend_side`). 판정하지 못한 날은 따로 셉니다.
- 분석일 이후 데이터는 쓰지 않습니다 (Task 8, 백테스트 시점 격리).
- pykrx 지수·전종목·업종 조회는 KRX 로그인 세션 안에서만 동작합니다. 자격증명이 없거나 조회가 실패하면 그 항목만 "조회 실패"로 적고 분석은 계속합니다.
- **KRX 호출 예산**: 분석 1회에 블록 전체 **8회 이내** (지수 국면 2 + 시장 폭 2 + 업종 상대강도 4). 실제로는 7회 (업종 상대강도의 종목 일봉은 네이버, 2026-12-22 HTTP 요청 수로 확인). 날짜·종목·업종을 도는 반복 호출은 쓰지 않습니다 (2026-12-19 KRX IP 차단 뒤 결정).

## 분산일 (Distribution day)

지수 종가가 전일보다 **0.2% 이상 하락**하고 거래량이 **전일보다 늘어난** 날 (W. O'Neil 방식, `market_regime.DISTRIBUTION_DROP`). 기관 매도 물량이 나온 날로 읽고, 최근 **25거래일** 안에 여러 번 쌓이면 고점 위험 신호로 봅니다 (`DISTRIBUTION_WINDOW`).

- KOSPI·KOSDAQ 지수마다 따로 셉니다. 기간의 첫 행은 전일이 없어 판단하지 않습니다.
- O'Neil 의 소멸 규칙(그 뒤 지수가 일정 폭 오르면 지우는 것)은 적용하지 않습니다.

## 시장 폭 (Market breadth)

시장별(KOSPI·KOSDAQ) 분석일 하루의 **상승·하락·보합 종목 수**. 이 프로젝트에서는 이것만 뜻합니다 — 이동평균 위 종목 비율은 날짜마다 전종목을 조회해야 해서 범위에서 뺐습니다 (2026-12-19 결정, #227).

- 분석일 하루치 전종목 시세(`get_market_ohlcv_by_ticker`)의 `등락률` 로 셉니다. 시장마다 1회, 합계 2회 호출 (`market_regime.get_market_breadth`).
- 거래량이 0 인 종목(거래정지)은 세지 않습니다. 분석일이 휴일이면 직전 영업일 값을 씁니다.
- 조회가 실패하면 그 시장만 "조회 실패" 문구로 표시하고 분석은 계속합니다.

## 업종 상대강도 (Sector relative strength)

종목이 같은 업종 안에서 강한지 약한지: 종목과 그 종목이 속한 **KRX 업종 지수**의 **20·60거래일 수익률**과 그 차이(%p) (#233, `sector_strength.get_sector_relative_strength`).

- 종목의 시장(KOSPI/KOSDAQ)은 DART 기업정보로 정하고, 업종 분류 1회로 업종명을 얻어 그 시장의 업종 지수 목록(1회)에서 **이름이 같은** 지수(공백·가운뎃점 무시)를 찾아 그 지수 일봉(1회)을 조회합니다. 종목 일봉은 네이버로 가므로 KRX 호출은 3회입니다. 업종 지수별 구성종목 반복 조회는 쓰지 않습니다.
- 업종명과 이름이 맞는 업종 지수가 없으면 "매칭 업종 지수 없음"으로 적습니다 (2026-12-18 기준 KOSPI 종목 88%·KOSDAQ 100% 매칭, 기타금융·은행 등은 없음).
- 분석일 이후 일봉은 쓰지 않고, 거래정지로 종목 일봉이 빠진 날은 업종 지수에서도 빼고 비교합니다. 조회가 실패하면 "업종 상대강도 조회 실패"로 적고 분석은 계속합니다.
- 회사 개요의 업종 이름(`Business classification`)과 달리, 이 값은 수익률 비교입니다.
