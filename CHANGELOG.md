# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## 0.1.0

First release.

- Breaks the lines that differ from the main branch, a named file, or everything below a folder.
  When only tests changed, it breaks the code that those tests call.
- Mutates Python, JavaScript, TypeScript, Go, Rust and Java with tree-sitter.
- Runs pytest, unittest, Vitest, Jest, `node --test` and `go test` with one verdict per test.
  Any other command is judged by its exit status, with `--cmd` or for cargo, Maven and Gradle.
- Shows for surviving mutants of Python functions a call that both versions answer differently.
- Names tests that never failed for any change, and code that no test executes.
- Stops a changed version that hangs or needs far more memory than the tests did before (`--memory`).
- Reports for terminals, coding agents (`--agent`), programs (`--json`) and pull requests
  (`--markdown`, and a GitHub Action).
- `testbite init` installs a skill and an optional Stop hook for Claude Code, and a section for
  `AGENTS.md`.
