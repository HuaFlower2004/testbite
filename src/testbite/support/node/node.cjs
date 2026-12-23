const fs = require("node:fs");
const { after: afterAll, afterEach, before: beforeAll, beforeEach } = require("node:test");

const testFile = process.argv[1];
const nameOf = (context) => context.fullName ?? context.name;
