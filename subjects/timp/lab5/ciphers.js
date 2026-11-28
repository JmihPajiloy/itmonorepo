"use strict";

const Ciphers = (() => {
  function parsePermutation(key) {
    const trimmed = key.trim();
    if (!/^\d+(?:(?:\s*,\s*|\s+)\d+)*$/.test(trimmed)) {
      throw new Error("Введите позиции через пробел или запятую, например 3 1 4 2.");
    }
    const positions = trimmed.split(/[\s,]+/).map(Number);
    const size = positions.length;
    if (size < 2 || size > 12) {
      throw new Error("Ключ должен содержать от 2 до 12 позиций.");
    }
    if (new Set(positions).size !== size || positions.some(position => position < 1 || position > size)) {
      throw new Error(`Укажите каждую позицию от 1 до ${size} ровно один раз.`);
    }
    return positions.map(position => position - 1);
  }

  function parseColumns(key) {
    const width = /^\d+$/.test(key.trim()) ? Number(key) : 0;
    if (width < 2 || width > 50) {
      throw new Error("Введите целое число столбцов от 2 до 50.");
    }
    return width;
  }

  function* blockOrder(length, positions) {
    const size = positions.length;
    const fullLength = length - length % size;
    for (let offset = 0; offset < fullLength; offset += size) {
      for (const position of positions) {
        yield offset + position;
      }
    }
    for (const position of positions) {
      if (position < length - fullLength) {
        yield fullLength + position;
      }
    }
  }

  function* tableOrder(length, width) {
    for (let column = 0; column < Math.min(width, length); column++) {
      for (let position = column; position < length; position += width) {
        yield position;
      }
    }
  }

  function transform(text, algorithm, key, mode) {
    const symbols = Array.from(text);
    const result = new Array(symbols.length);
    const order = algorithm === "fixed"
      ? blockOrder(symbols.length, key)
      : tableOrder(symbols.length, key);

    let index = 0;
    for (const position of order) {
      if (mode === "encrypt") {
        result[index] = symbols[position];
      } else {
        result[position] = symbols[index];
      }
      index++;
    }
    return result.join("");
  }

  return { parsePermutation, parseColumns, transform };
})();

if (typeof module !== "undefined") {
  module.exports = Ciphers;
}
