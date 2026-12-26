# Third-Party Notices

`agent-skills-bunker` itself is licensed under the [MIT License](./LICENSE).

The core CLI and Python package have **zero mandatory runtime dependencies**. The following third-party open-source components are used in the optional Web Workbench (`[web]` extra) and prebuilt frontend assets bundled under `src/agent_skills_bunker/web/static/`.

## Bundled Frontend Assets (`web/package.json`)

| Package | License | Source |
| :--- | :--- | :--- |
| `react` | MIT | https://github.com/facebook/react |
| `react-dom` | MIT | https://github.com/facebook/react |
| `lucide-react` | ISC | https://github.com/lucide-icons/lucide |
| `tailwindcss` | MIT | https://github.com/tailwindlabs/tailwindcss |

## Optional Python Web Dependencies (`pyproject.toml` `[web]`)

| Package | License | Source |
| :--- | :--- | :--- |
| `fastapi` | MIT | https://github.com/fastapi/fastapi |
| `uvicorn` | BSD-3-Clause | https://github.com/encode/uvicorn |
| `python-multipart` | Apache-2.0 | https://github.com/Kludex/python-multipart |

> Note: When exporting third-party Agent Skills via `export-curated`, upstream `LICENSE`/`NOTICE` files present in each skill are preserved alongside `ATTRIBUTIONS.md`. Always verify upstream licenses before redistributing third-party skills externally.
