# Contributing to neul-labs/homebrew-tap

This tap holds the Homebrew formulae for neul-labs tools (`Formula/*.rb`). Most formulae are updated automatically by each project's release workflow; hand edits are for fixes, tests and new formulae.

## Finding and claiming work

- See the [`good first issue` list](https://github.com/neul-labs/homebrew-tap/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) and [`help wanted`](https://github.com/neul-labs/homebrew-tap/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22).
- **To claim an issue, comment "I'd like to take this".** It is yours for 7 days. If there is no PR or update by then, anyone else may take it.
- Bugs in a tool itself belong in that tool's repository (for example [stout](https://github.com/neul-labs/stout) or [rjest](https://github.com/neul-labs/rjest)); problems installing it with `brew` belong here.

## Testing a formula change

```sh
brew tap neul-labs/tap "$(pwd)"     # or: brew tap neul-labs/tap and edit in $(brew --repository neul-labs/tap)
brew audit --strict --formula neul-labs/tap/<name>
brew install --build-from-source neul-labs/tap/<name>   # or a plain install for binary formulae
brew test neul-labs/tap/<name>
brew style neul-labs/tap/<name>
```

Keep one formula per pull request, link the issue with `Fixes #N`, and paste the `brew audit` and `brew test` output in the PR.

Once a PR of yours is merged, you can list yourself in [neul-labs/talent](https://github.com/neul-labs/talent). The organization-wide guide is [neul-labs/.github CONTRIBUTING.md](https://github.com/neul-labs/.github/blob/main/CONTRIBUTING.md), and this project follows the [code of conduct](CODE_OF_CONDUCT.md).
