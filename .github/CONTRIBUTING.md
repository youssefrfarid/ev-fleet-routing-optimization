# Contributing to EV Fleet Routing Optimization

This is a finished university project. Bug reports, bug fixes, and documentation corrections are welcome. We do not plan new features, so please open an issue before you start on anything larger than a small fix.

## Before you start

- Search [existing issues](https://github.com/youssefrfarid/ev-fleet-routing-optimization/issues) to avoid duplicates.
- By participating, you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Set up your environment

You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/). The DQN uses CPU-only PyTorch, so you do not need a GPU.

```bash
git clone https://github.com/youssefrfarid/ev-fleet-routing-optimization.git
cd ev-fleet-routing-optimization
uv sync --all-extras --all-groups
```

## Run the checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

CI runs these checks and a short run of all five optimizers on every pull request. A pull request with failing checks is not merged.

## Make your change

1. Create a branch from `main`, for example `git switch -c fix-queue-tiebreak`.
2. Keep the change focused on one problem.
3. Add a test that fails without your change.
4. If the change can move any published number (the model in `src/ev_fleet_routing/common/`, an optimizer, or a budget in `scripts/run_benchmark.py`), say so in the pull request. Published results are regenerated with `uv run python -m scripts.run_benchmark`.
5. Update the README when behavior or commands change.

## Commit messages

Write a short summary in the imperative mood, under 72 characters, for example `Break queue ties by vehicle id`. Explain the reason in the body when it is not obvious.

## Open a pull request

1. Push your branch and open a pull request against `main`.
2. Fill in the pull request template, and link the issue it resolves (`Fixes #123`).

## Report a bug

Use the [issue forms](https://github.com/youssefrfarid/ev-fleet-routing-optimization/issues/new/choose). For security problems, follow [SECURITY.md](SECURITY.md) instead, and never report them in a public issue.

## License

By contributing, you agree that your contributions are licensed under the project's [Apache License 2.0](../LICENSE).
