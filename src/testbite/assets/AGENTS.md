## Tests

After writing or changing tests, check that they would notice a bug: run `{command} --agent`. It
breaks the changed code in small ways, in a temporary copy, and lists the changes that no test
notices (`S`), code that no test executes (`N`) and tests that never failed (`T`).

- Strengthen the tests until each item is caught, then run the command printed at the end.
- Change tests only, never the source, and assert what the code should do rather than what it does.
  If the two differ, report the bug.
- Leave changes that cannot affect behaviour, and say which ones. Stop after three rounds.
