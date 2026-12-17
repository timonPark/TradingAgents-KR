"""에이전트 레지스트리 — 에이전트마다 한 번만 적는 표 (#254).

한국어 표시명, 소속 팀(리포트 섹션 순서), 리포트 파일, state 경로를 여기서만
정한다. 리포트 트리(``reporting``), 등급 채점(``agent_ratings``·``backtest``),
진행 라벨(``graph.trading_graph``), CLI(``cli.display``·``cli.run``), 차트가
이 표에서 자기 값을 만든다.

i18n 경계 (ADR-0003): 키·노드 이름·파일명·state 경로는 영어, 표시명·섹션
제목은 한국어. 다른 모듈을 import 하지 않는다 (어디서 import 해도 순환이 없도록).

분석가 4명의 노드 이름과 리포트 state 키도 여기가 원천이다.
``graph.analyst_execution.ANALYST_NODE_SPECS`` 가 이 값을 가져다 쓴다 (반대로
여기서 그쪽을 import 하면 graph 패키지를 거쳐 순환이 생긴다). 감성 분석가의
키는 여기서 ``sentiment``, 분석가 선택·저장 설정에서는 ``social`` 이다 (기존
설정 호환). 둘은 노드 이름(``Sentiment Analyst``)으로 이어진다.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    key: str                      # 내부 키 (등급 채점·메모리에서 쓰는 이름)
    node: str                     # LangGraph 노드 이름
    name: str                     # 한국어 표시명
    file: str                     # 리포트 섹션 폴더 안의 파일명
    report_path: tuple[str, ...]  # 리포트에 쓰는 state 경로 (토론은 누적 history)
    live_path: tuple[str, ...]    # 진행 화면에 보이는 이번 호출의 출력 경로


@dataclass(frozen=True)
class Team:
    heading: str                  # 리포트 섹션 제목
    folder: str                   # 리포트 섹션 폴더
    agents: tuple[Agent, ...]


TEAMS: tuple[Team, ...] = (
    Team("I. 분석가 팀 보고서", "1_analysts", (
        Agent("market", "Market Analyst", "시장 분석가", "market.md",
              ("market_report",), ("market_report",)),
        Agent("sentiment", "Sentiment Analyst", "감성 분석가", "sentiment.md",
              ("sentiment_report",), ("sentiment_report",)),
        Agent("news", "News Analyst", "뉴스 분석가", "news.md",
              ("news_report",), ("news_report",)),
        Agent("fundamentals", "Fundamentals Analyst", "재무 분석가", "fundamentals.md",
              ("fundamentals_report",), ("fundamentals_report",)),
    )),
    Team("II. 리서치 팀 결정", "2_research", (
        Agent("bull", "Bull Researcher", "강세 리서처", "bull.md",
              ("investment_debate_state", "bull_history"),
              ("investment_debate_state", "current_response")),
        Agent("bear", "Bear Researcher", "약세 리서처", "bear.md",
              ("investment_debate_state", "bear_history"),
              ("investment_debate_state", "current_response")),
        Agent("research_manager", "Research Manager", "리서치 매니저", "manager.md",
              ("investment_plan",), ("investment_plan",)),
    )),
    Team("III. 트레이딩 팀 계획", "3_trading", (
        Agent("trader", "Trader", "트레이더", "trader.md",
              ("trader_investment_plan",), ("trader_investment_plan",)),
    )),
    Team("IV. 리스크 관리 팀 결정", "4_risk", (
        Agent("aggressive", "Aggressive Analyst", "공격적 분석가", "aggressive.md",
              ("risk_debate_state", "aggressive_history"),
              ("risk_debate_state", "current_aggressive_response")),
        Agent("conservative", "Conservative Analyst", "보수적 분석가", "conservative.md",
              ("risk_debate_state", "conservative_history"),
              ("risk_debate_state", "current_conservative_response")),
        Agent("neutral", "Neutral Analyst", "중립적 분석가", "neutral.md",
              ("risk_debate_state", "neutral_history"),
              ("risk_debate_state", "current_neutral_response")),
    )),
    Team("V. 포트폴리오 매니저 결정", "5_portfolio", (
        Agent("portfolio_manager", "Portfolio Manager", "포트폴리오 매니저", "decision.md",
              ("final_trade_decision",), ("final_trade_decision",)),
    )),
)

AGENTS: dict[str, Agent] = {agent.key: agent for team in TEAMS for agent in team.agents}
AGENTS_BY_NODE: dict[str, Agent] = {agent.node: agent for agent in AGENTS.values()}


def report_file(key: str) -> str:
    """리포트 트리 안에서 에이전트 섹션 파일의 상대 경로. 예: ``1_analysts/market.md``."""
    for team in TEAMS:
        for agent in team.agents:
            if agent.key == key:
                return f"{team.folder}/{agent.file}"
    raise KeyError(key)
