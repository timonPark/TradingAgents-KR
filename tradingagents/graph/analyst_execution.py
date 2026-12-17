from collections.abc import Iterable
from dataclasses import dataclass

from tradingagents.agent_registry import AGENTS


@dataclass(frozen=True)
class AnalystNodeSpec:
    key: str
    agent_node: str
    report_key: str
    # 보고서 차트의 원본 데이터 키 (#144). 분석가 서브그래프는 output_schema 에 있는 키만
    # 부모 상태로 내보내므로, 여기에 이름을 올려야 최종 상태까지 남는다.
    data_key: str | None = None
    # 같은 이유로 최종 상태까지 내보낼 추가 키 (#166: 뉴스 분석가의 핵심 이슈)
    extra_data_keys: tuple[str, ...] = ()

    @property
    def output_keys(self) -> tuple[str, ...]:
        """분석가가 부모 상태로 내보내는 키 전부 (#255). 서브그래프 output_schema 가 이것으로 만들어진다."""
        data_keys = (self.data_key,) if self.data_key else ()
        return (self.report_key, *data_keys, *self.extra_data_keys)


@dataclass(frozen=True)
class AnalystExecutionPlan:
    specs: list[AnalystNodeSpec]


# Task 3 (#32): 모든 분석가가 사전조회 패턴으로 전환되어 ToolNode 바인딩이 완전
# 제거됨 (ADR-0002). spec 의 `tools` 필드도 함께 삭제.
ANALYST_NODE_SPECS: dict[str, AnalystNodeSpec] = {
    "market": AnalystNodeSpec(
        key="market",
        agent_node=AGENTS["market"].node,
        report_key=AGENTS["market"].report_path[0],
        data_key="market_data",
    ),
    "social": AnalystNodeSpec(
        # Saved configs select this analyst as "social". Pre-fetches its sources
        # (News + StockTwits + Reddit) before calling the model.
        key="social",
        agent_node=AGENTS["sentiment"].node,
        report_key=AGENTS["sentiment"].report_path[0],
    ),
    "news": AnalystNodeSpec(
        key="news",
        agent_node=AGENTS["news"].node,
        report_key=AGENTS["news"].report_path[0],
        data_key="macro_data",
        extra_data_keys=("company_issues",),
    ),
    "fundamentals": AnalystNodeSpec(
        key="fundamentals",
        agent_node=AGENTS["fundamentals"].node,
        report_key=AGENTS["fundamentals"].report_path[0],
        data_key="fundamentals_data",
    ),
}


def build_analyst_execution_plan(
    selected_analysts: Iterable[str],
) -> AnalystExecutionPlan:
    specs: list[AnalystNodeSpec] = []
    for analyst_key in selected_analysts:
        spec = ANALYST_NODE_SPECS.get(analyst_key)
        if spec is None:
            raise ValueError(f"unknown analyst key: {analyst_key}")
        specs.append(spec)

    if not specs:
        raise ValueError("at least one analyst must be selected")

    return AnalystExecutionPlan(specs=specs)
