# AGENTS.md

`ovos-wolfram-alpha-plugin` answers questions with Wolfram Alpha.
It is an OPM retrieval engine and an OPM toolbox for OpenVoiceOS personas and agents.

## Map

| Path | Content |
| :--- | :--- |
| `ovos_wolfram_alpha_plugin/__init__.py` | All the code: `WolframAlphaApi`, `WolframAlphaRetrievalEngine`, `WolframAlphaToolbox` |
| `ovos_wolfram_alpha_plugin/version.py` | Version, written by the release workflow. Do not edit it. |
| `pyproject.toml` | Dependencies and the two entry points |
| `tests/test_wolfram_alpha.py` | API client, engine, toolbox, errors, appid, timeouts |
| `tests/test_lang_handling.py` | Translation and the cases with no answer |
| `Dockerfile`, `entrypoint.sh` | Persona server image with one Wolfram Alpha persona |
| `.github/workflows/` | CI, release and image workflows |
| `docs/` | User documentation, with `docs/check_examples.py` |

## Setup and tests

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e . pytest ruff
.venv/bin/pytest tests -v
.venv/bin/ruff check .
python3 docs/check_examples.py
```

- `.github/workflows/build-tests.yml` builds the package, installs it and runs `pytest tests`.
- `.github/workflows/coverage.yml` measures the coverage of `ovos_wolfram_alpha_plugin` with `tests/`.
- `.github/workflows/lint.yml` runs `ruff check`.
- `.github/workflows/opm-check.yml` checks the plugin entry points.
- `.github/workflows/docker.yml` builds the image on a pull request that changes the image files or `pyproject.toml`.

The tests need no appid and no internet connection. The timeout tests open a socket on `127.0.0.1`.

## Rules that the tests enforce

- A request that is not in English gets an answer in its language, or no answer.
- English requests do not load a translation plugin.
- After a failed translation, the request makes no further call.
- A failed translation plugin load is tried again after `TX_RETRY_PAUSE`.

The requests and errors:

- Without an appid, the plugin sends no request.
- Errors and log lines never contain the appid or the coordinates from a request URL.
- The error text of a translation plugin is not logged.
- `spoken` waits 10 seconds. `llm` and `full_results` wait 25 seconds.
- `spoken` and `llm` raise on a failed HTTP status other than 501.
- `WolframAlphaToolbox` accepts `config` and `bus`.

## Docs

`docs/check_examples.py` compares the tables of the pages with the source.
Change the pages in the same pull request as the code that they describe.
The image installs the released package from PyPI, not the source tree.
The `docker` workflow caches the install layers, so a build after a release can still hold an older release.
