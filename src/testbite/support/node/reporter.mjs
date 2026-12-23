// Turns the events of node:test into the JSON that vitest and jest write.
export default async function* report(source) {
  const files = new Map();
  const open = new Map(); // names of the suites and tests around the current one, per file
  for await (const { type, data } of source) {
    if (!data.file || typeof data.nesting !== "number") continue;
    const names = open.get(data.file) ?? [];
    open.set(data.file, names);
    if (type === "test:start") {
      names.length = data.nesting;
      names.push(data.name);
    } else if (type === "test:pass" || type === "test:fail") {
      if (data.details?.type === "suite") continue;
      const failed = type === "test:fail";
      const error = data.details?.error;
      const results = files.get(data.file) ?? [];
      files.set(data.file, results);
      results.push({
        fullName: [...names.slice(0, data.nesting), data.name].join(" > "),
        status: data.skip !== undefined || data.todo !== undefined ? "pending" : failed ? "failed" : "passed",
        duration: data.details?.duration_ms ?? 0,
        location: { line: data.line },
        failureMessages: failed ? [String(error?.cause?.stack ?? error?.cause ?? error)] : [],
      });
    }
  }
  yield JSON.stringify({
    testResults: [...files].map(([name, assertionResults]) => ({ name, assertionResults })),
  });
}
