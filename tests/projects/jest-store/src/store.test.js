/** @jest-environment node */
const { add, subscribe, total } = require("./store");

describe("store", () => {
  test("adds an item and tells listeners", () => {
    const seen = [];
    const stop = subscribe((state) => seen.push(state.items.length));
    expect(add({ sku: "a", price: 2 })).toBe(1);
    stop();
    expect(seen).toEqual([1]);
  });

  test("rejects items without a price", () => {
    expect(() => add({ sku: "b" })).toThrow(TypeError);
  });

  test("adds the same item twice", () => {
    add({ sku: "c", price: 1 });
    add({ sku: "c", price: 1 });
  });
});

test("totals", () => {
  expect(total([{ price: 10, qty: 2 }], 0)).toBe(20);
  expect(total([])).toBe(0);
});
