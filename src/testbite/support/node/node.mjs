import * as fs from "node:fs";
import { after as afterAll, afterEach, before as beforeAll, beforeEach } from "node:test";

const testFile = process.argv[1];
const nameOf = (context) => context.fullName ?? context.name;
