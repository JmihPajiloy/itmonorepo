"""Проверка правил секвенциального вывода и таблицы истинности."""
import json
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "artifacts/proof.json").read_text())

def freeze(x):
    return tuple(map(freeze, x)) if isinstance(x, list) else x

def value(f, env):
    if isinstance(f, str):
        return env[f]
    op, a, b = f
    x, y = value(a, env), value(b, env)
    return {"and": x and y, "or": x or y, "imp": (not x) or y}[op]

def math(f):
    if isinstance(f, str):
        return f
    op, a, b = f
    return "(" + math(a) + {"and": " ∧ ", "or": " ∨ ", "imp": " ⊃ "}[op] + math(b) + ")"

aliases = {freeze(v): k for k, v in DATA["aliases"].items()}
checked, rendered = [], []
rule_names = {"id": "Тождество", "andE": "УК", "impE": "УИ", "orE": "УД", "impI": "ВИ", "orI": "ВД", "andI": "ВК"}
for number, node in enumerate(DATA["nodes"], 1):
    f, rule = freeze(node["formula"]), node["rule"]
    refs = node["refs"]
    assert all(1 <= i < number for i in refs), (number, "forward reference")
    source = [checked[i-1] for i in refs]
    if rule == "id":
        assert not source
        context = frozenset([f])
    elif rule == "andE":
        assert len(source) == 1 and source[0][1][0] == "and"
        assert f == source[0][1][1 + node["side"]]
        context = source[0][0]
    elif rule == "orI":
        assert len(source) == 1 and f[0] == "or"
        assert f[1 + node["side"]] == source[0][1]
        context = source[0][0]
    elif rule == "impE":
        assert len(source) == 2
        assert source[0][1] == ("imp", source[1][1], f)
        context = source[0][0] | source[1][0]
    elif rule == "impI":
        assert len(source) == 1
        assumption = freeze(node["discharge"])
        assert assumption in source[0][0]
        assert f == ("imp", assumption, source[0][1])
        context = source[0][0] - {assumption}
    elif rule == "orE":
        assert len(source) == 3
        left, right = freeze(node["left"]), freeze(node["right"])
        assert source[0][1] == ("or", left, right)
        assert source[1][1] == source[2][1] == f
        assert left in source[1][0] and right in source[2][0]
        context = source[0][0] | (source[1][0] - {left}) | (source[2][0] - {right})
    elif rule == "andI":
        assert len(source) == 2 and f == ("and", source[0][1], source[1][1])
        context = source[0][0] | source[1][0]
    else:
        raise AssertionError(rule)
    # Независимая семантическая проверка каждой полученной секвенции.
    for bits in product((False, True), repeat=3):
        env = dict(zip("pqr", bits))
        assert not all(value(c, env) for c in context) or value(f, env), number
    checked.append((context, f))
    ctx = sorted((aliases.get(c, math(c)) for c in context))
    text = ", ".join(ctx) + " ⊢ " + math(f)
    note = rule_names[rule]
    if refs:
        note += ", " + ", ".join(map(str, refs))
    if rule == "impI":
        note += "; снято " + math(assumption)
    if rule == "orE":
        note += "; сняты T, C"
    rendered.append({"number": number, "sequent": text, "reason": note})

A, B = (freeze(DATA["aliases"][x]) for x in ("A", "B"))
C = ("imp", "q", "r")
conclusions = [("imp", "p", "q"), C, ("imp", "p", "r")]
rows = []
for bits in product((False, True), repeat=3):
    env = dict(zip("pqr", bits))
    a, b = value(A, env), value(B, env)
    cs = [value(f, env) for f in conclusions]
    assert not (a and b) or all(cs)
    assert b == value(C, env)
    assert not a or b
    assert a == (cs[0] and cs[1])
    rows.append([*map(int, bits), int(a), int(b), *map(int, cs)])

logical_steps = sum(n["rule"] != "id" for n in DATA["nodes"])
assert logical_steps >= 5
assert checked[-1][0] == frozenset([A,B])
assert checked[-1][1] == ("and", conclusions[0], conclusions[1])
# Негативная проверка: p, q и r не следуют безусловно из обеих посылок.
for atom in "pqr":
    assert any(value(A, e) and value(B, e) and not e[atom]
               for bits in product((False,True), repeat=3)
               for e in [dict(zip("pqr",bits))])
result = {"status": "passed", "proof_lines": len(checked), "logical_rule_applications": logical_steps,
          "valuations": len(rows), "F2_equivalent_to_q_implies_r": True, "F1_entails_F2": True,
          "conclusions": [math(f) for f in conclusions], "proof": rendered, "truth_table": rows}
out = ROOT / "artifacts/verification"
out.mkdir(parents=True, exist_ok=True)
(out / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({k:v for k,v in result.items() if k not in ("proof","truth_table")}, ensure_ascii=False, indent=2))
