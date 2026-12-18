"""The report as one self-contained HTML page (#1419).

The page reads well in a browser, on a phone and in print. It loads nothing and
runs nothing: styles are inline, there is no script, and a Content-Security-Policy
forbids any fetch. Report text is rendered as CommonMark with raw HTML and images
off, so nothing a model wrote can inject markup or load a remote asset.
"""

import json
import re
from datetime import datetime
from html import escape
from importlib.resources import files

from markdown_it import MarkdownIt

from tradingagents.agent_registry import report_file
from tradingagents.agents.rating import display_rating, rating_direction, run_rating
from tradingagents.charts import (
    build_financial_charts,
    build_macro_charts,
    build_market_charts,
    build_price_levels,
    build_verdict_flow,
    render_charts_html,
    verdict_flow_chart,
)
from tradingagents.report_checks import WARNING_HEADING, WARNING_NOTE
from tradingagents.reporting import analyst_names

# Rating direction (rating_direction) → tone, so the page can show which way the call leans.
_DIRECTION_TONE = {1: "up", 0: "level", -1: "down"}

# The Tauric Research logo as published (tauric.ai/brand/tauric-logo.svg), drawn
# in the page so it loads nothing.
_LOGO = files("tradingagents").joinpath("assets/tauric-logo.svg").read_text(encoding="utf-8").strip()
_COMPANY = "https://tauric.ai"
_ORG = "https://github.com/TauricResearch"
_PROJECT = f"{_ORG}/TradingAgents"

_CSS = """
:root {
  --paper: #fbfbfa; --ink: #1c2126; --muted: #5d6670; --rule: #e2e5e8; --wash: #f2f4f5;
  --accent: #087a59; --up: #087a59; --down: #b4372f; --level: #5d6670; --edge: #d3d8dc; --mark: #878f97;
  --serif: Charter, "Bitstream Charter", "Sitka Text", Cambria, Georgia, serif;
  --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #131a1f; --ink: #e4e8eb; --muted: #9aa6af; --rule: #263239; --wash: #1a242a;
    --accent: #14c290; --up: #14c290; --down: #ef6f63; --level: #9aa6af; --edge: #3d4c55; --mark: #66737c;
  }
}
@media (prefers-color-scheme: dark) {
  .masthead .logo [stroke="#363636"] { stroke: var(--muted); }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--paper); color: var(--ink);
  font: 17px/1.62 var(--serif); font-kerning: normal;
}
.page { max-width: 46rem; margin: 0 auto; padding: 3.5rem 1.5rem 6rem; }
main h2, main h3 { scroll-margin-top: 1rem; }
a { color: var(--accent); text-underline-offset: 0.15em; }
h1, h2, h3, h4 { text-wrap: balance; }
a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.masthead { padding-bottom: 1.75rem; border-bottom: 1px solid var(--rule); }
/* The logo leads at the top left, where readers look for it, 24px tall (the usual
   on-screen floor for a wordmark) with at least its height clear below. */
.masthead .logo { display: block; width: fit-content; margin: 0 0 2.25rem; }
.masthead .logo svg { display: block; height: 1.5rem; width: auto; }
.masthead h1 {
  margin: 0; font: 600 2.6rem/1.1 var(--sans); letter-spacing: -0.02em;
  display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.2em 0.5em;
}
.masthead .rating { font-weight: 500; }
.rating.up { color: var(--up); } .rating.down { color: var(--down); } .rating.level { color: var(--level); }
.rating.review { color: var(--muted); font-style: italic; }
.masthead .date { margin: 0.55rem 0 1.5rem; font: 1rem/1.4 var(--sans); color: var(--muted); }
.run { margin: 0; display: grid; grid-template-columns: max-content 1fr; gap: 0.45rem 1.25rem;
  font: 0.85rem/1.5 var(--sans); }
.run > div { display: contents; }
.run dt { color: var(--muted); }
.run dd { margin: 0; overflow-wrap: anywhere; }
.run .note dd { color: var(--down); }
.field { display: inline-block; margin: 0 0.15rem 0.15rem 0; padding: 0 0.4rem; border: 1px solid var(--edge);
  border-radius: 4px; background: var(--wash); font: 0.8rem/1.6 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.run .group { display: inline-block; margin-right: 0.9rem; white-space: nowrap; }
.run .group > .name { color: var(--muted); margin-right: 0.3rem; }
.run .then { color: var(--muted); margin: 0 0.2rem; }

/* The sections: listed under the header on narrow screens. On wide ones, a
   quiet rail centred on the left edge (numerals for the sections, short bars
   for their agents) that opens into the full list when pointed at or focused. */
.contents { margin: 2.25rem 0 0; font: 0.9rem/1.45 var(--sans); }
.contents ul { margin: 0; padding: 0; list-style: none; }
.contents > ul > li { margin: 0 0 0.75rem; }
.contents ul ul { margin-top: 0.2rem; padding-left: 1.6rem; font-size: 0.85rem; }
.contents ul ul li { margin: 0.1rem 0; }
.contents a { display: flex; align-items: center; gap: 0.6rem; color: var(--muted); text-decoration: none; }
.contents > ul > li > a { color: var(--ink); }
.contents .num { min-width: 1.6rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.contents .bar { display: none; }
.contents a:hover .label, .contents a:focus-visible .label { color: var(--accent); text-decoration: underline; }
.to-top { position: fixed; right: 1rem; bottom: calc(1rem + env(safe-area-inset-bottom));
  padding: 0.25rem 0.6rem; border: 1px solid var(--edge); border-radius: 4px; background: var(--paper);
  color: var(--muted); font: 0.8rem/1.4 var(--sans); text-decoration: none; }

@media (min-width: 60rem) {
  .contents { position: fixed; left: 1rem; top: 50%; transform: translateY(-50%); z-index: 1;
    max-height: 86vh; overflow-y: auto; overscroll-behavior: contain; margin: 0;
    padding: 0.7rem 0.9rem; border: 1px solid transparent; border-radius: 6px;
    transition: background-color 0.15s, border-color 0.15s, box-shadow 0.15s; }
  .contents > ul > li { margin: 0 0 0.35rem; }
  .contents ul ul { margin-top: 0; padding-left: 0; }
  .contents ul ul li { margin: 0; }
  /* Marks reach 3:1 contrast and rows 24px, the WCAG 2.2 floors for a control's
     visual cue and its pointer target. */
  .contents a { min-height: 1.5rem; }
  .contents .num { min-width: 1.4rem; }
  .contents .bar { display: block; flex: none; width: 1.25rem; height: 2px; margin-left: 0.2rem;
    border-radius: 1px; background: var(--mark); }
  .contents .label { max-width: 0; opacity: 0; overflow: hidden; white-space: nowrap;
    transition: opacity 0.15s, max-width 0.2s; }
  .contents:hover, .contents:focus-within { background: var(--paper); border-color: var(--rule);
    box-shadow: 0 6px 24px rgb(0 0 0 / 0.08); }
  .contents:hover .label, .contents:focus-within .label { max-width: 18rem; opacity: 1; }
  .contents a:hover .bar, .contents a:focus-visible .bar { background: var(--accent); }
  .to-top { display: none; }
}
@media (prefers-reduced-motion: reduce) {
  .contents, .contents .label { transition: none; }
}

/* The maker's credit: one quiet line at the foot. */
.credit { margin-top: 4.5rem; padding-top: 1.25rem; border-top: 1px solid var(--rule);
  color: var(--muted); font: 0.8rem/1.4 var(--sans); }
.credit a { color: inherit; text-decoration: none; }
.credit a.brand { color: var(--accent); }
.credit a:hover, .credit a:focus-visible { text-decoration: underline; }

/* Three levels of separation: the five groups, the agents within a group, and
   breaks an agent draws inside its own text. */
main h2 {
  margin: 4.5rem 0 0.25rem; padding-top: 1.5rem; border-top: 2px solid var(--ink);
  font: 600 1.45rem/1.3 var(--sans); letter-spacing: -0.01em;
}
main section:first-child h2 { margin-top: 3rem; }
main h3 { margin: 2.75rem 0 0.75rem; padding-top: 1.1rem; border-top: 1px solid var(--rule);
  font: 600 1.15rem/1.35 var(--sans); color: var(--accent); }
main h2 + h3 { margin-top: 1.25rem; padding-top: 0; border-top: 0; }
main h4, main h5, main h6 { margin: 1.75rem 0 0.5rem; font: 600 1rem/1.4 var(--sans); }
main h5, main h6 { color: var(--muted); }
main p, main ul, main ol { margin: 0 0 1rem; }
main li { margin: 0.25rem 0; }
main strong { font-weight: 650; }
main blockquote { margin: 1.25rem 0; padding: 0.1rem 0 0.1rem 1rem; border-left: 3px solid var(--rule);
  color: var(--muted); }
main code { font: 0.88em/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  background: var(--wash); padding: 0.1em 0.3em; border-radius: 3px; }
main pre { background: var(--wash); padding: 0.9rem 1rem; border-radius: 4px; overflow-x: auto; }
main pre code { background: none; padding: 0; }
main hr { width: 3rem; margin: 2rem auto; border: 0; border-top: 1px solid var(--rule); }

.table { overflow-x: auto; margin: 0 0 1.25rem; }
table { border-collapse: collapse; width: 100%; font: 0.86rem/1.45 var(--sans);
  font-variant-numeric: tabular-nums; }
th, td { padding: 0.45rem 0.7rem; text-align: left; vertical-align: top; border-bottom: 1px solid var(--rule); }
th { font-weight: 600; border-bottom-color: var(--muted); }
tbody tr:last-child td { border-bottom: 0; }

@media (max-width: 34rem) {
  body { font-size: 16px; }
  .page { padding: 2rem 1rem 3rem; }
  .masthead h1 { font-size: 2rem; }
  .masthead .logo svg { height: 1.25rem; }
  .run { grid-template-columns: 1fr; gap: 0 0; }
  .run dd { margin-bottom: 0.45rem; }
  .run .group { white-space: normal; }
}

/* 차트 (#144) — 정적 인라인 SVG. 색은 페이지 변수를 따른다. 선은 색 외에 모양도 달라
   (실선·긴 점선·짧은 점선) 색만으로 구분하지 않는다. */
.viz-group h4 { margin: 2rem 0 0.25rem; }
.viz { margin: 1.4rem 0; }
.viz-title { font: 600 0.88rem/1.3 var(--sans); color: var(--ink); margin-bottom: 0.3rem; }
.viz .scroll { overflow-x: auto; }
.viz svg { display: block; width: 100%; min-width: 480px; height: auto; }
.viz text.axis { font: 11px var(--sans); fill: var(--muted); }
.viz .grid { stroke: var(--rule); stroke-width: 1; }
.viz .zero { stroke: var(--mark); stroke-width: 1; }
.viz .ref { stroke: var(--mark); stroke-width: 1; stroke-dasharray: 3 3; }
.viz .line { fill: none; stroke-width: 1.8; stroke-linejoin: round; }
.viz .s1 { stroke: var(--ink); }
.viz .s2 { stroke: var(--accent); }
.viz .s3 { stroke: var(--muted); stroke-dasharray: 6 3; }
.viz .s4 { stroke: var(--down); stroke-dasharray: 2 3; }
.viz .bar.up { fill: var(--up); }
.viz .bar.down { fill: var(--down); }
.viz svg .flow .node { fill: var(--wash); stroke: var(--edge); stroke-width: 1.5; }
.viz svg .flow.up .node { stroke: var(--up); }
.viz svg .flow.down .node { stroke: var(--down); }
.viz svg .flow.none .node { stroke-dasharray: 4 3; }
.viz svg .flow text { fill: var(--ink); }
.viz svg .flow .role { font: 11px var(--sans); fill: var(--muted); }
.viz svg .flow .verdict { font: 600 15px var(--sans); }
.viz svg .flow.up .verdict { fill: var(--up); }
.viz svg .flow.down .verdict { fill: var(--down); }
.viz svg .arrow { fill: none; stroke: var(--mark); stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
.viz svg .lvl line { stroke-width: 1.8; }
.viz svg .lvl text { font: 12px var(--sans); fill: var(--ink); }
.viz svg .lvl.current line { stroke: var(--ink); }
.viz svg .lvl.target line { stroke: var(--up); stroke-dasharray: 6 3; }
.viz svg .lvl.target text { fill: var(--up); }
.viz svg .lvl.stop line { stroke: var(--down); stroke-dasharray: 2 3; }
.viz svg .lvl.stop text { fill: var(--down); }
.viz svg .lvl.entry line { stroke: var(--accent); stroke-dasharray: 10 3 2 3; }
.viz .bar.total { fill: var(--muted); }
.viz .link { stroke: var(--mark); stroke-width: 1; stroke-dasharray: 2 2; }
.viz text.val { fill: var(--ink); }
.viz figcaption { font: 0.78rem/1.4 var(--sans); color: var(--muted); margin-top: 0.2rem; }
.overview .facts { display: grid; grid-template-columns: max-content 1fr; gap: 0.3rem 1.25rem; margin: 0 0 1rem;
  font: 0.92rem/1.5 var(--sans); }
.overview .facts dt { color: var(--muted); } .overview .facts dd { margin: 0; }
.overview .themes { margin: 0 0 1rem; font: 0.92rem/1.5 var(--sans); }
.overview .themes h3 { font: 600 0.92rem/1.5 var(--sans); margin: 0 0 0.3rem; }
.overview .themes ul { list-style: none; margin: 0; padding: 0; }
.overview .themes li { margin: 0 0 0.45rem; padding-left: 0.7rem; border-left: 3px solid var(--edge); }
.overview .themes q { display: block; color: var(--muted); font-size: 0.85rem; quotes: "“" "”"; }
.overview .themes p { margin: 0; color: var(--muted); }
.overview .issues { margin: 0 0 1rem; font: 0.92rem/1.5 var(--sans); }
.overview .issues h3 { font: 600 0.92rem/1.5 var(--sans); margin: 0 0 0.3rem; }
.overview .issues ol { margin: 0; padding-left: 1.2rem; }
.overview .issues li { margin: 0 0 0.6rem; }
.overview .issues .src { display: block; color: var(--muted); font-size: 0.8rem; }
.overview .issues .src a { color: inherit; }
.overview .issues p { margin: 0; color: var(--muted); }
.overview p.text { margin: 0 0 0.7rem; }
.overview p.source { font: 0.78rem/1.4 var(--sans); color: var(--muted); margin-top: 0.9rem; }
.masthead .code { font-weight: 400; color: var(--muted); font-size: 0.55em; letter-spacing: 0; }
.viz-gap p { margin: 0; padding: 0.7rem 0.9rem; background: var(--wash); border: 1px dashed var(--edge);
  color: var(--muted); font: 0.85rem/1.5 var(--sans); }
@media print {
  :root { --paper: #fff; --ink: #000; --muted: #444; --rule: #bbb; --accent: #000; --wash: #f2f2f2;
    --edge: #bbb; --up: #087a59; --down: #b4372f; --level: #444; }
  body { font-size: 11pt; }
  .table { overflow: visible; }
  .page { max-width: none; padding: 0; }
  .contents, .to-top { display: none; }
  main h2 { break-before: page; border-top: 0; margin-top: 0; }
  main section:first-child h2 { break-before: auto; }
  main h3, main h4 { break-after: avoid; }
  a { color: inherit; text-decoration: none; }
  table { break-inside: avoid; }
}
"""


# ---------------------------------------------------------------------------
# PDF (#161) — WeasyPrint 는 페이지 CSS 를 인라인 SVG 에 적용하지 않는다 (색·선 스타일이 모두
# 사라져 막대가 검정이 된다). SVG 안의 ``<style>`` 은 적용되지만 ``var(--x)`` 는 풀지 못하므로,
# 차트 규칙(``_CSS`` 의 ``.viz`` 규칙)에서 인쇄용 팔레트로 변수를 치환한 literal 규칙을 SVG 안에
# 넣는다. 규칙을 따로 복제하지 않고 ``_CSS`` 에서 뽑아 쓰므로 브라우저용 규칙과 어긋나지 않는다.
# 팔레트는 밝은 화면용 ``:root`` 값을 쓴다 — ``@media print`` 는 강조색을 검정으로 덮어써서 같은
# 검정 선(가격·이동평균 등)이 구분되지 않는다. PDF 종이는 흰색이라 밝은 팔레트가 그대로 어울린다.
# ---------------------------------------------------------------------------

_VAR_DECL = re.compile(r"--([\w-]+):\s*([^;]+);")
_VIZ_RULE = re.compile(r"^\.viz ((?:svg )?[^{\n]+)\{([^}\n]*)\}", re.MULTILINE)
_SVG_TAG = re.compile(r"(<svg\b[^>]*>)")
# WeasyPrint 의 SVG 는 ``font: 600 15px a, b, "c"`` 단축 속성을 제대로 읽지 못해 글자가 거대해진다.
_FONT_SHORTHAND = re.compile(r"font:\s*(?:(\d{3}|bold)\s+)?(\d+(?:\.\d+)?px)\s+[^;]+")
_NOT_SVG_INTERNAL = (".scroll", "figcaption")   # SVG 안쪽이 아닌 ``.viz`` 규칙 (``svg`` 자체 포함)


def _light_palette() -> dict[str, str]:
    """밝은 화면용 ``:root`` 변수 값."""
    root = re.search(r":root \{([^}]*)\}", _CSS)
    palette = dict(_VAR_DECL.findall(root.group(1))) if root else {}
    return {name: value.strip() for name, value in palette.items()}


def svg_print_css() -> str:
    """차트 SVG 안에 넣을 literal CSS (밝은 팔레트). ``.viz `` / ``svg `` 접두사는 뗀다."""
    palette = _light_palette()
    rules = []
    for selector, body in _VIZ_RULE.findall(_CSS):
        selector = selector.strip().removeprefix("svg ").strip()
        if selector == "svg" or selector.startswith(_NOT_SVG_INTERNAL):
            continue
        body = _FONT_SHORTHAND.sub(
            lambda m: (f"font-weight: {m.group(1)}; " if m.group(1) else "")
            + f"font-size: {m.group(2)}; font-family: sans-serif",
            body,
        )
        body = re.sub(r"var\(--([\w-]+)\)", lambda m: palette.get(m.group(1), "inherit"), body)
        rules.append(f"{selector}{{{body.strip()}}}")
    return "".join(rules)


# WeasyPrint 의 flex 레이아웃은 표지 제목의 등급(``비중 축소``)을 "비중 축 / 소" 로 가른다.
_PDF_EXTRA_CSS = ".masthead .rating { white-space: nowrap; }"


def prepare_html_for_pdf(html: str) -> str:
    """WeasyPrint 변환용으로 HTML 을 손본다 (브라우저용 파일은 그대로 둔다).

    - 각 ``<svg>`` 첫머리에 ``svg_print_css()`` 를 ``<style>`` 로 넣는다.
    - ``</head>`` 앞에 PDF 전용 보정 CSS 를 넣는다.

    저장된 보고서는 만들어질 때의 CSS 를 담고 있으므로, 이미 만들어진 보고서도 변환 때 보정된다.
    """
    css = svg_print_css()
    if css:
        html = _SVG_TAG.sub(lambda m: f"{m.group(1)}<style>{css}</style>", html)
    return html.replace("</head>", f"<style>{_PDF_EXTRA_CSS}</style></head>", 1)


# ---------------------------------------------------------------------------
# 회사 개요 (#163) — 조회한 공시(DART 사업보고서 "사업의 개요")를 그대로 보여준다. 모델이 쓴 글이
# 아니라 1차 자료 발췌이므로 지어낸 내용이 들어갈 수 없고, 출처를 함께 표기한다.
# ---------------------------------------------------------------------------

_COMPANY_SUFFIX = re.compile(r"\(주\)|㈜|주식회사")
_CONTEXT_NAME = re.compile(r"Company: (.+?)(?: \(its current|;|\. |$)")


def _business(final_state: dict) -> tuple[dict | None, str]:
    """(조회 결과 dict, 실패 사유). ``fundamentals_data`` 가 없으면 (None, "")."""
    data = final_state.get("fundamentals_data")
    if not isinstance(data, dict) or "business" not in data:
        return None, ""
    text = data.get("business") or ""
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        parsed = None
    if isinstance(parsed, dict) and parsed.get("overview"):
        return parsed, ""
    first = text.strip().splitlines()[0][:160] if text.strip() else ""
    return None, first or "회사 개요를 가져오지 못했습니다."


def _company_name(final_state: dict) -> str:
    """표지에 쓸 회사명. 조회한 개황 → 실행 시작 때 확정한 종목 정보 순. 없으면 빈 문자열."""
    business, _ = _business(final_state)
    name = (business or {}).get("company_name", "")
    if not name:
        found = _CONTEXT_NAME.search(final_state.get("instrument_context") or "")
        name = found.group(1) if found else ""
    return _COMPANY_SUFFIX.sub("", name).strip()


def _overview_date(raw: str) -> str:
    return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}" if re.fullmatch(r"\d{8}", raw or "") else (raw or "")


def _themes_html(final_state: dict) -> str:
    """"소속 테마" 블록 (#165). 테마마다 공시 원문 근거를 붙인다. 추출 기록이 없으면 빈 문자열."""
    themes = (final_state.get("fundamentals_data") or {}).get("themes")
    if not isinstance(themes, dict):
        return ""
    items = themes.get("themes") or []
    if themes.get("status") == "ok" and items:
        body = "".join(
            f"<li><strong>{escape(t['name'])}</strong><q>{escape(t['evidence'])}</q></li>" for t in items)
        return f'<div class="themes"><h3>소속 테마</h3><ul>{body}</ul></div>'
    reason = themes.get("reason") or "근거를 확인할 수 있는 테마가 없습니다."
    return f'<div class="themes"><h3>소속 테마</h3><p>확인되지 않음 — {escape(reason)}</p></div>'


def _source_link(source: dict) -> str:
    """이슈 출처 한 줄: ``[뉴스] 2026-11-05 · 매체 · 제목`` (링크는 조회한 http(s) 주소만)."""
    kind = "공시" if source.get("kind") == "disclosure" else "뉴스"
    label = escape(f"[{kind}] {source.get('date', '')} · {source.get('source', '')} · {source.get('title', '')}")
    url = source.get("url", "")
    if url.startswith(("https://", "http://")):
        return f'<a href="{escape(url)}" rel="noopener">{label}</a>'
    return label


def _issues_html(final_state: dict) -> str:
    """"현재 핵심 이슈" 블록 (#166). 이슈마다 조회한 뉴스·공시 출처를 붙인다. 추출 기록이 없으면 빈 문자열."""
    issues = final_state.get("company_issues")
    if not isinstance(issues, dict):
        return ""
    items = issues.get("issues") or []
    if issues.get("status") == "ok" and items:
        body = "".join(
            f"<li><strong>{escape(i['title'])}</strong> — {escape(i['summary'])}"
            + "".join(f'<span class="src">{_source_link(s)}</span>' for s in i.get("sources", []))
            + "</li>"
            for i in items)
        return f'<div class="issues"><h3>현재 핵심 이슈</h3><ol>{body}</ol></div>'
    reason = issues.get("reason") or "근거를 확인할 수 있는 핵심 이슈가 없습니다."
    return f'<div class="issues"><h3>현재 핵심 이슈</h3><p>확인되지 않음 — {escape(reason)}</p></div>'


def company_overview_html(ticker: str, final_state: dict) -> str:
    """"회사 개요" 섹션. 재무 분석가가 돌지 않았으면 빈 문자열, 못 구했으면 사유를 보인다."""
    business, reason = _business(final_state)
    if business is None:
        if not reason:
            return ""
        return ('<section id="s-overview" class="overview"><h2>회사 개요</h2>'
                f'<div class="viz-gap"><p>회사 개요 없음 — {escape(reason)}</p></div></section>')
    name = _company_name(final_state) or ticker
    facts = [("회사", f"{name} ({ticker})")]
    for label, key in (("시장", "market"), ("대표이사", "ceo")):
        if business.get(key):
            facts.append((label, business[key]))
    if business.get("established"):
        facts.append(("설립일", _overview_date(business["established"])))
    facts_html = "".join(f"<dt>{escape(k)}</dt><dd>{escape(v)}</dd>" for k, v in facts)
    paragraphs = "".join(f'<p class="text">{escape(line)}</p>' for line in business["overview"].split("\n") if line.strip())
    source = escape(f"DART {business.get('report', '')}")
    if business.get("source_url", "").startswith("https://dart.fss.or.kr/"):
        source = f'<a href="{escape(business["source_url"])}" rel="noopener">{source}</a>'
    return ('<section id="s-overview" class="overview"><h2>회사 개요</h2>'
            f"<dl class=\"facts\">{facts_html}</dl>{_themes_html(final_state)}{_issues_html(final_state)}{paragraphs}"
            f'<p class="source">출처: {source} "사업의 개요" 원문 발췌 (모델이 작성한 글이 아님). '
            "테마 이름은 모델이 붙였고, 인용한 근거 문장은 이 원문에서 그대로 확인된 것만 싣습니다. 핵심 이슈의 요약은 모델이 썼고, 근거로 든 뉴스·공시는 조회한 원자료의 제목과 링크입니다.</p></section>")


def _markdown() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False}).enable("table").disable("image")
    md.add_render_rule("table_open", lambda *a: '<div class="table"><table>\n')
    md.add_render_rule("table_close", lambda *a: "</table></div>\n")
    return md


def _render_agent_text(md: MarkdownIt, text: str) -> str:
    """An agent's text, its own headings placed below the agent's heading (h3)."""
    tokens = md.parse(text)
    for token in tokens:
        if token.type in ("heading_open", "heading_close"):
            token.tag = f"h{min(int(token.tag[1]) + 3, 6)}"
    return md.renderer.render(tokens, md.options, {})


# What each data category serves, as a reader would name it. Task 7e (#66):
# prediction_markets 범주는 하드 포크로 삭제됨.
_CATEGORY = {
    "core_stock_apis": "Prices", "technical_indicators": "Indicators", "fundamental_data": "Fundamentals",
    "news_data": "News", "macro_data": "Macro",
}


def _fields(values) -> str:
    return " ".join(f'<span class="field">{escape(str(v))}</span>' for v in values)


def _chain(vendors: str) -> str:
    """A vendor chain in the order it is tried: ``a,b`` reads a, then b."""
    names = [v.strip() for v in str(vendors).split(",") if v.strip()]
    return ' <span class="then">\u2192</span> '.join(_fields([n]) for n in names)


def _group(name: str, values_html: str) -> str:
    return f'<span class="group"><span class="name">{escape(name)}</span>{values_html}</span>'


def _run_details(final_state: dict, settings: dict | None) -> list[tuple[str, str]]:
    """리포트 헤더의 run 내역 — (라벨, 값 HTML).

    Task 9c (#82): 사용자 노출 라벨 한국어화. 코드 식별자 (티어명 deep/quick,
    vendor 카테고리 키 등) 는 영어 유지.
    """
    details = [("생성 시각", escape(datetime.now().strftime("%Y-%m-%d %H:%M")))]
    if settings:
        s = settings.get
        tier_labels = {"deep": "심층 모델", "quick": "빠른 모델"}
        for tier in ("deep", "quick"):
            provider = s(f"{tier}_think_provider") or s("llm_provider", "?")
            details.append((tier_labels[tier], _fields([provider, s(f"{tier}_think_llm", "?")])))
        details.append(("분석가", _fields(analyst_names(s("analysts")))))
        details.append(("토론 라운드", " ".join((
            _group("리서치", _fields([s("max_debate_rounds", "?")])),
            _group("리스크", _fields([s("max_risk_discuss_rounds", "?")])),
        ))))
        vendors = {**(s("data_vendors") or {}), **(s("tool_vendors") or {})}
        if vendors:
            details.append(("데이터 vendor", " ".join(
                _group(_CATEGORY.get(k, k), _chain(v)) for k, v in vendors.items()
            )))
        details.append(("버전", escape(f"TradingAgents {s('version', '?')}")))
    if final_state.get("memory_note"):
        details.append(("메모리 로그", escape(final_state["memory_note"])))
    return details


def render_report(ticker: str, final_state: dict, settings: dict | None, parts, warnings=()) -> str:
    """The report page: title and rating, what produced the run, contents, sections.

    ``warnings`` (``report_checks``, #230) adds a last section listing them.
    """
    md = _markdown()
    rating = run_rating(final_state) if final_state.get("final_trade_decision") else ""
    tone = _DIRECTION_TONE.get(rating_direction(rating), "review")
    date = final_state.get("trade_date", "")

    company = _company_name(final_state)
    title = (f'<span class="ticker">{escape(company)} <span class="code">{escape(ticker)}</span></span>' if company
             else f'<span class="ticker">{escape(ticker)}</span>')
    if rating:
        title += f' <span class="rating {tone}">{escape(display_rating(rating))}</span>'
    details = "".join(
        f'<div class="{"note" if label == "메모리 로그" else "detail"}">'
        f"<dt>{escape(label)}</dt><dd>{value}</dd></div>"
        for label, value in _run_details(final_state, settings)
    )

    contents, body = [], []
    for n, (heading, _folder, written) in enumerate(parts, 1):
        agents = "".join(
            f'<li><a href="#s{n}-{m}"><span class="bar"></span> <span class="label">{escape(agent)}</span></a></li>'
            for m, (agent, _f, _t) in enumerate(written, 1)
        )
        numeral, _, name = heading.partition(". ")
        contents.append(f'<li><a href="#s{n}"><span class="num">{escape(numeral)}</span> '
                        f'<span class="label">{escape(name)}</span></a><ul>{agents}</ul></li>')
        body.append(f'<section id="s{n}"><h2>{escape(heading)}</h2>')
        for m, (agent, _filename, text) in enumerate(written, 1):
            body.append(f'<h3 id="s{n}-{m}">{escape(agent)}</h3>\n{_render_agent_text(md, text)}')
            if f"{_folder}/{_filename}" == report_file("market"):
                body.append(render_charts_html(build_market_charts(final_state.get("market_data"))))
            if f"{_folder}/{_filename}" == report_file("fundamentals"):
                body.append(render_charts_html(build_financial_charts(final_state.get("fundamentals_data")), "재무 차트"))
            if f"{_folder}/{_filename}" == report_file("news"):
                body.append(render_charts_html(build_macro_charts(final_state.get("macro_data")), "거시 지표 차트"))
        body.append("</section>")

    if warnings:
        contents.append(f'<li><a href="#s-checks"><span class="num">·</span> '
                        f'<span class="label">{escape(WARNING_HEADING)}</span></a></li>')
        items = "".join(f"<li>{escape(w)}</li>" for w in warnings)
        body.append(f'<section id="s-checks"><h2>{escape(WARNING_HEADING)}</h2>'
                    f"<p>{escape(WARNING_NOTE)}</p><ul>{items}</ul></section>")

    glance = [c for c in (verdict_flow_chart(build_verdict_flow(final_state)),
                          build_price_levels(final_state)) if c]
    if glance:
        contents.insert(0, '<li><a href="#s0"><span class="num">·</span> <span class="label">한눈에 보기</span></a></li>')
        body.insert(0, '<section id="s0"><h2>한눈에 보기</h2>'
                       + render_charts_html(glance, None) + "</section>")

    overview = company_overview_html(ticker, final_state)
    if overview:
        contents.insert(0, '<li><a href="#s-overview"><span class="num">·</span> <span class="label">회사 개요</span></a></li>')
        body.insert(0, overview)

    page_title = " ".join(x for x in (company or ticker, date, display_rating(rating) if rating else "") if x)
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{escape(page_title)}: TradingAgents 보고서</title>
<style>{_CSS}</style>
</head>
<body>
<div class="page" id="top">
<header class="masthead">
<a class="logo" href="{_COMPANY}" rel="noopener" aria-label="Tauric Research">{_LOGO}</a>
<h1>{title}</h1>
<p class="date">{escape(f"{date} 분석" if date else "분석")}</p>
<dl class="run">{details}</dl>
</header>
<nav class="contents" aria-label="섹션"><ul>{"".join(contents)}</ul></nav>
<main>
{"".join(body)}
</main>
<footer class="credit"><a href="{_PROJECT}" rel="noopener">TradingAgents</a> powered by <a class="brand" href="{_ORG}" rel="noopener">Tauric Research</a></footer>
</div>
<a class="to-top" href="#top">Top</a>
</body>
</html>
"""
