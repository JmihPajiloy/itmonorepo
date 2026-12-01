import json
from itertools import product
from pathlib import Path


def implies(premise, consequence):
    return not premise or consequence


def main():
    rows = []
    true_values = set()
    for p, q, r in product((True, False), repeat=3):
        first_consequence = q and not r
        second_consequence = not q and r
        a = implies(not p, first_consequence)
        b = implies(p, second_consequence)
        formula = a and b

        assert formula == (p == r and p != q), (p, q, r)
        if formula:
            true_values.add((p, q, r))

        row = (p, q, r, first_consequence, second_consequence, a, b, formula)
        rows.append(["И" if value else "Л" for value in row])

    assert true_values == {(True, False, True), (False, True, False)}
    output = Path(__file__).resolve().parent / "verification" / "truth-table.json"
    output.parent.mkdir(exist_ok=True)
    formatted_rows = ",\n  ".join(json.dumps(row, ensure_ascii=False) for row in rows)
    output.write_text(f"[\n  {formatted_rows}\n]\n", encoding="utf-8")
    print("Проверены все 8 наборов. Формула истинна на 2 наборах и ложна на 6.")


if __name__ == "__main__":
    main()
