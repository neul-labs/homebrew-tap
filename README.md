# neul-labs/homebrew-tap

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Homebrew tap for [neul-labs](https://github.com/neul-labs) tools.

## Installation

```bash
brew tap neul-labs/tap
brew install stkd
```

## Available Formulae

- **stkd** - Stack CLI — an open-source, Graphite-compatible tool for managing stacked pull requests on GitHub and GitLab
- **rjest** - A blazing-fast Jest-compatible test runner written in Rust
- **rninja** - A drop-in replacement for Ninja build system with caching and improved scheduling

## Updating

```bash
brew update
brew upgrade rjest
```

## Checks

The [Formula checks](.github/workflows/formula-checks.yml) workflow runs on pushes to `main`, on pull requests and weekly. It verifies every formula URL and sha256, runs `brew style` and `brew audit`, and warns when a formula lags its latest upstream release. Run `python3 scripts/check_formulae.py` to check URLs, checksums and lag locally.

## Contributing

New contributors are welcome. Pick a [good first issue](https://github.com/neul-labs/homebrew-tap/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22), comment "I'd like to take this", and see [CONTRIBUTING.md](CONTRIBUTING.md) for how to build, test and open a PR.

## License

The formulae in this tap are released under the [MIT License](LICENSE). Each tool keeps its own license.
