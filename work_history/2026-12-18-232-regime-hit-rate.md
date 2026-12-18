# [#232] 시장 국면별 분석가·최종 등급 적중률

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/232
- PR: https://github.com/timonPark/TradingAgents-KR/pull/282
- 브랜치: feat/232-regime-hit-rate
- 작업 기간: 2026-12-18

## 수행한 변경

- `tradingagents/dataflows/market_regime.py`
  - `TREND_WINDOW = 200`, `trend_side(regime)` — #226 의 `IndexRegime` 이동평균으로 종가가 200일선 위(`above`)·아래(`below`)·판정 불가(`None`)
  - `trend_by_date(dates, name="KOSPI")` — 가장 늦은 분석일까지 지수 일봉을 한 번 받고, 날짜마다 `compute_index_regime` 으로 그 날까지의 행만 써서 판정. 조회 실패는 예외로 올림
- `tradingagents/backtest.py`
  - `RegimeScores`, `BacktestSummary.by_regime`·`regime_unknown`·`regime_error`
  - `summarize(..., regimes=None)` — `regimes(dates)` 를 주면 정산 항목을 국면별로 나눠 최종 등급(`_score_by_rating`)·분석가 등급(`score_agent_ratings`)을 다시 채점. 조회 실패는 요약에 사유로 표시하고 나머지는 그대로
  - 국면별 표 렌더(`_render_regimes`). 등급 줄은 `_render_scores` 로 분석가 표와 공유 (분석가 표 출력은 그대로)
- `cli/main.py` — `tradingagents backtest` 가 `summarize(result, regimes=trend_by_date)`
- 테스트: `tests/test_market_regime.py` 3개, `tests/test_backtest.py` 6개, `tests/test_cli_commands.py` 1개 추가. CLI 테스트의 가짜 `summarize` 가 키워드 인자를 받도록 (단언은 그대로)

## 설계 결정 변경 사항

- **국면 구분: 200일선 위/아래 2구간** — 이슈의 권장안 그대로.
- **지수는 KOSPI 하나** (구현 쪽 결정). 이슈는 "KOSPI·KOSDAQ 지수 국면" 이라 했지만, 알파의 기준(벤치마크)이 모든 종목에 KOSPI 200 ETF 라 같은 시장 기준으로 나누는 게 맞다고 봤다. 종목별 시장(KOSPI/KOSDAQ) 조회가 따로 필요 없어 단순하다. KOSDAQ 종목만 KOSDAQ 지수로 나누는 것은 필요해지면 다시.
- **최종 등급 칸에도 표본 부족 기준(n < 10, #225)** — 이슈 "표본 부족 표시 포함, #225 와 같은 기준".
- **`summarize` 는 기본으로 국면을 조회하지 않는다.** KRX 로그인 조회라 기존 호출처·테스트가 네트워크를 타지 않게, CLI 만 `regimes` 를 넘긴다.

## 검증 결과

- `.venv/bin/pytest` — 1450 통과
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트가 실패할 수 있는지: `trend_by_date` 가 날짜 대신 마지막 분석일로 판정하게 바꾸면 미래 데이터 테스트 실패, 국면 필터를 없애면 국면별 채점 테스트 실패 확인 후 되돌림
- 완료 조건 대조
  - 국면 구분이 #226 계산 재사용 — `trend_side` 는 `IndexRegime.moving_averages`, `trend_by_date` 는 `compute_index_regime` 을 쓴다
  - backtest 요약에 국면별 표(표본 부족 포함) — 아래 실제 실행
  - 분석일 이후 지수 데이터 미사용 테스트 — `test_each_date_is_judged_only_on_the_index_up_to_that_date`
- 실제 실행 (KRX 로그인, 2026-12-18)
  - 기존 sweep 로그(`~/.tradingagents/logs/backtest/20261207_150948`, 정산 1건)를 `summarize(..., regimes=trend_by_date)` — "200일선 아래: 정산 1건" 과 최종·분석가 등급 줄이 나옴
  - 실사용 메모리 로그(정산 331건)로도 실행 — 200일선 위 1건, 아래 330건 (비중 축소 n=273 적중 45%, 보유 n=55). 약 25초
  - 판정 확인: 2026-11-03~27 KOSPI 종가 5,649 → 4,916, 200일선 약 6,500 → 모두 아래가 맞다. 2024-01-05 는 위
  - 전체 CLI backtest(LLM 분석 포함)는 돌리지 않았다. 요약 단계만 실제 데이터로 확인

## 다음 작업 핸드오프

- 에픽 #220 의 마지막 하위 이슈. 머지되면 에픽 완료 조건을 확인하고 닫을 수 있다.
- 실사용 로그는 리포트와 짝이 없어(짝 없음 331건) 분석가 국면별 표는 sweep 로그에서만 나온다 (#225 와 같은 한계).

## 회고

- 제안: 없음
