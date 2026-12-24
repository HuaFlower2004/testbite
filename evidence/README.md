# Evidence

Every number in the main README comes from a script in this folder, and the raw results are here as
well. All of it ran on a Windows 11 laptop with 16 cores and 16 GB of memory that was busy with other
work at the same time. That makes the times longer than they have to be. It does not change what is
caught and what survives.

| Question | Script | Raw results |
| --- | --- | --- |
| Do tests notice bugs when a model writes them, and does the report help? | `study.py` | `suites/` |
| Does testbite find the same gaps as other tools? | `compare/compare.py`, `compare/gaps.py` | `compare/results.json` |
| How long does it take for a commit of a real project? | `speed.py` | `speed.json` |

`summarize.py` turns the raw results into the tables on this page and in the main README, and a test
checks that they fit together.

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

A suite that failed on the original code went back with the output of pytest. That happened to 16 of
the 112 suites, and all of them passed after one repair. The exact prompts are in `study.py`, and
`suites/calls.json` lists all 140 calls.

One answer of Haiku (*again*, `intranges.py`) allocated memory without end on the original code and
filled the machine, because the study had no memory limit then. That suite and three others that were
checked at the same time were thrown away and written again, within the limits that testbite now has
for everything. The calls for them are marked as discarded.

**Results**, as the mean over the 14 modules:

<!-- study -->

| Written by | Suite | Tests | Line coverage | Bite score | Changes caught |
| --- | --- | --- | --- | --- | --- |
| Haiku | asked for a test suite | 1360 | 99.9% | 91.1% | 819 of 920 |
| Haiku | asked for a suite that fails when somebody introduces a bug | 1829 | 99.8% | 91.5% | 823 of 920 |
| Haiku | the first suite, improved without a report | 2405 | 99.9% | 93.5% | 846 of 920 |
| Haiku | the first suite, improved with the report of testbite | 1473 | 99.9% | 96.2% | 885 of 920 |
| Sonnet | asked for a test suite | 1491 | 99.9% | 92.2% | 838 of 920 |
| Sonnet | asked for a suite that fails when somebody introduces a bug | 2290 | 99.9% | 94.4% | 856 of 920 |
| Sonnet | the first suite, improved without a report | 2279 | 99.9% | 95.8% | 868 of 920 |
| Sonnet | the first suite, improved with the report of testbite | 1553 | 99.9% | 96.3% | 890 of 920 |

<!-- /study -->

Every module, with the bite score of each suite:

<!-- details -->

| Module | Model | Tests | Coverage | plain | careful | again | report |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `dicttoolz.py` | haiku | 84 | 100.0% | 89% | 92% | 94% | 95% |
| `dicttoolz.py` | sonnet | 98 | 100.0% | 94% | 94% | 95% | 94% |
| `dotenv_parser.py` | haiku | 96 | 100.0% | 98% | 95% | 98% | 98% |
| `dotenv_parser.py` | sonnet | 117 | 100.0% | 98% | 98% | 98% | 98% |
| `inflection.py` | haiku | 207 | 98.9% | 73% | 73% | 79% | 94% |
| `inflection.py` | sonnet | 171 | 98.9% | 80% | 81% | 86% | 99% |
| `intranges.py` | haiku | 65 | 100.0% | 95% | 95% | 97% | 95% |
| `intranges.py` | sonnet | 97 | 100.0% | 95% | 95% | 95% | 95% |
| `iso8601.py` | haiku | 70 | 100.0% | 93% | 93% | 93% | 96% |
| `iso8601.py` | sonnet | 105 | 100.0% | 89% | 93% | 96% | 96% |
| `keys.py` | haiku | 57 | 100.0% | 100% | 100% | 100% | 100% |
| `keys.py` | sonnet | 95 | 100.0% | 100% | 100% | 100% | 100% |
| `mathutils.py` | haiku | 133 | 100.0% | 97% | 98% | 97% | 99% |
| `mathutils.py` | sonnet | 121 | 100.0% | 98% | 97% | 98% | 99% |
| `mergedeep.py` | haiku | 63 | 100.0% | 79% | 81% | 89% | 100% |
| `mergedeep.py` | sonnet | 122 | 100.0% | 85% | 98% | 100% | 100% |
| `roman_numerals.py` | haiku | 136 | 100.0% | 90% | 89% | 92% | 93% |
| `roman_numerals.py` | sonnet | 110 | 100.0% | 93% | 93% | 93% | 93% |
| `shortuuid.py` | haiku | 100 | 100.0% | 97% | 97% | 97% | 98% |
| `shortuuid.py` | sonnet | 78 | 100.0% | 98% | 98% | 98% | 98% |
| `stringcase.py` | haiku | 133 | 100.0% | 94% | 94% | 94% | 94% |
| `stringcase.py` | sonnet | 115 | 100.0% | 94% | 94% | 94% | 94% |
| `timeparse.py` | haiku | 98 | 100.0% | 88% | 92% | 93% | 97% |
| `timeparse.py` | sonnet | 173 | 100.0% | 84% | 93% | 93% | 95% |
| `toposort.py` | haiku | 76 | 99.1% | 93% | 93% | 96% | 96% |
| `toposort.py` | sonnet | 47 | 99.1% | 93% | 96% | 93% | 96% |
| `wait_gen.py` | haiku | 42 | 100.0% | 89% | 89% | 89% | 89% |
| `wait_gen.py` | sonnet | 42 | 100.0% | 89% | 89% | 100% | 89% |

<!-- /details -->

What the hints at the survivors of the first suites were worth. "Caught later" means that the second
or the third suite did catch a change that testbite had called possibly equivalent:

<!-- survivors -->

| Model | Survivors | With a counterexample | Maybe equivalent | Of these, caught later |
| --- | --- | --- | --- | --- |
| haiku | 100 | 20 | 3 | 0 |
| sonnet | 81 | 14 | 5 | 1 |

<!-- /survivors -->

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
- 34 of the 112 suites were measured twice, and the same changes survived both times. The search for a
  call that shows the difference has a time limit, though. For one change it found such a call at first
  and called the change possibly equivalent on a busier machine.

## The same file with four tools

**Setup.** `timeparse.py` of pytimeparse 1.1.10 with the tests that its authors wrote (in
[compare/project](compare/project)), Python 3.12, at most four processes, and otherwise the default
settings of each tool. cosmic-ray runs one mutant at a time by default.

<!-- comparison -->

| Tool | Changes | Survivors | Visible to a caller | Time |
| --- | --- | --- | --- | --- |
| testbite 0.1.0 | 73 | 16 | 5 | 57 s |
| mutmut 3.10.0 | 136 | 20 | 1 | 2 min 57 s |
| cosmic-ray 8.9.0 | 285 | 11 | 5 | 8 min 12 s |
| fermut 0.10.0 | 345 | 34 | 5 | 1 min 57 s |

<!-- /comparison -->

75 of the changes of fermut were ruled out by its type checker and never ran. mutmut and fermut fork
a warm process for every change where the system allows it. Windows does not, so expect both to be
faster on Linux and macOS.

**Which survivors can a test catch at all?** `compare/gaps.py` applies every surviving change again and
calls the original and the changed `timeparse()` with 3736 texts and three settings each. A change
that never gives another answer may still be visible in a private function, but no test of
`timeparse()` is going to notice it. These are the ones that do, by line:

<!-- gaps -->

| Line | Found by | For example |
| --- | --- | --- |
| 68 | fermut | `timeparse('1w1:02:03')` returns 608523, with the change it returns None. |
| 78 | testbite, fermut | `timeparse('  - 1w')` returns -604800, with the change it returns None. |
| 109 | testbite, cosmic-ray | `timeparse('4m', granularity='minutes')` returns 240, with the change it returns 14400. |
| 114 | testbite, mutmut, cosmic-ray, fermut | `timeparse(':08', granularity='minutes')` returns 8, with the change it raises KeyError. |
| 170 | testbite, fermut | `timeparse('')` returns None, with the change it returns 0. |
| 172 | cosmic-ray | `timeparse('0:08', granularity='minutes')` returns 480, with the change it returns 8. |
| 203 | fermut | `timeparse('1.5d1:02:03')` returns 133323, with the change it returns None. |
| 214 | cosmic-ray | `timeparse('1.2.3m')` returns None, with the change it raises InvalidOperation. |

<!-- /gaps -->

No tool finds all eight gaps in these tests. What the differences come from:

- **Lines 111 to 113 are where the reports get long.** They ask whether hours, days or weeks are filled
  in already, and no text with exactly one colon has them, so these parts of the condition are never
  needed. testbite reports 6 changes there, mutmut 15, cosmic-ray 3 and fermut 24. testbite does not
  see that either. For one of them it shows a call of the private function, with a dictionary that
  `timeparse()` never passes.
- **testbite misses lines 68, 203 and 214** because it never replaces an argument by `None`, only tries
  the next number for a constant, and leaves an `except` clause alone when its body only continues.
- **It misses line 172** because the tests do call the function with another setting, "seconds", which
  is enough to catch `!=` but not `<=`. testbite moves the boundary of `<` and `>=`, but it does not
  turn `==` into them.
- **mutmut and fermut try several texts for every string**, which is why the same line shows up five to
  eight times. testbite tries one.

## Time for a commit of a real project

**Setup.** The three newest commits of click, ufo and cast that change a source file, leaving out
merges and commits that are only about formatting or documentation. One commit of cast was left out as
well (ed018f4), because its own tests fail and testbite refuses to judge with those. For each of them `speed.py` runs
the tests of the project once, and then `testbite --base HEAD~1 --workers 3`. The default on this
machine would be four workers, but other work needed the memory. For the same reason Vitest was
limited to two processes per run, in its own test run as well.

"Own test run" is a single run without testbite. For the first commit of ufo and of cast it includes
filling the caches of Vitest and of the Go compiler.

<!-- speed -->

| Project | Commit | Tests | Own test run | Changes | Not noticed | testbite |
| --- | --- | --- | --- | --- | --- | --- |
| click (Python, pytest) | [7a81527](https://github.com/pallets/click/commit/7a81527) | 2625 | 17.2 s | 31 | 4 | 211 s |
| click (Python, pytest) | [1ef22c0](https://github.com/pallets/click/commit/1ef22c0) | 2585 | 20.2 s | 25 | 5 | 342 s |
| click (Python, pytest) | [0ba0f95](https://github.com/pallets/click/commit/0ba0f95) | 2585 | 16.7 s | 88 | 4 | 473 s |
| ufo (TypeScript, Vitest) | [3c4b43d](https://github.com/unjs/ufo/commit/3c4b43d) | 475 | 32.3 s | 5 | 1 | 26 s |
| ufo (TypeScript, Vitest) | [7959de5](https://github.com/unjs/ufo/commit/7959de5) | 472 | 6.1 s | 3 | 0 | 26 s |
| ufo (TypeScript, Vitest) | [4d024df](https://github.com/unjs/ufo/commit/4d024df) | 471 | 6.0 s | 2 | 0 | 20 s |
| cast (Go) | [6bbc2e0](https://github.com/spf13/cast/commit/6bbc2e0) | 31 | 16.0 s | 37 | 1 | 185 s |
| cast (Go) | [bced705](https://github.com/spf13/cast/commit/bced705) | 25 | 4.4 s | 4 | 0 | 109 s |
| cast (Go) | [fa4ea64](https://github.com/spf13/cast/commit/fa4ea64) | 25 | 5.8 s | 16 | 2 | 132 s |

<!-- /speed -->
