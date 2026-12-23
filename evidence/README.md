# Evidence

Every number in the main README comes from a script in this folder, and the raw results are here as
well. All of it ran on a Windows 11 laptop with 16 cores and 16 GB of memory that was busy with other
work at the same time. That makes the times longer than they have to be. It does not change what is
caught and what survives.

| Question | Script | Raw results |
| --- | --- | --- |
| Do tests notice bugs when a model writes them, and does the report help? | `study.py`, `summarize.py` | `suites/` |
| Does testbite find the same gaps as other tools? | `compare/compare.py` | `compare/results.json` |
| How long does it take for a commit of a real project? | `speed.py` | `speed.json` |

## Tests written by models

**Setup.** 14 small modules from released packages, copied without changes (see
[modules](modules)). For each of them Claude Haiku 5.5 and Claude Sonnet 5.6 wrote four suites with
`claude -p`, without any tools and in one answer:

- *plain*: "Write a pytest test suite for the Python module below." That is all it says about the
  tests.
- *careful*: the same, plus "The suite has to protect the code: when somebody introduces a bug later,
  a test should fail."
- *again*: the model gets its plain suite back, hears that no test notices some small wrong versions
  of the module, and is asked for a better suite.
- *report*: the same as *again*, plus the output of `testbite --agent --max 0`.

A suite that failed on the original code went back up to two times with the output of pytest. The exact
prompts are in `study.py`.

<!-- study -->
<!-- /study -->

**What to keep in mind.**

- One suite per module, model and request. A second try would give other numbers, so a difference of
  a few points means nothing.
- The modules are small and pure, and models have probably seen them and their tests in training. This
  is the easy case. Code with a database, a clock or a network behind it is harder to test.
- *report* is measured with the same changes that the report lists. It shows that a model can act on
  the report. It does not show that the suite has become good at everything else.
- Some survivors cannot be caught by any test. Nobody has sorted them out by hand, so even a perfect
  suite would stay below 100% for some modules.
- An agent in a real session can run its tests and look at the coverage. These models could not.
