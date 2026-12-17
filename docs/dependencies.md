# Dependencies and distribution

PrivacyFidelity 0.6.0 is distributed as source under [Apache-2.0](../LICENSE). The Python dependencies, frontend packages, Chromium, model weights and development environments are installed separately. This snapshot includes no compiled frontend bundle or third-party package tree.

## Python

The runtime uses Pydantic, FastAPI, Uvicorn and Playwright. The test tools include pytest, Ruff, mypy and HTTPX. The exact Python 3.12 installation is listed in [requirements.lock](../requirements.lock). On December 16, 2026 the release check matched all 28 installed versions to that file and inspected their license metadata or included license files.

| Declared terms | Packages |
| --- | --- |
| MIT | annotated-types, anyio, fastapi, h11, iniconfig, librt, mypy, mypy_extensions, pluggy, pydantic, pydantic_core, pyee, pytest, ruff, typing-inspection |
| BSD-3-Clause | click, httpcore, httpx, idna, starlette, uvicorn |
| BSD-2-Clause | Pygments |
| Apache-2.0 | playwright |
| Apache-2.0 OR BSD-2-Clause | packaging |
| MPL-2.0 | certifi, pathspec |
| PSF-2.0 | typing_extensions |
| MIT AND PSF-2.0 | greenlet |

For FastAPI, pathspec and Ruff, see the LICENSE files in the respective installed .dist-info/licenses directories.

## Frontend

[package.json](../apps/web/package.json) and [pnpm-lock.yaml](../apps/web/pnpm-lock.yaml) pin the Vue application and build toolchain. In the tested macOS ARM64 installation the 56 installed package manifests declared MIT (50), ISC (2), BSD-2-Clause (2), BSD-3-Clause (1) or Apache-2.0 (1).

## Limitations

The package declarations describe this host’s installation. Review notices again before distributing binaries, containers, browser builds, models or other platforms’ dependencies. Python lock hashes, an independent dependency security review and cross-platform validation remain open.
