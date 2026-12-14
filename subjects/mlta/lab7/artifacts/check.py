"""Интерпретатор формул первого порядка и конечные проверки."""
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMULAS = json.loads((ROOT / "artifacts/formulas.json").read_text())

def free(f, bound=frozenset()):
    op = f[0]
    if op == "atom":
        return set(f[2:]) - set(bound) - {"a", "b", "c"}
    if op == "all":
        return free(f[2], bound | {f[1]})
    return set().union(*(free(a, bound) for a in f[1:]))

def truth(f, domain, predicates, constants, env=None):
    env = {} if env is None else env
    op = f[0]
    if op == "atom":
        terms = tuple(env[t] if t in env else constants[t] for t in f[2:])
        return terms in predicates[f[1]]
    if op == "all":
        return all(truth(f[2], domain, predicates, constants, {**env, f[1]:x}) for x in domain)
    if op == "not":
        return not truth(f[1], domain, predicates, constants, env)
    a = truth(f[1], domain, predicates, constants, env)
    b = truth(f[2], domain, predicates, constants, env)
    return {"and": a and b, "imp": not a or b}[op]

def math(f):
    op = f[0]
    if op == "atom":
        return f[1] + "(" + ", ".join(f[2:]) + ")"
    if op == "all":
        return "∀" + f[1] + " " + math(f[2])
    if op == "not":
        return "¬" + math(f[1])
    return "(" + math(f[1]) + {"and":" ∧ ","imp":" ⊃ "}[op] + math(f[2]) + ")"

assert len(FORMULAS) == 6
# Проверяется связь с шестью исходными высказываниями третьей работы.
source = (ROOT.parent / "lab3/report/report.typ").read_text()
for row in FORMULAS:
    assert row["text"] in source, row["text"]
    assert not free(row["ast"]), row

counts = [0] * 6
for n in (1, 2):
    domain = range(n)
    for names, indices in (("PUHLS", (0,1)), ("MAVW", (2,3))):
        for bits in product((False, True), repeat=n*len(names)):
            predicates = {name: {(x,) for x in domain if bits[i*n+x]} for i,name in enumerate(names)}
            has = lambda name,x: (x,) in predicates[name]
            # Отдельные прямые условия на классы объектов.
            if indices == (0,1):
                expected = [not any(has("P",x) and has("U",x) and has("L",x) for x in domain),
                            not any(has("P",x) and has("H",x) and has("S",x) for x in domain)]
            else:
                expected = [all(not(has("M",x) and has("A",x)) or has("V",x) for x in domain),
                            not any(has("M",x) and not has("A",x) and has("W",x) for x in domain)]
            for i, wanted in zip(indices, expected):
                assert truth(FORMULAS[i]["ast"], domain, predicates, {}) == wanted, (i,bits)
                counts[i] += 1
    # Все тернарные отношения и унарные состояния на доменах 1 и 2;
    # все назначения констант, включая совпадающие денотаты.
    triples = list(product(domain, repeat=3))
    for relation_bits in product((False,True), repeat=len(triples)):
        relation = {t for t,yes in zip(triples, relation_bits) if yes}
        for state_bits in product((False,True), repeat=n):
            states = {(x,) for x in domain if state_bits[x]}
            predicates = {"G": relation, "E": states}
            for values in product(domain, repeat=3):
                constants = dict(zip("abc",values))
                assert truth(FORMULAS[4]["ast"],domain,predicates,constants) == (values in relation)
                assert truth(FORMULAS[5]["ast"],domain,predicates,constants) == ((constants["b"],) in states)
                counts[4] += 1
                counts[5] += 1

# Контрпримеры к типичным ошибкам: универсальное отрицание вместо
# условного, замена «не слышно» на «слышно», перестановка получателя.
assert truth(FORMULAS[0]["ast"], [0], {"P":{(0,)},"U":set(),"L":{(0,)}}, {})
assert not truth(FORMULAS[3]["ast"], [0], {"M":{(0,)},"A":set(),"W":{(0,)}}, {})
assert truth(FORMULAS[3]["ast"], [0], {"M":{(0,)},"A":{(0,)},"W":{(0,)}}, {})
assert not truth(FORMULAS[4]["ast"], [0,1,2], {"G":{(1,0,2)}}, {"a":0,"b":1,"c":2})

out = ROOT / "artifacts/verification"
out.mkdir(parents=True, exist_ok=True)
rendered = [{**row, "typst":math(row["ast"])} for row in FORMULAS]
(out / "formulas.json").write_text(json.dumps(rendered,ensure_ascii=False,indent=2)+"\n")
result = {"status":"passed", "formula_count":len(FORMULAS), "source_statements_matched":True,
          "free_variables":[], "domain_sizes":[1,2],
          "checks":[{"task":row["task"],"formula":math(row["ast"]),"interpretations_checked":n}
                    for row,n in zip(FORMULAS,counts)],
          "scope":"Конечные интерпретации и структура формул; соответствие смыслу русского текста проверяется отдельно вручную."}
(out / "results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(result,ensure_ascii=False,indent=2))
