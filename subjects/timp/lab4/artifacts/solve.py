"""Восстановление пароля индивидуального LabReverse.exe без изменения файла."""

import argparse
import hashlib
import json
import string
import struct
from pathlib import Path


LAB_DIR = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = "cbac1d9a2fb42abf4f2cd940fcd0157cad19ea71499890fc5f70f0c0d9e7a054"


class PEImage:
    def __init__(self, path):
        self.data = path.read_bytes()
        pe_offset = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[:2] != b"MZ" or self.data[pe_offset:pe_offset + 4] != b"PE\0\0":
            raise ValueError("Ожидался файл PE")
        optional_header = pe_offset + 24
        self.image_base = struct.unpack_from("<I", self.data, optional_header + 28)[0]
        section_count = struct.unpack_from("<H", self.data, pe_offset + 6)[0]
        optional_size = struct.unpack_from("<H", self.data, pe_offset + 20)[0]
        section_table = optional_header + optional_size
        self.sections = []
        for index in range(section_count):
            entry = section_table + index * 40
            rva, raw_size, file_offset = struct.unpack_from("<III", self.data, entry + 12)
            self.sections.append((rva, raw_size, file_offset))

    def offset(self, address):
        rva = address - self.image_base
        for section_rva, raw_size, file_offset in self.sections:
            if section_rva <= rva < section_rva + raw_size:
                return file_offset + rva - section_rva
        raise ValueError(f"Адрес {address:#x} отсутствует в секциях файла")

    def read(self, address, size):
        offset = self.offset(address)
        return self.data[offset:offset + size]

    def c_string(self, address):
        offset = self.offset(address)
        end = self.data.index(b"\0", offset)
        return self.data[offset:end]


def transform(password, salt):
    """Эквивалент восьми итераций обработчика Button1Click."""
    return bytes((ord(char) - 0x30) ^ (ord(key) - 0x30)
                 for char, key in zip(password, salt))


def program_bits(value):
    """Строковое двоичное преобразование из обработчика, включая случай нуля."""
    digits = "00000000" if value == 0 else ""
    while value > 1:
        digits += str(value % 2)
        value //= 2
    digits += "1"
    padded = list("00000000")
    for source_index in range(7, -1, -1):
        if source_index < len(digits):
            padded[7 - source_index] = digits[source_index]
    return "".join(padded)


def recover(executable):
    image = PEImage(executable)
    digest = hashlib.sha256(image.data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError("SHA-256 отличается от исследованного индивидуального файла")

    # FormShow передаёт эту строку в Edit2.Text.
    assert image.read(0x404453, 5) == bytes.fromhex("68 41 d3 65 00")
    salt = image.c_string(0x65D341).decode("ascii")
    # Конструктор записывает эту константу в глобальную строку 0x669638.
    assert image.read(0x40317E, 5) == bytes.fromhex("68 9d d2 65 00")
    target = image.c_string(0x65D29D)
    # Button1Click сравнивает вычисленную строку именно с 0x669638.
    assert image.read(0x40403E, 10) == bytes.fromhex("68 38 96 66 00 68 20 d2 65 00")
    assert len(salt) == len(target) == 8

    password = "".join(chr((value ^ (ord(key) - 0x30)) + 0x30)
                       for value, key in zip(target, salt))
    assert all(char in string.ascii_lowercase + string.digits for char in password)
    assert transform(password, salt) == target

    # Для каждой позиции проверяем единственность решения в алфавите задания.
    alphabet = string.ascii_lowercase + string.digits
    candidates = ["".join(char for char in alphabet
                         if transform(char, key) == bytes([value]))
                  for key, value in zip(salt, target)]
    assert candidates == list(password)
    mutations_rejected = sum(
        transform(password[:index] + char + password[index + 1:], salt) != target
        for index, original in enumerate(password)
        for char in alphabet if char != original
    )
    assert mutations_rejected == 8 * 35

    # Сопоставляем упрощённый XOR со строковыми операциями дизассемблера.
    bit_pairs_checked = 0
    for char in alphabet:
        for key in alphabet:
            left = program_bits(ord(char) - 48)
            right = program_bits(ord(key) - 48)
            bits = "".join("0" if a == b else "1" for a, b in zip(left, right))
            assert int(bits, 2) == transform(char, key)[0]
            bit_pairs_checked += 1

    trace = [
        {"position": index, "salt": key, "salt_minus_48": ord(key) - 48,
         "target_hex": f"{value:02x}", "password_minus_48": ord(char) - 48,
         "password": char}
        for index, (key, value, char) in enumerate(zip(salt, target, password), 1)
    ]
    return {
        "sha256": digest,
        "file_size": len(image.data),
        "salt": salt,
        "salt_va": "0x65d341",
        "salt_file_offset": f"{image.offset(0x65D341):#x}",
        "target_hex": target.hex(" "),
        "target_va": "0x65d29d",
        "target_file_offset": f"{image.offset(0x65D29D):#x}",
        "password": password,
        "forward_matches": transform(password, salt) == target,
        "unique_in_assignment_alphabet": candidates == list(password),
        "single_character_mutations_rejected": mutations_rejected,
        "bit_string_pairs_checked": bit_pairs_checked,
        "trace": trace,
        "verification_kind": "static reconstruction and Python model",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=LAB_DIR / "task/LabReverse.exe")
    parser.add_argument("--json", type=Path, help="Сохранить результат проверки в JSON")
    args = parser.parse_args()
    result = recover(args.exe)
    print(f"SHA-256   {result['sha256']}")
    print(f"Соль      {result['salt']}")
    print(f"Эталон    {result['target_hex']}")
    print(f"Пароль    {result['password']}")
    print("Позиция  Соль  Код-48  Эталон  XOR  Пароль")
    for row in result["trace"]:
        print(f"{row['position']:7}  {row['salt']:4}  {row['salt_minus_48']:6}  "
              f"{row['target_hex']:6}  {row['password_minus_48']:3}  {row['password']}")
    print("Прямое преобразование совпало с эталоном.")
    print("В каждой позиции найден единственный символ из [a-z0-9].")
    print("Отклонены 280 односимвольных замен в модели проверки.")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
