"""v3 byte-compat golden (T5): compile tests/golden/v3-template.json in check mode and normalise the output paths.

capture_v3.py ran this once against the pre-v4 plan.py (skill-pre-v4 snapshot) and wrote v3-golden.json;
test_saas_plan.GoldenTests compiles the same template with today's plan.py and compares."""
import json
import os
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "v3-template.json")
GOLDEN = os.path.join(HERE, "v3-golden.json")


def compile_template(P, **override):
    """(cmds, plan) of the template compiled with module P (render=False), top-level keys overridden."""
    with open(TEMPLATE, encoding="utf-8") as f:
        plan = json.load(f)
    plan.update(override)
    tmp = tempfile.mkdtemp(prefix="v3golden-")
    path = os.path.join(tmp, "plan.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plan, f)
    pl = P.Plan(path, out_dir=tmp)
    cmds, _ = P.compile_plan(pl, render=False)
    return normalise(cmds, tmp), pl


def normalise(cmds, base):
    keys = [base, base.replace("\\", "/"), json.dumps(base)[1:-1], json.dumps(base.replace("\\", "/"))[1:-1]]

    def fix(s):
        for k in keys:
            s = s.replace(k, "<OUT>")
        return s
    return json.loads(fix(json.dumps(cmds, ensure_ascii=False, sort_keys=True)))


def keyframes(cmds):
    """{bind: keyframes json string} of every `set @ptr:<bind>/keyframes`."""
    return {c["c"][1][5:-len("/keyframes")]: c["c"][2] for c in cmds
            if "c" in c and c["c"][0] == "set" and c["c"][1].startswith("@ptr:") and c["c"][1].endswith("/keyframes")}
