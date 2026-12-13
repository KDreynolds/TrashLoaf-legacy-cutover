"""ProvePatch 0.2.2 • independent behavioral checks for two builds."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def parse(data):
    value = json.loads(data.decode("utf8"), object_pairs_hook=unique)
    canonical(value)
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(policy):
    if not isinstance(policy, dict) or set(policy) != {"version", "cases"} or canonical(policy["version"]) != "1":
        raise ValueError("expected version 1 and cases")
    cases = policy["cases"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("empty or invalid cases")
    seen = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"id", "input", "before", "after", "fault"}:
            raise ValueError("require id, input, before, after, fault")
        name = case["id"]
        if not isinstance(name, str) or not name.strip() or not name.isprintable() or name in seen:
            raise ValueError("invalid or duplicate id")
        seen.add(name)
        if canonical(case["after"]) == canonical(case["fault"]):
            raise ValueError("fault must differ from after")


def probe(command, payload, timeout):
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=out, stderr=subprocess.DEVNULL,
                                start_new_session=os.name == "posix")
        try:
            proc.communicate((canonical(payload) + "\n").encode(), timeout=timeout)
        except subprocess.TimeoutExpired:
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            proc.wait()
            raise ValueError("timeout")
        if proc.returncode:
            raise ValueError("exit %d" % proc.returncode)
        out.seek(0)
        data = out.read(1048577)
        if len(data) > 1048576:
            raise ValueError("output larger than 1 MiB")
        try:
            return parse(data)
        except (ValueError, RecursionError):
            raise ValueError("invalid JSON output") from None


def evaluate(case, commands, repeats, timeout):
    change = canonical(case["before"]) != canonical(case["after"])
    row = dict(id=case["id"], kind="change" if change else "preserve",
               expected={k: case[k] for k in commands}, actual={}, issues=[])
    for role, command in commands.items():
        samples = []
        row["actual"][role] = samples
        for _ in range(repeats):
            try:
                samples.append(probe(command, case["input"], timeout))
            except (OSError, ValueError) as e:
                row["issues"].append(role + " error: " + str(e))
                break
        else:
            if len(set(map(canonical, samples))) > 1:
                row["issues"].append(role + " unstable")
            elif canonical(samples[0]) != canonical(case[role]):
                row["issues"].append({"before": "baseline drift", "after": "missing change" if change else "regression",
                                      "fault": "fault not reproduced"}[role])
    row["passed"] = not row["issues"]
    return row


def command(raw):
    args = parse(raw.encode())
    if not isinstance(args, list) or not args or not all(isinstance(s, str) and "\0" not in s for s in args) or not args[0]:
        raise ValueError("commands must be JSON argument arrays")
    return args


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="ProvePatch 0.2.2")
    p.add_argument("policy", type=Path)
    for role in ("before", "after", "fault"):
        p.add_argument("--" + role, required=True, type=command, metavar='JSON_ARGV')
    p.add_argument("--pin", required=True, help="trusted SHA-256 of the contract file")
    p.add_argument("--repeat", type=int, default=2)
    p.add_argument("--timeout", type=float, default=5)
    p.add_argument("--out", type=Path, default=Path("evidence"))
    a = p.parse_args()
    if a.repeat < 2 or not math.isfinite(a.timeout) or a.timeout <= 0:
        p.error("repeat must be at least two and timeout positive")
    raw = a.policy.read_bytes()
    if digest(raw) != a.pin:
        p.error("contract digest mismatch")
    policy = parse(raw)
    validate(policy)
    commands = {k: getattr(a, k) for k in ("before", "after", "fault")}
    a.out.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(dir=a.out, prefix="run-")).resolve()
    started = time.time()
    rows = [evaluate(c, commands, a.repeat, a.timeout) for c in policy["cases"]]
    failures = sum(not r["passed"] for r in rows)
    report = dict(schema="provepatch/1", policy=a.pin, started=started, repeat=a.repeat,
                  commandHashes={k:digest(canonical(v).encode()) for k,v in commands.items()},
                  passed=not failures, cases=rows)
    suite = ET.Element("testsuite", name="ProvePatch", tests=str(len(rows)), failures=str(failures))
    for row in rows:
        print("PASS" if row["passed"] else "BLOCK", row["id"], ", ".join(row["issues"]))
        node = ET.SubElement(suite, "testcase", name=row["id"], classname=row["kind"])
        if row["issues"]:
            ET.SubElement(node, "failure", message=", ".join(row["issues"]))
    ET.ElementTree(suite).write(run / "junit.xml", encoding="utf-8", xml_declaration=True)
    (run / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(run)
    return int(bool(failures))


def cli():
    try:
        return main()
    except (OSError, ValueError, RecursionError) as exc:
        print("ProvePatch:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli())
