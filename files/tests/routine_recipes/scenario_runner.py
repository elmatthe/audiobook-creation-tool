"""A reviewed synthetic stand-in for a qualification scenario's runner (v0.8.2 Phase 1A-1 R2 positive recipe "scenario-runner").

It stands in for one of four exact scenario runner paths in a synthetic gate tree. It records the arguments it actually
receives. Everything beyond the fixed scenario steps (invocation, progress, identity, runs, verdict, exit) comes from
``scenario.json`` beside it as data in a closed vocabulary. No code is formatted into this file.

``scenario.json``: {"runs": int, "verdict": null | str | object, "code": int, "before": [operation, ...]}. An operation is
one of: ["unlink", <file in the scenario's output folder>]; ["write", <file in the output folder>, <text>];
["write-identity", <scenario>, <head or null for the measured HEAD>]; ["write-verdict", <object>]; ["touch", <path in the
tree>]; ["write-path", <path in the tree>, <text>]; ["sleep", <seconds, at most 300>]; ["sleeper", <pid file in the tree>]
(a Python child that sleeps 120 s, left behind on purpose); ["admission-probe", <effect>, <checkout-relative entrypoint>]
(v0.8.2 Phase 9B-2: this tree's own ``helpers/admission.py`` judges whether this process is inside an admitted stage that
permits the effect for the entrypoint; the problems it names are appended to ``admission-probe.json``; it starts nothing).
"""
import json
import subprocess
import sys
import time
from pathlib import Path

script = Path(__file__).resolve()
runner = script.relative_to(script.parents[1]).as_posix()
scenario = {
    "scaling/qualify.py": "m4b-scaling",
    "qualification/edge_low_memory.py": "edge-low-memory",
    "qualification/optional_engines.py": "optional-engines",
    "qualification/fresh_windows.py": "fresh-windows",
}[runner]
out = Path(sys.argv[sys.argv.index("--out") + 1])
data = json.loads(script.with_name("scenario.json").read_text(encoding="utf-8"))
out.mkdir(parents=True)
(out / "invocation.json").write_text(json.dumps({"runner": runner, "argv": sys.argv[1:]}),
                                     encoding="utf-8")
(out / "progress.log").write_text("started\n")
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
(out / "identity.json").write_text(json.dumps({"scenario": scenario, "head": head}))
(out / "runs.json").write_text(json.dumps([{"label": f"run-{n}"} for n in range(data["runs"])]))
for operation in data["before"]:
    kind, *args = operation
    if kind == "unlink":
        (out / args[0]).unlink()
    elif kind == "write":
        (out / args[0]).write_text(args[1])
    elif kind == "write-identity":
        (out / "identity.json").write_text(json.dumps({"scenario": args[0], "head": head if args[1] is None else args[1]}))
    elif kind == "write-verdict":
        (out / "verdict.json").write_text(json.dumps(args[0]))
    elif kind == "touch":
        Path(args[0]).write_text("x")
    elif kind == "write-path":
        Path(args[0]).write_text(args[1])
    elif kind == "sleep":
        time.sleep(args[0])
    elif kind == "sleeper":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        Path(args[0]).write_text(str(child.pid), encoding="ascii")
    elif kind == "admission-probe":
        import importlib.util

        spec = importlib.util.spec_from_file_location("probe_context", Path(__file__).resolve().parents[1] / "helpers" /
                                                      "routine_context.py")
        context = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(context)
        problems = context.admission_module().stage_problems(args[0], entry=args[1])
        probes = out / "admission-probe.json"
        found = json.loads(probes.read_text()) if probes.exists() else []
        probes.write_text(json.dumps([*found, {"effect": args[0], "entry": args[1], "problems": problems}]))
    else:
        raise ValueError(f"unknown scenario recipe operation: {kind!r}")
verdict = data["verdict"]
if isinstance(verdict, str):
    (out / "verdict.json").write_text(verdict)
elif verdict is not None:
    (out / "verdict.json").write_text(json.dumps(verdict))
sys.exit(data["code"])
