# testbite

**Your tests pass. Would they fail if the code were wrong?**

testbite makes small wrong versions of the lines you just changed, runs your tests against each of
them, and shows the ones that no test notices. One command and no configuration, for Python,
JavaScript, TypeScript and Go.

[中文说明](README.zh-CN.md)

![Three tests pass with 100% line and branch coverage. testbite shows that they also pass when the price per kilogram is divided instead of multiplied.](docs/assets/hero.svg)

Claude Haiku wrote these three tests. They run every line and every branch. No parcel in them is more
than one kilogram over the limit, though, so the price per extra kilogram could be divided instead of
multiplied and nobody would know. The files are in [examples/shipping](examples/shipping).

## Quick start

```bash
uvx testbite                    # the lines you changed, committed or not
uvx testbite src/pricing.py     # one file, judged by the whole test suite
uvx testbite init --claude      # let Claude Code check its own tests
```

From source: `pip install git+https://github.com/HuaFlower2004/testbite`, or the same without
installing anything: `uvx --from git+https://github.com/HuaFlower2004/testbite testbite`.

testbite needs Python 3.10 or newer to run, and a test suite that passes. It finds your test runner
and your virtual environment by itself, adds nothing to the project, and works in temporary copies:
your files are only read.

## What you get

**Changes that no test notices**, the most telling ones first, each as a diff with the tests that ran
the changed line and passed.

**A call that proves it**, for Python. testbite records how your tests call a function, then calls
the original and the changed version with those arguments and with variations of them. "shipping(4)
returns 9, with the change it returns 6.0" really happened, and only has to be written down as an
assertion. This is a plain search. There is no model behind it, and nothing leaves your machine.

**Tests that never fail.** When a test passes for every wrong version of the functions it calls,
testbite names it, and says so if the test has no assertion of its own.

**An answer for tests alone.** When a commit adds tests and leaves the code as it is, there is no
changed line to break. testbite then breaks the functions that the new tests call.

**Code that no test runs at all**, listed separately, because it needs a test before it needs an
assertion.

| Command | What it does |
| --- | --- |
| `testbite` | breaks the lines that differ from the main branch |
| `testbite src/pricing.py` | breaks one file or folder |
| `testbite tests/test_pricing.py` | asks what these tests notice of the code they call |
| `testbite --all --budget 5m` | takes the whole project, most informative changes first, and stops in time |
| `testbite --tests` | runs every test against every change it reaches, and ranks the tests |
| `testbite --agent` | prints a compact report for a coding agent |
| `testbite --json FILE --markdown FILE` | writes the results for programs and for pull requests |
| `testbite --fail-under 80` | exits with 1 below this score |
| `testbite --cmd "make test"` | uses any test command and goes by its exit status |

## For coding agents

`testbite init --claude` adds a skill to the project that tells Claude Code how to work through the
report. Add `--hook`, and a Stop hook also looks at the changed lines whenever Claude is about to say
that it is done. `--agents` adds a section to `AGENTS.md` for Codex, Cursor and others.

This is a part of what the hook said in the session that the picture comes from:

```text
S2 pricing.py:11 in shipping: the computed value is not checked [fdcf7a]
- cost += 2 * (int(extra) + (extra % 1 > 0))
+ cost += 2 / (int(extra) + (extra % 1 > 0))
passed anyway: test_pricing.py::test_shipping_base_and_extra_kg, test_pricing.py::test_express_doubles_cost
catch it: shipping(4) returns 9, with the change it returns 6.0.
```

Haiku then added `assert shipping(4) == 9` and `assert shipping(5) == 11`. It left the other survivor
in the picture alone and explained why no test can catch it, which is true. The hook mentions every
finding once, so it does not hold a session up.

For pull requests there is a GitHub Action that keeps one comment up to date:

```yaml
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  testbite:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      # install your project and its test dependencies here
      - uses: HuaFlower2004/testbite@main
        with:
          budget: 5m
```

## How it works

1. testbite takes the changed lines from git, copies the project to a temporary folder, and runs the
   tests twice, the second time in reverse order. That tells which test runs which line and whether
   the tests can be trusted. It refuses flaky and failing suites, because every verdict would be a
   guess.
2. It parses the code with tree-sitter and makes one small change at a time: a branch that is never
   taken, `>=` for `>`, a dropped copy, an ignored part of a condition. It leaves logging, messages,
   time limits and other places alone where nobody would act on a survivor.
   [docs/mutations.md](docs/mutations.md) shows every kind of change.
3. For each change it runs the tests that execute this line, four at a time, and stops at the first
   one that fails. A change that makes them crash, hang or eat memory counts as caught. Nothing runs
   without limits: a changed version may take three times the memory that the tests needed before, but
   always 2 GB. `--memory 4G` sets a limit of your own.
4. For survivors in Python it searches for a call that tells both versions apart. When the changed
   condition comes out differently for several inputs and the result never does, it says that the
   change may be equivalent.

The bite score is the share of the changes that at least one test noticed.

## Languages

| Language | Test runners | Verdict per test | Proof by a call | Tried on |
| --- | --- | --- | --- | --- |
| Python | pytest, unittest | yes | yes | [click](https://github.com/pallets/click) |
| JavaScript, TypeScript | Vitest, Jest, `node --test` | yes | no | [ufo](https://github.com/unjs/ufo) |
| Go | `go test` | yes | no | [cast](https://github.com/spf13/cast) |
| Rust | cargo | no | no | experimental: mutators tested, runner not tested on a real project |
| Java | Maven, Gradle | no | no | experimental: mutators tested, runner not tested on a real project |

`--cmd` works with all of them.

## When to use something else

Mutation testing is an old idea with good tools. Take one of these when it fits better:

| Tool | For | Better than testbite when |
| --- | --- | --- |
| [StrykerJS](https://stryker-mutator.io) | JavaScript, TypeScript | you want a mature tool with more mutators, type checking of the mutants, incremental runs and an HTML report |
| [mutmut](https://github.com/boxed/mutmut) | Python | you want to go through the mutants of a whole code base interactively |
| [cosmic-ray](https://github.com/sixty-north/cosmic-ray) | Python | you want the widest set of operators, or to spread a long run over several machines |
| [fermut](https://github.com/KovantAI/fermut) | Python | you want caching, a history of scores and many settings, or the speed of forked processes on Linux and macOS |
| [cargo-mutants](https://mutants.rs) | Rust | you write Rust |
| [PIT](https://pitest.org) | Java | you write Java |

testbite is for the moment after a change, when the question is whether the new tests are worth
something. That is why it is quick to try, works across languages, judges single tests, and spends
its effort on evidence for the few survivors instead of on more mutants.

## Limitations

- **A bite score is no certificate.** It tells how many of these small changes your tests notice. It
  cannot tell that a feature is missing or that an assertion demands the wrong value. Do not aim for
  100%.
- **Some survivors make no difference.** testbite avoids the patterns it knows and marks others when
  the search gives a reason to. The rest is up to you.
- **Proof by a call only works for some functions**: Python functions that the tests call with values
  that can be written down (numbers, text, containers, dataclasses, enums, dates) and that have no
  side effects. testbite never calls anything that touches files, processes or the network.
- **It is as slow as your tests.** A change to code that thousands of tests run through takes minutes.
  `--budget` ends a run in time with the most informative results.
- **Tests that share something outside of the project**, such as a database or a fixed port, get in
  each other's way when four copies run at once. Use `--workers 1`.
- **Only Windows enforces the memory limit itself.** Elsewhere testbite adds up what the processes use
  twice a second and then stops them, so a fast one can exceed the limit for a moment.
- **A crash counts as caught, whatever the reason.** When something else kills a test process, or the
  whole machine runs out of memory, testbite cannot tell that from a change that breaks everything.
  The JSON report has `"detail": "crash"` for these changes.
- **Printed and logged values are never changed**, so testbite says nothing about tests of output that
  goes through `print` or a logger.
- **TypeScript is not type-checked.** Some survivors would not compile with `tsc`.
- **So far it has only been run on Windows 11.** The CI workflow covers Linux and macOS, but it had not
  run when this was written.
- It is version 0.1.0. Please report survivors that waste your time.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The most useful report is a small project and the survivor that
annoyed you.

## License

[MIT](LICENSE). The modules used in the study keep their own licenses, see
[evidence/modules](evidence/modules).
