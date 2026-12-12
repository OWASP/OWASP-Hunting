# Releasing the `owasp-hunting` package

The package is published to PyPI from this repository by the `mcp-release` workflow. GitHub and PyPI always carry the same version, because PyPI receives exactly the files built from the tagged commit.

## One-time setup (maintainers)

1. **PyPI trusted publisher.** On pypi.org, open the `owasp-hunting` project, go to *Publishing*, and add a GitHub publisher with:
   - Owner: `OWASP`
   - Repository: `OWASP-Hunting`
   - Workflow: `mcp-release.yml`
   - Environment: `pypi`

   This replaces API tokens. No token is stored in GitHub.
2. **GitHub environment.** In the repository settings, create the environment `pypi` and add required reviewers, so every publish needs a second person to approve it.

## Release steps

1. Choose the version using semantic versioning (`MAJOR.MINOR.PATCH`).
2. Set the same version in all three places:
   - `mcp/pyproject.toml` (`version = "..."`)
   - `mcp/src/owasp_hunting_mcp/__init__.py` (`__version__ = "..."`)
   - `mcp/CHANGELOG.md` (a new top entry `## X.Y.Z`)
3. Check consistency locally:

   ```bash
   cd mcp
   python scripts/check_release.py
   ```

4. Run the quality gates: `uv run ruff check src tests`, `uv run mypy src`, `uv run pytest --cov --cov-fail-under=90`.
5. Merge the release pull request to `main`.
6. Start a dry run from the Actions tab (`mcp-release`, *Run workflow*, leave *publish* unchecked). It builds, tests, validates the artifacts and uploads them as a workflow artifact, but does not publish.
7. Create and push the tag, for example `mcp-v1.0.4`. The workflow checks that the tag matches the package version, rebuilds, and waits for approval in the `pypi` environment before uploading.
8. Create a GitHub release for the same tag with the release notes.

Never reuse a version number: PyPI rejects re-uploads, so a mistake needs a new patch release.

## Versioning across the repository

The repository's `VERSION` file and root `CHANGELOG.md` describe the **repository** release. The package has its own tags (`mcp-v*`). Keep them aligned by releasing the package with the same number as the repository whenever both change together.
