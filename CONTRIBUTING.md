# Contributing

Thanks for helping. Bug reports, device reports and pull requests are all welcome.

## Reporting

- **A bug**: what you ran, what you expected, what happened, the output of `mycue info`, your
  OS, and your Python version.
- **A device or platform report** (Linux, Windows, another Corsair display): whether
  `mycue info`, `mycue test` and `mycue touch 10` work, and anything you had to change.

## Developing

```sh
uv sync                                   # Python 3.12+, dev tools included
uv run pytest                             # no device needed
uv run ruff check --fix . && uv run ruff format .
```

- Keep pull requests small and focused, one change each.
- Add or update tests with every change. The device is mocked in tests, so anything that draws
  can be checked with `App.frame()` or `Display.preview()`.
- If you change how things look, render a preview and look at it. Include it in the PR.
- If you change behaviour, update the docs in `docs/`, and add a line to CHANGELOG.md under
  Unreleased.
- Stop any running mycue app or launchd agent before testing on the device: only one program
  can hold it.

## Releasing

1. Bump `version` in `pyproject.toml` and `__version__` in `src/mycue/__init__.py`, and move
   the Unreleased entries in CHANGELOG.md under the new version.
2. Merge that to main.
3. Create a GitHub release with the tag `vX.Y.Z`, for example
   `gh release create v0.1.0 --generate-notes`. The release workflow runs the tests, checks
   that the tag matches the version, builds, and publishes to PyPI.
