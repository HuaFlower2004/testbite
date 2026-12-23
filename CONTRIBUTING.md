# Contributing

Bug reports with a small project that shows the problem are the most useful contribution. So are
survivors that annoyed you: a change that no sensible test would catch belongs in the noise filters.

## Setup

```bash
git clone https://github.com/HuaFlower2004/testbite
cd testbite
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The tests need no network. Those for Node.js and Go run when `node` and `go` are on the `PATH`.
`uv run pytest --run-node` also runs the projects that need Vitest and Jest and installs them from
npm once.

## Where things are

| Path | What it does |
| --- | --- |
| `src/testbite/dialects.py` | One table per language: which syntax nodes play which role |
| `src/testbite/walker.py`, `mutate.py` | Walk the syntax tree and emit changes |
| `src/testbite/noise.py`, `moot.py` | What is not worth changing, and what makes no difference |
| `src/testbite/scope.py` | From a git diff or paths to files and lines |
| `src/testbite/workspace.py`, `process.py` | Throwaway copies, process trees, limits for time and memory |
| `src/testbite/runners/` | One module per test runner |
| `src/testbite/support/` | Code that runs inside the project's own Python or Node.js |
| `src/testbite/engine.py` | One run from start to finish |
| `src/testbite/report/` | Terminal, agent, JSON and Markdown output |

## Rules that tests enforce

- The project under test is only ever read. `tests/test_safety.py` kills runs half way and compares
  every byte and time stamp.
- A change to a mutation operator needs an example in `tests/test_mutate.py`, and every mutant of
  every file in `tests/samples` has to parse.
- The projects in `tests/projects` have an exact list of expected survivors. When a change alters
  such a list, check each new entry by hand before you update it.

## Adding a language

Add a `Dialect` with the node types of its tree-sitter grammar, a sample file in `tests/samples`,
and a runner in `src/testbite/runners`. Until there is a runner, `--cmd` works for any language that
has a dialect.

## Releasing

Set the version in `src/testbite/__init__.py`, give it a section in `CHANGELOG.md`, and publish a GitHub
release. `.github/workflows/release.yml` builds the package and uploads it to PyPI. That needs a
trusted publisher on PyPI once, for this repository, that workflow and the environment `pypi`.
