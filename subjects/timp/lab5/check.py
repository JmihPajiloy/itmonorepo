"""Контрольные пары, обратимость и проверка ключей без запуска интерфейса."""

import unittest

from ciphers import parse_columns, parse_permutation, transform


FIXED = parse_permutation("3 1 4 2")


class CiphersTest(unittest.TestCase):
    def test_control_vectors(self):
        vectors = (
            ("fixed", FIXED, "ABCDEFGH", "CADBGEHF"),
            ("fixed", FIXED, "ABCDEFG", "CADBGEF"),
            ("fixed", parse_permutation("4 3 1 2"), "АБВ", "ВАБ"),
            ("fixed", FIXED, "АБВАБГВААБ", "ВААБВБАГАБ"),
            ("table", 3, "ABCDEF", "ADBECF"),
            ("table", 5, "ABCDEFGHIKLMN", "AFLBGMCHNDIEK"),
            ("table", 4, "A🦔B!C", "AC🦔B!"),
            ("table", 50, "x", "x"),
        )
        for algorithm, key, plain, encrypted in vectors:
            with self.subTest(algorithm=algorithm, plain=plain):
                self.assertEqual(transform(plain, algorithm, key, "encrypt"), encrypted)
                self.assertEqual(transform(encrypted, algorithm, key, "decrypt"), plain)

    def test_round_trips(self):
        sample = "ААБВA\u0301🦔\t\r\n Ё!\uFEFF\0" * 10
        blocks = (parse_permutation("2 1"), FIXED, parse_permutation("12 7 1 5 3 11 9 6 2 4 8 10"))
        for algorithm, keys in (("fixed", blocks), ("table", (2, 3, 5, 50))):
            for key in keys:
                for length in range(1, 101):
                    with self.subTest(algorithm=algorithm, key=key, length=length):
                        plain = sample[:length]
                        encrypted = transform(plain, algorithm, key, "encrypt")
                        self.assertCountEqual(encrypted, plain)
                        self.assertEqual(transform(encrypted, algorithm, key, "decrypt"), plain)

    def test_keys(self):
        self.assertEqual(parse_permutation(" 3, 1, 4, 2 "), FIXED)
        self.assertEqual(parse_columns(" 5 "), 5)
        for key in ("", "1", "1 1 3", "0 1 2", "2 4 1", "1,,2", "-1 2", "1.5 2",
                    "1 2 3 4 5 6 7 8 9 10 11 12 13", "1 " + "9" * 5000):
            with self.subTest(parser="permutation", key=key[:50]), self.assertRaises(ValueError):
                parse_permutation(key)
        for key in ("", "1", "51", "3.5", "2e1", "0", "-2", "9" * 5000):
            with self.subTest(parser="columns", key=key[:50]), self.assertRaises(ValueError):
                parse_columns(key)


if __name__ == "__main__":
    unittest.main(verbosity=2)
