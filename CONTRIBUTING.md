# Contributing to CellPulse

## Getting started

```bash
make dev    # Python 3.12+ venv, dependencies, generated protobuf code, pre-commit hooks
make test
make lint
```

## Workflow

1. Open or pick an issue.
2. Branch from `main`: `<type>/<issue-number>-<short-name>`, e.g. `feat/55-data-loader`.
3. Commit with [Conventional Commits](https://www.conventionalcommits.org), e.g.
   `feat(collector): score cells as data arrives`.
4. Open a PR that says `Closes #<issue>`. CI must be green.
5. Squash-merge: the PR title becomes the commit on `main`.

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`.
Scopes: `agent`, `collector`, `detector`, `api`, `observability`, `deps`, `docs`, `docker`, `main`.

## Changing the API

`proto/cellpulse/v1/telemetry.proto` is the contract between agent and collector. Never renumber
or reuse a field; a breaking change needs a new package version (`cellpulse.v2`).
