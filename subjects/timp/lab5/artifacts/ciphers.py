"""Фиксированная и простая табличная перестановки."""

import re


def parse_permutation(key):
    key = key.strip()
    if not re.fullmatch(r"[0-9]+(?:(?:\s*,\s*|\s+)[0-9]+)*", key):
        raise ValueError("Введите позиции через пробел или запятую, например 3 1 4 2.")
    parts = re.split(r"[\s,]+", key)
    size = len(parts)
    if not 2 <= size <= 12:
        raise ValueError("Ключ должен содержать от 2 до 12 позиций.")
    positions = [bounded_number(part) for part in parts]
    if set(positions) != set(range(1, size + 1)):
        raise ValueError(f"Укажите каждую позицию от 1 до {size} ровно один раз.")
    return [position - 1 for position in positions]


def parse_columns(key):
    key = key.strip()
    width = bounded_number(key) if re.fullmatch(r"[0-9]+", key) else 0
    if not 2 <= width <= 50:
        raise ValueError("Введите целое число столбцов от 2 до 50.")
    return width


def bounded_number(digits):
    # Допустимые ключи содержат только одно- или двузначные числа.
    digits = digits.lstrip("0")
    return int(digits) if 1 <= len(digits) <= 2 else 0


def block_order(length, positions):
    size = len(positions)
    full_length = length - length % size
    for offset in range(0, full_length, size):
        for position in positions:
            yield offset + position
    for position in positions:
        if position < length - full_length:
            yield full_length + position


def table_order(length, width):
    for column in range(min(width, length)):
        yield from range(column, length, width)


def transform(text, algorithm, key, mode):
    order = block_order(len(text), key) if algorithm == "fixed" else table_order(len(text), key)
    if mode == "encrypt":
        return "".join(text[position] for position in order)
    result = [""] * len(text)
    for index, position in enumerate(order):
        result[position] = text[index]
    return "".join(result)
