// Loaded by every test file, before the code under test. `fs` and the hooks come from the header.
// Each test file appends to a log of its own, so that parallel workers never share one.
if (process.env.TESTBITE_EVENTS && !globalThis.__testbite) {
  const log = `${process.env.TESTBITE_EVENTS}.${process.pid}.${Math.random().toString(36).slice(2)}`;
  const emit = (event) => fs.appendFileSync(log, JSON.stringify(event) + "\n");
  const running = new Map(); // more than one with test.concurrent
  let outside = new Set();
  let loaded = false;

  globalThis.__testbite = (file, probe) => {
    const key = `${file}:${probe}`;
    if (running.size === 0) outside.add(key);
    else for (const seen of running.values()) seen.add(key);
  };

  const flush = (event) => {
    emit({ e: event, f: testFile, p: [...outside] });
    outside = new Set();
  };

  beforeAll(() => {
    if (!loaded) flush("loaded");
    loaded = true;
  });
  // Rest parameters, because jest waits for a callback when a hook declares a parameter.
  beforeEach((...context) => {
    const name = nameOf(...context);
    running.set(name, new Set());
    emit({ e: "start", f: testFile, t: name });
  });
  afterEach((...context) => {
    const name = nameOf(...context);
    emit({ e: "end", f: testFile, t: name, p: [...(running.get(name) ?? [])] });
    running.delete(name);
  });
  // Set-up and tear-down that tests share.
  afterAll(() => flush("shared"));
}
