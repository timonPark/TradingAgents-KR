#!/usr/bin/env bash
# 에픽의 하위 이슈 선후 관계를 HTML 다이어그램으로 만든다. 사용: scripts/issue-graph.sh <에픽번호>
# - 하위 이슈: GitHub 하위 이슈 + 에픽 본문 체크리스트(`- [ ] #NN`).
# - 선행: GitHub blockedBy, 없으면 이슈 본문 `선행:` 줄의 `#NN` (`선행: 없음 …` 줄의 번호는 선행이 아니다).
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
      number title state body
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
      number, title, state, inEpic: true,
      blockers: (if (.blockedBy.nodes | length) > 0
                 then [.blockedBy.nodes[].number]
                 else [.body | scan("(?m)^선행:.*$") | select(test("^선행:\\s*없음") | not) | scan("#([0-9]+)")[0] | tonumber] | unique end),
      source: (if (.blockedBy.nodes | length) > 0 then "blockedBy" else "본문 선행:" end)}]' <<<"$nodes")"
done
for b in $(jq -r '([.[].blockers[]] - [.[].number]) | unique | .[]' <<<"$nodes"); do
  nodes="$(jq --argjson i "$(issue_json "$b")" '. + [$i | {number, title, state, inEpic: false, blockers: [], source: ""}]' <<<"$nodes")"
done

mkdir -p "$out_dir"
jq -r --arg epic "$epic" --arg title "$(jq -r .title <<<"$epic_json")" --arg repo "$repo" '
  def esc: gsub("&";"&amp;") | gsub("<";"&lt;") | gsub(">";"&gt;");
  def lbl: "#\(.number) \(.title)" | gsub("#";"#35;") | gsub("\"";"#quot;");  # Mermaid 엔티티
  . as $all
  | (reduce $all[] as $i ({}; .[$i.number|tostring] = $i.state)) as $st
  | [ $all[] | select(.inEpic and .state == "OPEN" and all(.blockers[]; $st[tostring] == "CLOSED")) ] as $ready
  | ([ "flowchart LR",
       ( $all[] | "  i\(.number)[\"\(lbl)\"]:::\(if .inEpic then (.state|ascii_downcase) else "outside" end)" ),
       ( $all[] | .number as $to | .blockers[] | "  i\(.)--> i\($to)" ),
       "  classDef open fill:#e8f1ff,stroke:#2f6fd6,color:#111",
       "  classDef closed fill:#eeeeee,stroke:#999,color:#777",
       "  classDef outside fill:#fff,stroke:#999,stroke-dasharray:4 3,color:#555"
     ] | join("\n")) as $mmd
  | "<!doctype html>
<html lang=\"ko\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">
<title>에픽 #\($epic) 선후 관계</title>
<style>body{font-family:system-ui,sans-serif;margin:16px;background:#fff;color:#111}h1{font-size:1.2rem}li{margin:2px 0}.muted{color:#666}</style>
</head><body>
<h1>에픽 #\($epic) \($title|esc)</h1>
<p class=\"muted\">\($repo) · 파란 상자 = 열림, 회색 = 닫힘, 점선 = 에픽 밖 선행. 화살표 = 선행 → 후행.</p>
<pre class=\"mermaid\">\($mmd|esc)</pre>
<h2>지금 동시에 시작할 수 있는 이슈</h2>
<ul>\(if ($ready|length) == 0 then "<li>없음</li>" else ($ready | map("<li>#\(.number) \(.title|esc)</li>") | join("")) end)</ul>
<h2>선행 목록</h2>
<ul>\($all | map(select(.inEpic)) | map("<li>#\(.number) [\(if .state == "OPEN" then "열림" else "닫힘" end)] ← \(if (.blockers|length) == 0 then "선행 없음" else (.blockers | map("#\(.)") | join(", ")) + " (" + .source + ")" end)</li>") | join(""))</ul>
<script type=\"module\">import mermaid from \"https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.esm.min.mjs\";mermaid.initialize({startOnLoad:true});</script>
</body></html>"
' <<<"$nodes" >"$out"

# 터미널 요약: 이슈와 화살표
jq -r '.[] | "#\(.number) [\(.state)]\(if .inEpic then "" else " (에픽 밖)" end) \(.title)"' <<<"$nodes"
jq -r '.[] | .number as $to | .blockers[] | "#\(.) -> #\($to)"' <<<"$nodes"
echo "$out"
