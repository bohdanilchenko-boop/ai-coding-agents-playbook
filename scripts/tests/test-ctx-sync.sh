#!/usr/bin/env bash
# Context Sync on real git: a local origin in a temp directory, a fake harness/registry/state.
# The test repo's branch is trunk (not main): the test pushes nothing to real repos.
set -uo pipefail
H=$(cd "$(dirname "$0")/../.." && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; fail=0
ok(){ if [ "$2" = "$3" ]; then echo "ok  $1"; else echo "✗ $1: expected '$3', got '$2'"; fail=1; fi; }
export GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 CTX_AGENT=claude-code CTX_SESSION=s1 CTX_FETCH_CACHE=0
R="$T/work"; HB="$R/harness"; P="$R/proj"; O="$T/o.git"; mkdir -p "$HB/context" "$P"
export HARNESS_DIR="$HB" CTX_STATE_DIR="$T/state"
G(){ git -c user.name=t -c user.email=t@x.invalid "$@"; }
G init -q --bare -b trunk "$O"; G -C "$P" init -q -b trunk
echo a > "$P/A.md"; echo b > "$P/B.md"; echo p > "$P/P.md"
G -C "$P" add -A; G -C "$P" commit -qm seed; G -C "$P" remote add origin "$O"
G -C "$P" push -q -u origin trunk; G -C "$P" remote set-head origin trunk
cat > "$HB/context/registry.json" <<'J'
{"projects":{"proj":{"path":"proj","approved":["A.md","B.md"],"proposed":["P.md"],
 "repo":"own/proj","evidence":{"A.md":"t","B.md":"t","NOPE.md":"t"},"slices":{"sa":["A.md"],"sb":["B.md"]},"conflicts":[]}}}
J
C(){ python3 "$H/scripts/ctx-sync.py" "$@"; }
rc(){ "$@" >/dev/null 2>&1; echo $?; }
other(){ rm -rf "$T/other"; G clone -q "$O" "$T/other"; }
cd "$P"

ok "no ack → changed (10)" "$(rc C gate --project proj --point slice)" 10
ok "session start only reports (0)" "$(rc C gate --project proj --point session)" 0
ok "ack" "$(rc C ack --project proj)" 0
ok "after ack → fresh (0)" "$(rc C gate --project proj --point merge)" 0
ok "gate passes from a worktree-like cwd outside the project with --project" "$(cd "$T" && rc C gate --project proj --point merge)" 0
ok "a project outside the registry is not blocked" "$(rc C gate --project nope --point merge)" 0

# proposed does not change the version
echo next > "$P/P.md"; G -C "$P" commit -qam proposal; G -C "$P" push -q
ok "proposed does not break fresh" "$(rc C gate --project proj --point merge)" 0

# a new approved version on origin; the local copy is behind and has dirty changes — we leave them alone
other; echo a2 > "$T/other/A.md"; G -C "$T/other" commit -qam a2; G -C "$T/other" push -q
echo dirty > "$P/untracked.txt"; echo wip >> "$P/B.md"
ok "origin changed, copy is behind → behind (20)" "$(rc C gate --project proj --point slice)" 20
ok "ack of the origin version is possible while the copy is behind" "$(rc C ack --project proj)" 0
ok "but gate slice, while the copy is behind, = behind (20)" "$(rc C gate --project proj --point slice)" 20
ok "while merge is not blocked by a checkout that is behind" "$(rc C gate --project proj --point merge)" 0
ok "unsaved changes are intact after the checks" "$(cat "$P/untracked.txt")$(tail -1 "$P/B.md")" "dirtywip"
ok "branch and HEAD did not move" "$(G -C "$P" log --oneline | wc -l | tr -d ' ')" 2
G -C "$P" checkout -q -- B.md; G -C "$P" pull -q --ff-only
ok "after pull → fresh (ack was already given)" "$(rc C gate --project proj --point slice)" 0
ok "show returns the origin version" "$(C show --project proj | grep -c "===== A.md")" 1
ok "fresh again" "$(rc C gate --project proj --point merge)" 0

# offline: origin unreachable → stale, not fresh
mv "$O" "$O.gone"
ok "no network → stale (20)" "$(rc C gate --project proj --point merge)" 20
ok "hook mode on stale emits a systemMessage" "$(C check --project proj --hook | grep -c systemMessage)" 1
rm -rf "$T/state/fetch"
ok "never synced and no network → unknown (20)" "$(rc C gate --project proj --point merge)" 20
mv "$O.gone" "$O"
ok "network is back → fresh" "$(rc C gate --project proj --point merge)" 0

# a conflict blocks only the dependent slice
other; printf '<<<<<<< x\none\n=======\ntwo\n>>>>>>> y\n' > "$T/other/B.md"
G -C "$T/other" commit -qam conflict; G -C "$T/other" push -q
G -C "$P" pull -q --ff-only
ok "conflict in B.md blocks slice sb (30)" "$(rc C gate --project proj --slice sb --point slice)" 30
C ack --project proj >/dev/null 2>&1
ok "slice sa (depends on A.md) passes despite the conflict in B.md (0)" "$(rc C gate --project proj --slice sa --point slice)" 0
ok "sa does not get code 30" "$([ "$(rc C gate --project proj --slice sa --point slice)" != 30 ] && echo yes)" yes
ok "the whole project without a slice is blocked (30)" "$(rc C gate --project proj --point merge)" 30
ok "ack refuses on a conflict" "$(rc C ack --project proj)" 30

# a manually declared conflict
other; printf 'ok\n' > "$T/other/B.md"; G -C "$T/other" commit -qam fix; G -C "$T/other" push -q; G -C "$P" pull -q --ff-only
C ack --project proj >/dev/null 2>&1
python3 - "$HB/context/registry.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["projects"]["proj"]["conflicts"]=[{"id":"c1","docs":["A.md"],"note":"contradicts B"}]; json.dump(d,open(p,"w"))
PY
ok "a declared conflict blocks slice sa (30)" "$(rc C gate --project proj --slice sa --point slice)" 30
ok "…but not sb" "$(rc C gate --project proj --slice sb --point slice)" 0

python3 - "$HB/context/registry.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["projects"]["proj"]["conflicts"]=[]; json.dump(d,open(p,"w"))
PY
# approved without acceptance evidence is not in force: all documents without evidence → none (0), listed as UNKNOWN
python3 - "$HB/context/registry.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); ev=d["projects"]["proj"]["evidence"]; d["projects"]["proj"]["evidence"]={}; json.dump(d,open(p,"w")); open(p+".ev","w").write(json.dumps(ev))
PY
ok "approved without evidence → does not block, state none" "$(C gate --project proj --point merge | grep -c NONE)" 1
python3 - "$HB/context/registry.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["projects"]["proj"]["evidence"]=json.load(open(p+".ev")); json.dump(d,open(p,"w"))
PY
# --repo without a local clone and with a look-alike name
ok "finds the project by repo (fresh or not, but not N/A)" "$(C gate --repo own/proj --point merge | grep -c N/A)" 0
ok "xown/proj does not match own/proj" "$(C gate --repo xown/proj --point merge | grep -c N/A)" 1
sed -i.bak 's#"path": "proj"#"path": "gone"#' "$HB/context/registry.json"
ok "registered but without a clone → unknown (20), not N/A" "$(rc C gate --repo own/proj --point merge)" 20
mv "$HB/context/registry.json.bak" "$HB/context/registry.json"
# an ack from another agent counts at review/merge
C ack --project proj >/dev/null 2>&1
ok "merge-pr sees the claude-code ack" "$(CTX_AGENT=merge-pr rc C gate --project proj --slice sb --point merge)" 0
# a document that is missing on origin
python3 - "$HB/context/registry.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["projects"]["proj"]["approved"].append("NOPE.md"); json.dump(d,open(p,"w"))
PY
ok "missing approved document → 20" "$(rc C gate --project proj --point merge)" 20

python3 - "$HB/context/registry.json" <<'PY'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["projects"]["proj"]["conflicts"]=[]; d["projects"]["proj"]["approved"]=["A.md","B.md"]; json.dump(d,open(p,"w"))
PY
# two agents in parallel: no ack is lost, state is independent
for i in 1 2 3 4 5 6; do CTX_SESSION=par$i C ack --project proj >/dev/null 2>&1 & done; wait
ok "6 parallel acks — all saved" "$(ls "$T/state/ack/proj" | grep -c '^claude-code_par')" 6
ok "an agent without an ack stays changed, another is fresh" "$(CTX_SESSION=par1 rc C gate --project proj --slice sb --point slice)$(CTX_SESSION=fresh-agent rc C gate --project proj --slice sb --point slice)" 010

# client detection from the environment (Codex inherits Claude's variables — Codex wins)
da(){ env -u CTX_AGENT "$@" python3 "$H/scripts/ctx-sync.py" check --project proj --json | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["agent"])'; }
ok "agent: Codex by CODEX_THREAD_ID" "$(da CODEX_THREAD_ID=t1 CLAUDECODE=1)" codex
ok "agent: Claude Code by CLAUDECODE" "$(da CLAUDECODE=1)" claude-code
ok "agent: explicit CTX_AGENT wins" "$(da CTX_AGENT=gemini CLAUDECODE=1)" gemini

# at review someone else's ack does not count, at merge it does
ok "review requires the reviewer's own ack" "$(CTX_AGENT=reviewer CTX_SESSION=r1 rc C gate --project proj --slice sb --point review)" 10
ok "merge accepts another agent's ack" "$(CTX_AGENT=merge-pr CTX_SESSION=m1 rc C gate --project proj --slice sb --point merge)" 0
# an old status record is not presented as current
ok "status: record older than TTL → stale" "$(CTX_STATUS_TTL=-1 C status --json | python3 -c 'import json,sys; print(sorted({r["state"] for r in json.load(sys.stdin)["statuses"]} & {"fresh","none"}))')" "[]"
# a broken or missing registry — fail closed, not N/A
cp "$HB/context/registry.json" "$T/reg.ok"; printf '{"projects": {"proj": ' > "$HB/context/registry.json"
ok "broken registry → gate merge 20" "$(rc C gate --project proj --point merge)" 20
ok "broken registry → gate by --repo 20" "$(rc C gate --repo own/proj --point merge)" 20
ok "broken registry → gate with --hook also 20" "$(rc C gate --project proj --point merge --hook)" 20
ok "broken registry → ack 20" "$(rc C ack --project proj)" 20
ok "broken registry → hook says UNKNOWN" "$(C check --all --hook | grep -c UNKNOWN)" 1
rm "$HB/context/registry.json"
ok "missing registry → gate merge 20" "$(rc C gate --project proj --point merge)" 20
cp "$T/reg.ok" "$HB/context/registry.json"
ok "registry restored → the gate works" "$(rc C gate --project nope --point merge)" 0

# agent statuses
ok "status --json is valid and has an agent" "$(C status --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["statuses"][0]["agent"])')" claude-code
ok "different clients — the same script (--agent)" "$(CTX_AGENT=codex C check --project proj --json | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["agent"])')" codex

[ "$fail" = 0 ] && echo "ALL OK" || { echo "THERE ARE FAILURES"; exit 1; }
