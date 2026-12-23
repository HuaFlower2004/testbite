import { beforeEach, describe, expect, it } from "vitest";
import { backoff, label, Queue } from "./index.js";

describe("Queue", () => {
  let queue: Queue;
  beforeEach(() => {
    queue = new Queue();
  });

  it("runs due jobs", async () => {
    queue.push("a");
    queue.push("b", 50);
    const seen: string[] = [];
    const done = await queue.tick(10, async (id) => {
      seen.push(id);
    });
    expect(done).toEqual(["a"]);
    expect(seen).toEqual(["a"]);
    expect(queue.size).toBe(1);
  });

  it("refuses duplicates", () => {
    queue.push("a");
    expect(queue.push("a")).toBe(-1);
  });

  it("survives a failing handler", async () => {
    queue.push("a");
    await queue.tick(0, async () => {
      throw new Error("no");
    });
  });
});

it("backs off", () => {
  expect(backoff(1)).toBe(200);
  expect(backoff(20)).toBe(5000);
});

it("labels", () => {
  expect(label(2, "mail")).toBe("mail #2");
  expect(label(1)).toBeTruthy();
});
