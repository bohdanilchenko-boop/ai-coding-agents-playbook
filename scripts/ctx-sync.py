#!/usr/bin/env python3
"""Context Sync: one shared checker that the approved requirements are up to date.

  ctx-sync.py check  [--project P | --all] [--hook]     state (at session start)
  ctx-sync.py show   [--project P] [--changed]          approved documents from origin (read them here, no pull needed)
  ctx-sync.py ack    [--project P]                      "I have read exactly this version" (the origin version)
  ctx-sync.py gate   [--project P | --repo o/r] [--slice S] --point session|slice|review|merge
  ctx-sync.py status [--json]                           summary of agent statuses

Claude Code, Gemini CLI, Codex and Cursor all use this same script; the client only passes --agent
(or CTX_AGENT) and CTX_SESSION. No servers, no daemons: state is read from `status --json`
or from the .ctx/status/*.json directory.

Changes nothing in working trees or branches: only `git fetch` (updates origin/*) and reading blobs
through `git rev-parse/show`. Updating the files themselves is left to a plain git pull.
Version = sha256 of the blobs of the approved documents on origin/<default>. proposed is not part of the version.

States: fresh · changed (a new version exists, not acknowledged) · behind (local copy is behind origin) ·
stale (no network, last attempt failed) · unknown (never synced yet) · conflict.
gate exit codes: 0 ok · 10 acknowledgement needed · 20 stale/unknown/behind · 30 conflict in a dependent slice.
"""
import argparse, hashlib, json, os, subprocess, sys, time
from pathlib import Path

HARNESS = Path(os.environ.get("HARNESS_DIR") or Path(__file__).resolve().parents[1])
ROOT = Path(os.environ.get("HARNESS_WORKSPACE") or HARNESS.parent)  # project paths in the registry are relative to it
STATE = Path(os.environ.get("CTX_STATE_DIR") or HARNESS / ".ctx")
REG = Path(os.environ.get("CTX_REGISTRY") or HARNESS / "context" / "registry.json")
STATUS_TTL = int(os.environ.get("CTX_STATUS_TTL", "900"))  # s: how long a status record counts as current
FETCH_CACHE = int(os.environ.get("CTX_FETCH_CACHE", "60"))  # s: hit the network at most once a minute per project
EXIT = {"fresh": 0, "n/a": 0, "none": 0, "changed": 10, "stale": 20, "unknown": 20, "behind": 20, "conflict": 30}
UA = {"fresh": "up to date", "none": "no approved requirements (only proposed/UNKNOWN) — the gate does not block", "changed": "a new version exists — read it and acknowledge", "behind": "local copy is behind origin",
      "stale": "no network — freshness NOT confirmed", "unknown": "freshness unknown",
      "conflict": "requirements conflict", "n/a": "project is not in the registry"}


def git(repo, *a, timeout=15):
    try:
        r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (subprocess.TimeoutExpired, OSError):
        return 124, ""
    return r.returncode, r.stdout


def jread(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def jwrite(p, data):
    p = Path(p)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".%d.tmp" % os.getpid())
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass  # state is auxiliary; never crash the session


class RegistryError(Exception):
    pass


def registry():
    """The registry must be readable: a broken or missing file is an error (fail closed), not "project not registered"."""
    try:
        data = json.loads(REG.read_text(encoding="utf-8"))
        projects = data["projects"]
        if not isinstance(projects, dict):
            raise ValueError("projects is not an object")
        for n, p in projects.items():
            if not isinstance(p, dict) or not isinstance(p.get("path"), str):
                raise ValueError("project %s has no path" % n)
        return projects
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise RegistryError("context registry is unreadable (%s): %s" % (REG, e))


def detect_agent():
    """Explicit CTX_AGENT, otherwise by the client's variables. Codex is checked first: it inherits the parent's environment."""
    e = os.environ
    if e.get("CTX_AGENT"):
        return e["CTX_AGENT"]
    for var, name in (("CODEX_THREAD_ID", "codex"), ("CODEX_SESSION_ID", "codex"), ("GEMINI_CLI", "gemini"),
                      ("CURSOR_AGENT", "cursor"), ("CURSOR_TRACE_ID", "cursor"), ("CLAUDECODE", "claude-code")):
        if e.get(var):
            return name
    return "unknown"


def session_id():
    e = os.environ
    return e.get("CTX_SESSION") or e.get("CODEX_THREAD_ID") or e.get("CLAUDE_CODE_SESSION_ID") or "default"


def agent_key(a):
    return "%s:%s" % (a.agent, session_id())


def find_project(a, reg):
    if a.project:
        return a.project if a.project in reg else None
    if getattr(a, "repo", None):
        want = a.repo.strip().lower()
        for n, p in reg.items():  # explicit repo field — works without a local clone too
            if p.get("repo", "").lower() == want:
                return n
        for n, p in reg.items():  # fallback: the clone's origin, matched on the whole owner/name
            rc, url = git(ROOT / p["path"], "remote", "get-url", "origin")
            tail = url.strip().lower().removesuffix(".git").replace(":", "/").split("/")[-2:]
            if rc == 0 and "/".join(tail) == want:
                return n
        return None
    rc, common = git(Path.cwd(), "rev-parse", "--path-format=absolute", "--git-common-dir")
    if rc != 0:
        return None
    for n, p in reg.items():
        rc2, c2 = git(ROOT / p["path"], "rev-parse", "--path-format=absolute", "--git-common-dir")
        if rc2 == 0 and c2.strip() == common.strip():
            return n
    return None


def refresh(name, repo):
    """True = the last fetch attempt succeeded. Cached for a minute to avoid hitting the network all the time."""
    f = STATE / "fetch" / (name + ".json")
    st, now = jread(f), time.time()
    if now - st.get("attempt", 0) >= FETCH_CACHE:
        rc, _ = git(repo, "fetch", "--quiet", "origin", timeout=int(os.environ.get("CTX_FETCH_TIMEOUT", "12")))
        st["attempt"], st["last_ok"] = now, rc == 0
        if rc == 0:
            st["ok_ts"] = now
        jwrite(f, st)
    return bool(st.get("last_ok")), st.get("ok_ts")


def origin_ref(repo, branch=None):
    if branch:
        return "origin/" + branch if git(repo, "rev-parse", "--verify", "-q", "origin/" + branch)[0] == 0 else None
    rc, out = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    for ref in ([out.strip()] if rc == 0 and out.strip() else []) + ["origin/main", "origin/master"]:
        if git(repo, "rev-parse", "--verify", "-q", ref)[0] == 0:
            return ref
    return None


def blob(repo, ref, path):
    rc, out = git(repo, "rev-parse", "-q", "--verify", "%s:%s" % (ref, path))
    return out.strip() if rc == 0 else "MISSING"


def has_markers(repo, ref, path):
    rc, out = git(repo, "show", "%s:%s" % (ref, path))
    return rc == 0 and any(l.startswith("<<<<<<< ") for l in out.splitlines()) and \
        any(l.startswith(">>>>>>> ") for l in out.splitlines())


def count(repo, rng, path):
    rc, out = git(repo, "rev-list", "--count", rng, "--", path)
    return int(out.strip() or 0) if rc == 0 else 0


def evaluate(name, proj, slice_name, a):
    repo = ROOT / proj["path"]
    ev = proj.get("evidence", {})
    approved = [d for d in proj.get("approved", []) if ev.get(d)]  # no acceptance evidence — not approved
    noev = [d for d in proj.get("approved", []) if not ev.get(d)]
    slices = proj.get("slices", {})
    docs = slices.get(slice_name, approved) if slice_name else approved
    res = {"schema": 1, "agent": a.agent, "session": session_id(), "project": name,
           "slice": slice_name, "proposed": [x if isinstance(x, str) else x.get("path", "?") for x in proj.get("proposed", [])],
           "unknown": [x if isinstance(x, str) else x.get("path", "?") for x in proj.get("unknown", [])] + noev, "docs": docs, "notes": [],
           "conflicts": [], "changed": [], "version": None, "acked": None, "ts": int(time.time())}
    if noev:
        res["notes"].append("approved without acceptance evidence → UNKNOWN: " + ", ".join(noev))
    if not approved:  # nothing approved — nothing to block; independent tasks do not wait
        res.update(state="none", version="-")
        jwrite(STATE / "status" / ("%s__%s.json" % (agent_key(a).replace(":", "_"), name)), res)
        return res
    if git(repo, "rev-parse", "--git-dir")[0] != 0:
        res.update(state="unknown", notes=["no git repo at path " + proj["path"]])
        return res
    ok, ok_ts = refresh(name, repo)
    ref = origin_ref(repo, proj.get("branch"))
    if ref is None:
        res.update(state="unknown", notes=["origin is not configured or not fetched yet"])
        return res
    remote = {d: blob(repo, ref, d) for d in approved}
    res["version"] = hashlib.sha256("".join("%s:%s\n" % kv for kv in sorted(remote.items())).encode()).hexdigest()[:12]
    # per-document conflicts: markers, diverged local and remote history, manually declared ones
    bad = {}
    for d in approved:
        if has_markers(repo, ref, d) or has_markers(repo, "HEAD", d):
            bad[d] = "conflict markers in the text"
        elif count(repo, "HEAD..%s" % ref, d) and count(repo, "%s..HEAD" % ref, d):
            bad[d] = "local and remote edits have diverged"
    for c in proj.get("conflicts", []):
        for d in c.get("docs", []):
            bad.setdefault(d, c.get("note") or c.get("id", "declared conflict"))
    res["conflicts"] = [{"doc": d, "why": w} for d, w in bad.items()]
    mine = [d for d in docs if d in bad]
    # at review/merge the agent does not read the checkout's files (it may sit on a feature branch) — the version is origin, and it is confirmed by ack
    behind = [] if getattr(a, "point", None) in ("review", "merge", "ack") else [d for d in docs if count(repo, "HEAD..%s" % ref, d)]
    ahead = [d for d in docs if count(repo, "%s..HEAD" % ref, d)]
    acks = {}  # one ack file per agent: parallel agents never share a read-modify-write
    for f in (STATE / "ack" / name).glob("*.json"):
        d = jread(f)
        if d.get("key"):
            acks[d["key"]] = d
    ack = acks.get(agent_key(a), {})
    if getattr(a, "point", None) == "merge":  # merge is run by a script, not a reader: accept an ack from anyone
        # (at review the reviewer acknowledges the context personally — someone else's ack does not count)
        for k in sorted(acks, key=lambda k: acks[k].get("ts", 0), reverse=True):  # who acknowledged exactly this version
            if all(acks[k].get("files", {}).get(d) == remote[d] for d in docs):
                ack = acks[k]; break
    res["acked"] = ack.get("version")
    res["changed"] = [d for d in docs if ack.get("files", {}).get(d) != remote[d]]
    if ahead:
        res["notes"].append("local unpublished edits to approved documents: " + ", ".join(ahead))
    missing = [d for d in docs if remote[d] == "MISSING"]
    if missing and not mine:
        res["state"] = "unknown"
        res["notes"].append("approved document is missing on origin (registry path?): " + ", ".join(missing))
    elif mine:
        res["state"] = "conflict"
        res["notes"] += ["%s: %s" % (d, bad[d]) for d in mine]
    elif not ok:
        res["state"] = "stale" if ok_ts else "unknown"
        if ok_ts:
            res["notes"].append("last successful sync %d min ago" % ((time.time() - ok_ts) // 60))
    elif behind:
        res["state"] = "behind"
        res["notes"].append("update the copy (git pull) and check again: " + ", ".join(behind))
    elif res["changed"]:
        res["state"] = "changed"
    else:
        res["state"] = "fresh"
    # the project has a conflict, but this slice does not depend on it — report, do not block
    other = [c["doc"] for c in res["conflicts"] if c["doc"] not in docs]
    if other and res["state"] != "conflict":
        res["notes"].append("conflict outside this slice (does not block): " + ", ".join(other))
    jwrite(STATE / "status" / ("%s__%s.json" % (agent_key(a).replace(":", "_"), name)), res)
    return res


def line(r):
    v = r.get("version") or "—"
    s = "[%s] %s v=%s — %s" % (r["state"].upper(), r["project"], v, UA[r["state"]])
    if r["state"] == "changed":
        s += ": " + ", ".join(r["changed"])
    if r["state"] == "conflict":
        s += ": " + "; ".join(r["notes"])
    elif r["notes"]:
        s += " (" + "; ".join(r["notes"]) + ")"
    if r.get("proposed"):
        s += " · proposed (not in force): %d" % len(r["proposed"])
    if r.get("unknown"):
        s += " · UNKNOWN: %d" % len(r["unknown"])
    return s


def targets(a, reg):
    if getattr(a, "all", False):
        return list(reg)
    n = find_project(a, reg)
    return [n] if n else []


def cmd_check(a):
    reg = registry()
    names = targets(a, reg)
    rs = [evaluate(n, reg[n], None, a) for n in names]
    if a.hook:  # SessionStart: silent when everything is fresh; JSON systemMessage only
        bad = [r for r in rs if r["state"] != "fresh"]
        if bad:
            msg = "context: " + " | ".join(line(r) for r in bad) + \
                " — before a slice/review/merge: python3 ~/.harness/scripts/ctx-sync.py gate; to acknowledge: ctx-sync.py ack"
            print(json.dumps({"systemMessage": msg}, ensure_ascii=False))
        return 0
    if a.json:
        print(json.dumps(rs, ensure_ascii=False, indent=1))
    else:
        print("\n".join(line(r) for r in rs) or "project is not in the context registry — nothing to check")
    return 0


def cmd_ack(a):
    a.point = "ack"
    reg = registry()
    names = targets(a, reg)
    if not names:
        print("project is not in the registry"); return 2
    rc = 0
    for n in names:
        r = evaluate(n, reg[n], None, a)
        repo = ROOT / reg[n]["path"]
        ref = origin_ref(repo, reg[n].get("branch"))
        if r["state"] not in ("fresh", "changed"):
            print("NOT acknowledged — " + line(r)); rc = 20 if r["state"] != "conflict" else 30; continue
        files = {d: blob(repo, ref, d) for d in reg[n].get("approved", []) if reg[n].get("evidence", {}).get(d)}
        k = agent_key(a)
        jwrite(STATE / "ack" / n / (k.replace(":", "_").replace("/", "_") + ".json"),
               {"key": k, "version": r["version"], "files": files, "ts": int(time.time())})
        print("acknowledged %s v=%s (%s)" % (n, r["version"], agent_key(a)))
        evaluate(n, reg[n], None, a)
    return rc


def cmd_show(a):
    reg = registry()
    names = targets(a, reg)
    if not names:
        print("project is not in the registry"); return 2
    for n in names:
        a.point = "ack"
        r = evaluate(n, reg[n], None, a)
        repo = ROOT / reg[n]["path"]
        ref = origin_ref(repo, reg[n].get("branch"))
        print(line(r))
        for d in (r["changed"] if a.changed else r["docs"]):
            rc, out = git(repo, "show", "%s:%s" % (ref, d)) if ref else (1, "")
            print("\n===== %s @ %s =====\n%s" % (d, ref, out if rc == 0 else "(unreadable)"))
    return 0


def cmd_gate(a):
    reg = registry()
    n = find_project(a, reg)
    if not n:
        print("[N/A] project is not in the context registry — the gate does not apply"); return 0
    r = evaluate(n, reg[n], a.slice, a)
    print(line(r) + (" · slice " + a.slice if a.slice else ""))
    if a.point == "session":  # at session start we only report
        return 0
    return EXIT[r["state"]]


def cmd_status(a):
    rows = [jread(p) for p in sorted((STATE / "status").glob("*.json"))]
    rows = [r for r in rows if r]
    now = time.time()
    for r in rows:  # a record is a snapshot at check time; one older than STATUS_TTL is not the current state
        r["age_s"] = int(now - r.get("ts", 0))
        if r["age_s"] > STATUS_TTL and r.get("state") in ("fresh", "none"):
            r["state_at_check"], r["state"] = r["state"], "stale"
            r.setdefault("notes", []).append("record is older than %d min — check again" % (STATUS_TTL // 60))
    if a.json:
        print(json.dumps({"schema": 1, "statuses": rows}, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            print("%s/%s  %s" % (r["agent"], r["session"], line(r)))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["check", "ack", "gate", "status", "show"])
    p.add_argument("--project"); p.add_argument("--repo"); p.add_argument("--slice")
    p.add_argument("--point", choices=["session", "slice", "review", "merge"], default="slice")
    p.add_argument("--agent", default=detect_agent())
    p.add_argument("--all", action="store_true"); p.add_argument("--changed", action="store_true"); p.add_argument("--hook", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        return {"check": cmd_check, "ack": cmd_ack, "gate": cmd_gate, "status": cmd_status, "show": cmd_show}[a.cmd](a)
    except RegistryError as e:
        if a.cmd == "check" and getattr(a, "hook", False):  # only the session-start hook does not block
            print(json.dumps({"systemMessage": "context: [UNKNOWN] %s — gates block until this is fixed" % e}, ensure_ascii=False))
            return 0
        print("[UNKNOWN] %s" % e)
        return 0 if a.cmd in ("status",) or (a.cmd == "gate" and a.point == "session") else 20
    except Exception as e:  # a check must not crash the session; on failure the gate says "unknown", not "ok"
        print("ctx-sync: failure (%s)" % e, file=sys.stderr)
        return 20 if a.cmd in ("gate", "ack", "show") else 0


if __name__ == "__main__":
    sys.exit(main())
