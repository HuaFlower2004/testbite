---
name: testbite
description: Checks whether tests would fail if the code were wrong, by breaking the code on purpose and running the tests against each change. Use it after writing or changing tests, before calling a task with tests done, and when asked whether tests are any good. Works for Python, JavaScript, TypeScript and Go.
allowed-tools: Bash({command} *)
---

# Tests that bite

A green suite says that the tests agree with the code. It does not say that they would notice a bug.
testbite makes small wrong versions of the code, one at a time, in a temporary copy, and reports the
ones that every test accepts. The working tree is never modified.

## The loop

1. Write the tests and make sure that they pass. testbite refuses to start on a red suite.
2. Run `{command} --agent`. It looks at the lines that differ from the main branch. To look at one
   file, name it: `{command} --agent src/pricing.py`. If a run takes long, add `--budget 90s`.
3. Work through the items:
   - `S` is a change that no test noticed. Write an assertion that fails with the change and passes
     without it. The `catch it` line names an input. When it shows a call with two outcomes, both
     versions really were called and really did differ.
   - `N` is code that no test executes. Add a test that gets there and checks the result.
   - `T` is a test that never failed for any change. If it has no assertion, give it one. If its
     assertion is about something that none of the changes touches, such as an input that has to
     stay as it is, leave it alone.
4. Run the command that the report prints at the end. It repeats only the open items.
5. Stop when nothing is left but changes that cannot matter, or after three rounds.

## Rules

- Change tests only. Never edit the source, reorder it or add `testbite: ignore` to make an item
  disappear.
- Take expected values from the specification, the documentation, the issue or your own reasoning.
  The report shows what the code does today, which is not always what it should do. If the two
  differ, you have found a bug: tell the user, and do not write a test that cements it.
- Assert on results that a caller can see. Do not count calls of mocks or read private state only to
  catch a change.
- Some changes make no difference to anybody, for example `>` instead of `>=` where both branches
  give the same value. Leave them and say why in one sentence. A score of 100% is not the goal.

## Afterwards

Tell the user the score before and after, which gaps you closed, and which items you left and why.
