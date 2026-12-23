import * as importedFs from "node:fs";
import { afterAll, afterEach, beforeAll, beforeEach, expect } from "vitest";

// A test may mock the module that `import` returns.
const fs = process.getBuiltinModule?.("node:fs") ?? importedFs;
const testFile = expect.getState().testPath;
const nameOf = ({ task }) => {
  const names = [task.name];
  for (let suite = task.suite; suite?.name && !suite.filepath; suite = suite.suite) {
    names.unshift(suite.name);
  }
  return names.join(" ");
};
