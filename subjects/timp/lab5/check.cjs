"use strict";

const assert = require("node:assert/strict");
const { parsePermutation, parseColumns, transform } = require("./ciphers.js");

const fixed = parsePermutation("3 1 4 2");
assert.deepEqual(parsePermutation(" 3, 1, 4, 2 "), fixed);
assert.equal(parseColumns(" 5 "), 5);

const vectors = [
  ["fixed", fixed, "ABCDEFGH", "CADBGEHF"],
  ["fixed", fixed, "ABCDEFG", "CADBGEF"],
  ["fixed", parsePermutation("4 3 1 2"), "АБВ", "ВАБ"],
  ["fixed", fixed, "АБВАБГВААБ", "ВААБВБАГАБ"],
  ["table", 3, "ABCDEF", "ADBECF"],
  ["table", 5, "ABCDEFGHIKLMN", "AFLBGMCHNDIEK"],
  ["table", 4, "A🦔B!C", "AC🦔B!"],
  ["table", 50, "x", "x"],
];

for (const [algorithm, key, plain, encrypted] of vectors) {
  assert.equal(transform(plain, algorithm, key, "encrypt"), encrypted);
  assert.equal(transform(encrypted, algorithm, key, "decrypt"), plain);
}

const sample = "ААБВA\u0301🦔\t\r\n Ё!\uFEFF";
const blocks = [parsePermutation("2 1"), fixed, parsePermutation("12 7 1 5 3 11 9 6 2 4 8 10")];
for (const [algorithm, keys] of [["fixed", blocks], ["table", [2, 3, 5, 50]]]) {
  for (const key of keys) {
    for (let length = 1; length <= 100; length++) {
      const plain = Array.from(sample.repeat(10)).slice(0, length).join("");
      const encrypted = transform(plain, algorithm, key, "encrypt");
      assert.deepEqual(Array.from(encrypted).sort(), Array.from(plain).sort());
      assert.equal(transform(encrypted, algorithm, key, "decrypt"), plain);
    }
  }
}

for (const key of ["", "1", "1 1 3", "0 1 2", "2 4 1", "1,,2", "-1 2", "1.5 2", "1 2 3 4 5 6 7 8 9 10 11 12 13"]) {
  assert.throws(() => parsePermutation(key), Error);
}
for (const key of ["", "1", "51", "3.5", "2e1", "0", "-2"]) {
  assert.throws(() => parseColumns(key), Error);
}

console.log("Проверено: 8 контрольных пар, 700 обратных преобразований, сохранение состава текста и проверка ключей.");
