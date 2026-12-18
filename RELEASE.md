# Releasing InvestOrch Skills

## 0.1.0

This collection targets stable InvestOrch Core 0.4.x with JSON schema 1 and portfolio schema 6. The four directories are independently versioned. Existing investment workflows carry their original names. The new `investorch` entry covers local business settings. Operations that depend on a particular host belong in its own distribution.

## Build and review

Use a trusted checkout with Python 3.12 and uv. Update each changed workflow's `metadata.version`. Set the collection version in `pyproject.toml`. Review resource and compatibility changes in the regenerated manifest before committing it.

```sh
uv sync --locked --dev
uv run --locked python scripts/package.py refresh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python -m unittest discover -s tests -v
uv run --locked python scripts/package.py build dist
uv run --locked python scripts/package.py verify dist/investorch-skills-0.1.0.zip
```

Before releasing, test an extracted archive against the lowest supported Core and the proposed current build from outside this checkout. With a reviewed local wheel, use an absolute `WHEEL` and a populated cache.

```sh
uv run --locked python scripts/smoke.py dist/investorch-skills-0.1.0.zip --core "$WHEEL" --offline
```

CI tests the published minimum and latest compatible Core. Local qualification can precede the first Core release. Keep the reviewed ZIP digest with the consuming build. Consumers can pin this archive and verify individual resource hashes from the manifest. The three investment workflows keep their operation guides in `references/operations.md`. Hosts with native approvals can supply their own operation guides while reusing the shared workflow and assets.

## Prepare a release

After review, use a version tag matching `vX.Y.Z` on the approved main history. CI checks that the tag matches the collection version, verifies both compatibility runs and saves a ZIP plus `SHA256SUMS`. Check the digest against the reviewed archive and confirm the Core distribution is available before publishing the exact pair as GitHub Release assets. Publication is manual. There is no PyPI project, publisher or repository-write credential for this collection.

For rollback, keep the old verified archive, compatibility information and any customizations. Restore the previous skill directories separately from user data. Never modify a released archive in place.
