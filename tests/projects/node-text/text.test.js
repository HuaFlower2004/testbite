import assert from "node:assert/strict";
import { describe, it, test } from "node:test";
import { initials, parseSize, slug } from "./text.js";

describe("slug", () => {
  it("joins words", () => {
    assert.equal(slug("Hello World"), "hello-world");
  });

  it("is a string", () => {
    assert.equal(typeof slug("  A b  "), "string");
  });
});

test("initials", () => {
  assert.equal(initials("Ada Lovelace"), "AL");
});

test("sizes", async (t) => {
  await t.test("kilobytes", () => {
    assert.equal(parseSize('{"value": 2, "unit": "kb"}'), 2048);
  });
  await t.test("broken", () => {
    assert.ok(parseSize("nope"));
  });
});
