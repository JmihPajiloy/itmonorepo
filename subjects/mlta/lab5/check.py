import json
from itertools import product
from pathlib import Path


def implies(left, right):
    return not left or right


def prime_implicates(models):
    implicates = set()
    for signs in product((None, False, True), repeat=3):
        clause = frozenset(
            (index, sign) for index, sign in enumerate(signs) if sign is not None
        )
        if all(any(values[index] == sign for index, sign in clause) for values in models):
            implicates.add(clause)
    return {clause for clause in implicates if not any(other < clause for other in implicates)}


def main():
    rows = []
    false_f1 = set()
    false_f2 = set()
    models_f3 = []
    for values in product((False, True), repeat=3):
        p, q, r = values
        f1 = implies(not p and q, p == (not r))
        f2 = implies(p, q) or not (not q or r)
        f3 = implies(p, q) and implies(p, r) and (not q or not r)

        cnf = p or not q or r
        perfect_cnf = (not p or q or r) and (not p or q or not r)
        reduced_cnf = not p and (not q or not r)

        assert (f1, f2, f3) == (cnf, perfect_cnf, reduced_cnf), values
        if not f1:
            false_f1.add(values)
        if not f2:
            false_f2.add(values)
        if f3:
            models_f3.append(values)

        rows.append([int(value) for value in (*values, f1, cnf, f2, perfect_cnf, f3, reduced_cnf)])

    assert false_f1 == {(False, True, False)}
    assert false_f2 == {(True, False, False), (True, False, True)}
    assert prime_implicates(models_f3) == {
        frozenset({(0, False)}),  # ¬p
        frozenset({(1, False), (2, False)}),  # ¬q ∨ ¬r
    }

    output = Path(__file__).resolve().parent / "verification" / "truth-table.json"
    output.parent.mkdir(exist_ok=True)
    formatted_rows = ",\n  ".join(json.dumps(row) for row in rows)
    output.write_text(f"[\n  {formatted_rows}\n]\n", encoding="utf-8")
    print("Все три преобразования проверены на восьми наборах. Простые импликаты подтверждены.")


if __name__ == "__main__":
    main()
