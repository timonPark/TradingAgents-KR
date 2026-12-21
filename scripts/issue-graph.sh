#!/usr/bin/env bash
# 에픽의 하위 이슈 선후 관계를 HTML 다이어그램으로 만든다. 사용: scripts/issue-graph.sh <에픽번호>
# - 하위 이슈: GitHub 하위 이슈 + 에픽 본문 체크리스트(`- [ ] #NN`).
# - 선행: GitHub blockedBy, 없으면 이슈 본문 `선행:` 줄의 `#NN` (`선행: 없음 …` 줄의 번호는 선행이 아니다).
# - 그림: diagram-design 스킬의 Dependency graph 양식(기본 스킨). 선행이 걸린 이슈는 단계별 그래프,
#   선행·후행이 없는 이슈는 '독립 이슈' 격자. SVG 좌표는 이 스크립트가 계산한다.
# - 출력: .claude/issue-graphs/epic-<번호>.html (gitignore 대상). 브라우저는 띄우지 않는다.
# 절차: docs/workflow/parallel-issues.md "넘기는 순서".
set -euo pipefail

epic="${1:?사용: scripts/issue-graph.sh <에픽번호>}"
repo="$(gh repo view --json nameWithOwner -q .nameWithOwner)"
owner="${repo%/*}"
name="${repo#*/}"
out_dir="$(git rev-parse --show-toplevel)/.claude/issue-graphs"
out="$out_dir/epic-$epic.html"

issue_json() {
  gh api graphql -F owner="$owner" -F name="$name" -F n="$1" -f query='
    query($owner:String!,$name:String!,$n:Int!){repository(owner:$owner,name:$name){issue(number:$n){
      number title state body url
      subIssues(first:100){nodes{number}}
      blockedBy(first:50){nodes{number}}}}}' -q .data.repository.issue
}

epic_json="$(issue_json "$epic")"
subs="$(jq -r '[.subIssues.nodes[].number] + ([.body | scan("(?m)^\\s*- \\[[ xX]\\] #([0-9]+)")[0] | tonumber]) | unique | .[]' <<<"$epic_json")"
[ -n "$subs" ] || { echo "에픽 #$epic 에 하위 이슈가 없습니다." >&2; exit 1; }

# 하위 이슈마다 선행을 정한다. 선행이 에픽 밖 이슈면 그 이슈도 상자로 그린다.
nodes="[]"
for n in $subs; do
  nodes="$(jq --argjson i "$(issue_json "$n")" '. + [$i | {
      number, title, state, url, inEpic: true,
      blockers: (if (.blockedBy.nodes | length) > 0
                 then [.blockedBy.nodes[].number]
                 else [.body | scan("(?m)^선행:.*$") | select(test("^선행:\\s*없음") | not) | scan("#([0-9]+)")[0] | tonumber] | unique end),
      source: (if (.blockedBy.nodes | length) > 0 then "blockedBy" else "본문 선행:" end)}]' <<<"$nodes")"
done
for b in $(jq -r '([.[].blockers[]] - [.[].number]) | unique | .[]' <<<"$nodes"); do
  nodes="$(jq --argjson i "$(issue_json "$b")" '. + [$i | {number, title, state, url, inEpic: false, blockers: [], source: ""}]' <<<"$nodes")"
done

mkdir -p "$out_dir"
IFS= read -r -d '' render <<'JQ' || true
# ---- 스킨 (diagram-design 기본값) ----
def PAPER: "#f5f5f5"; def INK: "#2d3142"; def MUTED: "#4f5d75"; def SOFT: "#5a6580";
def LINK: "#2e5aa8"; def RULE: "rgba(45,49,66,0.12)";
def SANS: "'Geist', 'Noto Sans KR', 'Apple SD Gothic Neo', sans-serif";
def MONO: "'Geist Mono', ui-monospace, monospace";
# ---- 치수 (4px 격자) ----
def W: 240; def H: 76; def PX: 280; def PY: 140; def X0: 120; def Y0: 56;

def esc: tostring | gsub("&";"&amp;") | gsub("<";"&lt;") | gsub(">";"&gt;") | gsub("\"";"&quot;");
def r4: (. / 4 | round) * 4;
def cw: if . >= 4352 then 12 else 7.2 end;               # 12px 글자 폭: 넓은 문자 1em, 나머지 0.6em
def tw: [explode[] | cw] | add // 0;
def trunc($max): if tw <= $max then . else
  (explode | reduce .[] as $c ({s: [], w: 0, done: false};
     if .done then . elif .w + ($c | cw) + 12 > $max then .done = true else .s += [$c] | .w += ($c | cw) end)
   | (.s | implode) + "…") end;
def wrap2($max):
  (split(" ") | map(select(length > 0))) as $ws
  | (reduce $ws[] as $w ({lines: [], cur: ""};
       (if .cur == "" then $w else .cur + " " + $w end) as $t
       | if ($t | tw) <= $max or .cur == "" then .cur = $t else .lines += [.cur] | .cur = $w end)
     | .lines + [.cur]) as $l
  | if ($l | length) <= 2 then $l | map(trunc($max))
    else [($l[0] | trunc($max)), ($l[1:] | join(" ") | trunc($max))] end;
def parse_title:
  (capture("^\\[(?<type>[^\\]]+)\\]\\s*(?:(?<code>[0-9]+[a-z]+)\\.\\s*)?(?<name>.*)$") // {type: "", code: null, name: .});
def sgn: if . > 0 then 1 elif . < 0 then -1 else 0 end;
# 직각 꺾은선을 r=8 둥근 모서리 경로로 (중복·일직선 점 제거)
def rounded:
  (reduce .[] as $p ([]; if length > 0 and .[-1] == $p then . else . + [$p] end)) as $q
  | (reduce range(0; $q | length) as $i ([];
       if $i > 0 and $i < ($q | length) - 1
          and (($q[$i-1][0] == $q[$i][0] and $q[$i][0] == $q[$i+1][0]) or ($q[$i-1][1] == $q[$i][1] and $q[$i][1] == $q[$i+1][1]))
       then . else . + [$q[$i]] end)) as $p
  | "M \($p[0][0]),\($p[0][1])" + ([range(1; ($p | length) - 1) as $i
      | $p[$i-1] as $a | $p[$i] as $b | $p[$i+1] as $c
      | ([8, ((($b[0]-$a[0]) | fabs) + (($b[1]-$a[1]) | fabs)) / 2, ((($c[0]-$b[0]) | fabs) + (($c[1]-$b[1]) | fabs)) / 2] | min) as $r
      | " L \($b[0] - $r * (($b[0]-$a[0]) | sgn)),\($b[1] - $r * (($b[1]-$a[1]) | sgn))"
        + " Q \($b[0]),\($b[1]) \($b[0] + $r * (($c[0]-$b[0]) | sgn)),\($b[1] + $r * (($c[1]-$b[1]) | sgn))"] | join(""))
    + " L \($p[-1][0]),\($p[-1][1])";

def node($x; $y; $badge):
  (.title | parse_title) as $t
  | ($t.name | wrap2(W - 24)) as $lines
  | (if .inEpic | not then "EPIC" elif .ready then "READY" else .state end) as $status
  | ([($t.code // empty), ($t.type | select(. != "")), $status] | map(ascii_upcase) | join(" · ")) as $sub
  | ("#\(.number)" | (length * 0.62 * 8 + 10) | r4) as $tagw
  | (if .inEpic | not then "fill=\"rgba(45,49,66,0.03)\" stroke=\"rgba(45,49,66,0.30)\" stroke-width=\"1\" stroke-dasharray=\"4,3\""
     elif .ready then "fill=\"#ffffff\" stroke=\"\(LINK)\" stroke-width=\"1.6\""
     elif .state == "OPEN" then "fill=\"#ffffff\" stroke=\"\(INK)\" stroke-width=\"1\""
     else "fill=\"rgba(45,49,66,0.05)\" stroke=\"\(MUTED)\" stroke-width=\"0.8\"" end) as $style
  | (if ($lines | length) == 1 then [44] else [38, 54] end) as $ly
  | "<rect x=\"\($x)\" y=\"\($y)\" width=\"\(W)\" height=\"\(H)\" rx=\"6\" fill=\"\(PAPER)\"/>"
  + "<rect x=\"\($x)\" y=\"\($y)\" width=\"\(W)\" height=\"\(H)\" rx=\"6\" \($style)/>"
  + "<rect x=\"\($x + 8)\" y=\"\($y + 8)\" width=\"\($tagw)\" height=\"12\" rx=\"2\" fill=\"transparent\" stroke=\"rgba(45,49,66,0.40)\" stroke-width=\"0.8\"/>"
  + "<text x=\"\($x + 8 + $tagw / 2)\" y=\"\($y + 17)\" fill=\"\(INK)\" font-size=\"8\" font-family=\"\(MONO)\" text-anchor=\"middle\">#\(.number)</text>"
  + (if $badge == "" then "" else
      ($badge | (length * 0.62 * 8 + 10) | r4) as $bw
      | "<rect x=\"\($x + W - 8 - $bw)\" y=\"\($y + 8)\" width=\"\($bw)\" height=\"12\" rx=\"2\" fill=\"transparent\" stroke=\"rgba(45,49,66,0.40)\" stroke-width=\"0.8\"/>"
      + "<text x=\"\($x + W - 8 - $bw / 2)\" y=\"\($y + 17)\" fill=\"\(INK)\" font-size=\"8\" font-family=\"\(MONO)\" text-anchor=\"middle\">\($badge)</text>" end)
  + ([range(0; $lines | length) as $i
      | "<text x=\"\($x + 12)\" y=\"\($y + $ly[$i])\" fill=\"\(if .state == "OPEN" then INK else MUTED end)\" font-size=\"12\" font-weight=\"600\" font-family=\"\(SANS)\">\($lines[$i] | esc)</text>"] | join(""))
  + "<text x=\"\($x + 12)\" y=\"\($y + 68)\" fill=\"\(if .ready then LINK else SOFT end)\" font-size=\"9\" font-family=\"\(MONO)\">\($sub | esc)</text>"
  ;

def legend($y; $vbw; $arrow; $outside):
  def item($x; $sw; $label): $sw + "<text x=\"\($x + 24)\" y=\"\($y + 37)\" fill=\"\(MUTED)\" font-size=\"12\" font-weight=\"500\" font-family=\"\(SANS)\">\($label)</text>";
  "<line x1=\"40\" y1=\"\($y)\" x2=\"\($vbw - 40)\" y2=\"\($y)\" stroke=\"rgba(45,49,66,0.10)\" stroke-width=\"0.8\"/>"
  + item(40; "<rect x=\"40\" y=\"\($y + 26)\" width=\"16\" height=\"12\" rx=\"2\" fill=\"#ffffff\" stroke=\"\(INK)\" stroke-width=\"1\"/>"; "열림")
  + item(120; "<rect x=\"120\" y=\"\($y + 26)\" width=\"16\" height=\"12\" rx=\"2\" fill=\"rgba(45,49,66,0.05)\" stroke=\"\(MUTED)\" stroke-width=\"0.8\"/>"; "닫힘")
  + item(200; "<rect x=\"200\" y=\"\($y + 26)\" width=\"16\" height=\"12\" rx=\"2\" fill=\"#ffffff\" stroke=\"\(LINK)\" stroke-width=\"1.6\"/>"; "지금 시작 가능")
  + (if $outside then
      item(352; "<rect x=\"352\" y=\"\($y + 26)\" width=\"16\" height=\"12\" rx=\"2\" fill=\"rgba(45,49,66,0.03)\" stroke=\"rgba(45,49,66,0.30)\" stroke-width=\"1\" stroke-dasharray=\"4,3\"/>"; "에픽 밖 선행") else "" end)
  + (if $arrow then
      "<line x1=\"492\" y1=\"\($y + 32)\" x2=\"520\" y2=\"\($y + 32)\" stroke=\"\(MUTED)\" stroke-width=\"1\" marker-end=\"url(#arrow)\"/>"
      + "<text x=\"528\" y=\"\($y + 37)\" fill=\"\(MUTED)\" font-size=\"12\" font-weight=\"500\" font-family=\"\(SANS)\">선행 → 후행</text>"
     else "" end);

def svg($slug; $vbw; $vbh; $title; $desc; $body):
  "<div class=\"diagram-container\"><svg viewBox=\"0 0 \($vbw) \($vbh)\" style=\"min-width:\($vbw)px\" xmlns=\"http://www.w3.org/2000/svg\" role=\"img\" aria-labelledby=\"\($slug)-title \($slug)-desc\">"
  + "<title id=\"\($slug)-title\">\($title | esc)</title><desc id=\"\($slug)-desc\">\($desc | esc)</desc>"
  + "<defs><marker id=\"arrow\" markerWidth=\"8\" markerHeight=\"6\" refX=\"7\" refY=\"3\" orient=\"auto\"><polygon points=\"0 0, 8 3, 0 6\" fill=\"\(MUTED)\"/></marker></defs>"
  + "<rect width=\"100%\" height=\"100%\" fill=\"\(PAPER)\"/>" + $body + "</svg></div>";

. as $all
| (reduce $all[] as $i ({}; .[$i.number | tostring] = $i.state)) as $st
| ($all | map(.ready = (.inEpic and .state == "OPEN" and all(.blockers[]; $st[tostring] == "CLOSED")))) as $all
| [$all[] | .number as $to | .blockers[] | {from: ., to: $to}] as $edges
| ([$edges[] | .from, .to] | unique) as $linked
| ($all | map(select(.number as $n | $linked | index($n)))) as $g
| ($all | map(select(.inEpic and (.number as $n | $linked | index($n) | not)))) as $solo
| (reduce range(0; $g | length) as $_ ({};
     . as $r | reduce $g[] as $n ($r;
       .[$n.number | tostring] = (if ($n.blockers | length) == 0 then 0 else 1 + ([$n.blockers[] | $r[tostring] // 0] | max) end)))) as $rank
| ($g | map(.rank = $rank[.number | tostring])) as $g
| (reduce ($g | sort_by(.rank, .number))[] as $n ({col: {}, used: {}};
     . as $s
     | (if ($n.blockers | length) == 0 then 0 else ([$n.blockers[] | $s.col[tostring]] | min) end) as $pref
     | (first(range($pref; 1000) | select($s.used["\($n.rank):\(.)"] | not))) as $c
     | .col[$n.number | tostring] = $c | .used["\($n.rank):\($c)"] = true) | .col) as $col
| ($g | map(.x = X0 + $col[.number | tostring] * PX | .y = Y0 + .rank * PY)) as $g
| (reduce $g[] as $n ({}; .[$n.number | tostring] = $n)) as $pos
| ([$col[]] | max // 0) as $maxc
| ([$g[].rank] | max // 0) as $maxr
| ([960, X0 + ($maxc + 1) * PX] | max) as $gw
| (Y0 + $maxr * PY + H) as $gbottom
# 간선: 출발 상자 아래쪽·도착 상자 위쪽에 접점을 나눠 주고, 단계마다 통로 y 를 12px 씩 띄운다
| ($edges | map(. as $e | $pos[$e.from | tostring] as $a | $pos[$e.to | tostring] as $b
     | {from, to, ax: $a.x, ay: $a.y, ar: $a.rank, bx: $b.x, by: $b.y, br: $b.rank})) as $E
| ($E | map(. as $e
     | ([$E[] | select(.from == $e.from)] | sort_by(.bx, .to)) as $out
     | ([$E[] | select(.to == $e.to)] | sort_by(.ax, .from)) as $in
     | ([$E[] | select(.ar == $e.ar)] | sort_by(.ax, .bx, .to)) as $row
     | ($out | map(.to) | index($e.to)) as $k | ($in | map(.from) | index($e.from)) as $m
     | ($row | map("\(.from)-\(.to)") | index("\($e.from)-\($e.to)")) as $j
     | (.ax + W * ($k + 1) / (($out | length) + 1) | r4) as $x1
     | (.bx + W * ($m + 1) / (($in | length) + 1) | r4) as $x2
     | (.ay + H) as $y1 | (.ay + H + 20 + 12 * $j) as $cy
     | (if .br - .ar == 1 then [[$x1, $y1], [$x1, $cy], [$x2, $cy], [$x2, .by]]
        else (.bx - 20) as $gx | (.by - 20) as $cy2
          | [[$x1, $y1], [$x1, $cy], [$gx, $cy], [$gx, $cy2], [$x2, $cy2], [$x2, .by]] end) as $pts
     | "<path data-from=\"\(.from)\" data-to=\"\(.to)\" d=\"\($pts | rounded)\" fill=\"none\" stroke=\"\(MUTED)\" stroke-width=\"1\" marker-end=\"url(#arrow)\"/>")
   | join("")) as $edge_svg
| (($g | length) > 0) as $hasg
| (if $hasg then $gbottom + 56 else 48 end) as $sy0
| ($solo | length) as $sn | (($sn + 2) / 3 | floor) as $rows
| (if $sn > 0 then $sy0 + 32 + $rows * (H + 24) - 24 else $sy0 end) as $end
| ($end + 32) as $ly
| def section($y; $t): "<text x=\"40\" y=\"\($y)\" fill=\"\(MUTED)\" font-size=\"12\" font-weight=\"600\" font-family=\"\(SANS)\">\($t)</text>";
  svg("epic-\($epic)"; $gw; $ly + 64; "에픽 #\($epic) 하위 이슈 선후 관계";
    "하위 이슈 \($all | map(select(.inEpic)) | length)개 중 선행이 걸린 \($g | length)개는 단계별 그래프로, 나머지 \($sn)개는 독립 이슈로 놓은 그림.";
    (if $hasg then section(28; "선행 관계")
       + ([range(0; $maxr + 1) as $r | "<text x=\"40\" y=\"\(Y0 + $r * PY + 42)\" fill=\"\(MUTED)\" font-size=\"8\" font-family=\"\(MONO)\" letter-spacing=\"0.18em\">STEP \($r + 1)</text>"] | join(""))
       + $edge_svg
       + ([$g[] | . as $n | node(.x; .y; ([$edges[] | select(.from == $n.number)] | length) as $o | if $o > 0 then "BLOCKS \($o)" else "" end)] | join(""))
     else section(28; "선행 관계 — 선행이 걸린 이슈 없음") end)
    + (if $sn > 0 then section($sy0 + 12; "독립 이슈 — 선행도 후행도 없음")
       + ([range(0; $sn) as $i | $solo[$i] | node(X0 + ($i % 3) * PX; $sy0 + 32 + (($i / 3) | floor) * (H + 24); "")] | join(""))
     else "" end)
    + legend($ly; $gw; $hasg; ($all | any(.inEpic | not)))) as $svg_html
| ($all | map(select(.ready))) as $ready
| ($epic_title | sub("^\\[Epic\\]\\s*"; "")) as $h1
| "<!DOCTYPE html>
<html lang=\"ko\">
<head>
<meta charset=\"UTF-8\">
<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">
<title>에픽 #\($epic) 선후 관계</title>
<link href=\"https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500;600&family=Noto+Serif:ital@0;1&family=Noto+Sans+KR:wght@400;500;600&family=Noto+Serif+KR:wght@400&display=swap\" rel=\"stylesheet\">
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root { --color-paper: \(PAPER); --color-ink: \(INK); --color-muted: \(MUTED); --color-link: \(LINK); --color-rule: \(RULE);
  --font-sans: 'Geist', 'Noto Sans KR', system-ui, sans-serif;
  --font-serif: 'Instrument Serif', 'Noto Serif', 'Noto Serif KR', serif;
  --font-mono: 'Geist Mono', ui-monospace, monospace; }
body { font-family: var(--font-sans); background: var(--color-paper); color: var(--color-ink); padding: 3rem 2rem; }
.frame { max-width: 1200px; margin: 0 auto; }
.diagram-container { width: 100%; overflow-x: auto; margin-bottom: 2rem; }
.eyebrow { font-family: var(--font-mono); font-size: 0.66rem; font-weight: 500; letter-spacing: 0.18em; text-transform: uppercase; color: var(--color-muted); margin-bottom: 0.5rem; }
.section { font-size: 0.85rem; font-weight: 600; color: var(--color-muted); margin: 0 0 0.75rem; }
h1 { font-family: var(--font-serif); font-size: clamp(1.5rem, 2.4vw + 0.75rem, 2rem); font-weight: 400; letter-spacing: -0.02em; line-height: 1.15; margin-bottom: 0.5rem; }
.meta { font-size: 0.85rem; color: var(--color-muted); margin-bottom: 2rem; }
svg { width: 100%; display: block; }
.empty { font-size: 0.9rem; color: var(--color-muted); margin-bottom: 2rem; }
.cards { display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 1rem; }
@media (max-width: 720px) { .cards { grid-template-columns: 1fr; } }
.card { background: #ffffff; border: 1px solid var(--color-rule); border-radius: 6px; padding: 1.25rem; }
.card-header { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.75rem; }
.card-dot { width: 7px; height: 7px; border-radius: 50%; }
.card-dot.link { background: var(--color-link); } .card-dot.muted { background: var(--color-muted); }
h3 { font-size: 0.95rem; font-weight: 600; }
.card ul { list-style: none; font-size: 0.9rem; line-height: 1.7; }
.card a { color: var(--color-ink); text-decoration: none; } .card a:hover { text-decoration: underline; }
.num { font-family: var(--font-mono); font-size: 0.8rem; color: var(--color-muted); margin-right: 0.4rem; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 0.35rem 1rem; font-size: 0.9rem; }
dt { color: var(--color-muted); } dd { font-family: var(--font-mono); }
@media print { .diagram-container { overflow-x: visible; } svg { min-width: 0 !important; } }
</style>
</head>
<body>
<div class=\"frame\">
<p class=\"eyebrow\">Dependency graph · Epic #\($epic)</p>
<h1>\($h1 | esc)</h1>
<p class=\"meta\">\($repo | esc)</p>
\($svg_html)
<div class=\"cards\">
<div class=\"card\"><p class=\"eyebrow\">Ready now</p><div class=\"card-header\"><span class=\"card-dot link\"></span><h3>지금 동시에 시작할 수 있는 이슈</h3></div>
<ul>\(if ($ready | length) == 0 then "<li>없음</li>" else ($ready | map("<li><span class=\"num\">#\(.number)</span>\(.title | esc)</li>") | join("")) end)</ul></div>
<div class=\"card\"><p class=\"eyebrow\">Summary</p><div class=\"card-header\"><span class=\"card-dot muted\"></span><h3>집계</h3></div>
<dl><dt>하위 이슈</dt><dd>\($all | map(select(.inEpic)) | length)</dd>
<dt>열림 / 닫힘</dt><dd>\($all | map(select(.inEpic and .state == "OPEN")) | length) / \($all | map(select(.inEpic and .state == "CLOSED")) | length)</dd>
<dt>선행 화살표</dt><dd>\($edges | length)</dd>
<dt>선행 출처</dt><dd>blockedBy \($all | map(select(.inEpic and .source == "blockedBy" and (.blockers | length) > 0)) | length) · 본문 \($all | map(select(.inEpic and .source != "blockedBy" and (.blockers | length) > 0)) | length)</dd></dl></div>
</div>
</div>
</body>
</html>"
JQ
jq -r --arg epic "$epic" --arg epic_title "$(jq -r .title <<<"$epic_json")" --arg repo "$repo" "$render" <<<"$nodes" >"$out"

# 터미널 요약: 이슈와 화살표
jq -r '.[] | "#\(.number) [\(.state)]\(if .inEpic then "" else " (에픽 밖)" end) \(.title)"' <<<"$nodes"
jq -r '.[] | .number as $to | .blockers[] | "#\(.) -> #\($to)"' <<<"$nodes"
echo "$out"
