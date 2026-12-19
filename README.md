# Rug: A math based program to generate images of rugs

Get your rug here: <https://yumichael.github.io/rug/>

Agent-specific guidance is in [AGENTS.md](AGENTS.md).

## Documentation

The [original kickoff prompt](legacy/docs/prototype.md) records the instructions that started development of the now-legacy Rug app.

The [theory research](research/theory/) contains mathematical reports and their verification scripts. The [interactive research workbench](research/interactive/README.md) provides Python pattern tools, a notebook for experiments, and a reference notebook with worked examples.

The shared [Markdown math compatibility guide](https://github.com/yumichael/markdown-math/blob/main/GUIDE.md) defines mathematical Markdown conventions and records the supporting rendering evidence.

## Development

Install Node.js 26 LTS with npm (Node.js 22.12 or newer is supported), then run:

```sh
./setup-dev.sh
```

Setup installs the pinned Markdown npm dependencies, records the Node.js executable and installation in local Git configuration as `rug.nodeExecutable` and `rug.nodeModules`, and activates the versioned hook with `git config --local core.hooksPath scripts/hooks`. The hook uses the recorded Node.js executable when committing from an editor. Rerun `scripts/setup-rumdl.sh` after npm dependency changes or after moving or replacing that runtime.

### External dependencies

For a cloud-synced checkout, install npm dependencies in a dedicated directory outside the repository:

```sh
RUG_NPM_PREFIX="$HOME/.local/share/rug/npm" ./setup-dev.sh
```

Setup copies the package manifests to that prefix, installs there, and creates an ignored `node_modules` symbolic link for editor integration. Subsequent runs reuse that prefix from the existing `node_modules` link; pass `RUG_NPM_PREFIX` when creating the link or changing its destination. An existing local `node_modules` directory or a link to another installation requires you to move it aside before switching; setup preserves it. Without this variable, a fresh checkout installs locally. CI installs locally with `npm ci`.

### Markdown

rumdl is the Markdown formatter and checker. The [ruleset](.rumdl.toml) uses default rules plus table alignment, nested-fence checks, and unique heading anchors, with single-line prose paragraphs and no line-length limit. Archived, vendored, and Git-ignored files are excluded. rumdl discovers Markdown using its native extensions; the staged checker mirrors that selection.

```sh
npm run check:markdown
npm run format:markdown
```

Both commands accept optional paths, such as `npm run check:markdown -- README.md`. Formatting applies permitted fixes; structural issues that require a human decision remain errors. Use `1.` ordered-list markers. Follow the [Markdown math compatibility guide](https://github.com/yumichael/markdown-math/blob/main/GUIDE.md) for mathematical Markdown. The pinned [markdown-math](https://github.com/yumichael/markdown-math) npm dependency implements the compatibility checks; the root npm override ensures its VS Code math plugin and checker use the same pinned KaTeX version. When upgrading the shared checker, update the dependency, the override if required, and the lockfile together.

VS Code recommends the rumdl extension and uses `node_modules/.bin/rumdl` to format Markdown on save. Files under `.vscode/` use JSONC, allowing comments and trailing commas.

The pre-commit hook checks formatting and lint in added, copied, modified, and renamed Markdown from the Git index. It also checks relative links and heading anchors throughout indexed Markdown, so deleting or renaming a target can fail the gate even when no Markdown is staged. The hook checks staged Markdown for math compatibility and KaTeX rendering errors using the shared checker API in the same Node process. The on-demand commands and CI run the same math checks on the selected working-tree Markdown. No network requests, browser rendering, or per-document subprocesses are needed after installation. Unstaged edits are left untouched. After formatting, review and stage the intended changes before committing. CI runs `npm run check:markdown` and the Markdown integration tests (`npm run test:markdown`) on pull requests and pushes to `main`.

### Optional Python research tools

Install the research tools separately when working on Python patterns or notebooks:

```sh
research/interactive/setup.sh
```

This optional setup requires uv, installs Python 3.15.3 and the locked research dependencies, and registers the notebook kernel. General HTML/JS app development requires only the app setup above. Research setup uses a local `research/interactive/.venv` by default; external Python environments are opt-in through `UV_PROJECT_ENVIRONMENT`, as described in the [workbench setup](research/interactive/README.md#setup-and-launch).

Use the [optional VS Code research workspace](research/interactive/README.md#vs-code) for notebook editing and Python format on save.

Ruff configuration lives in [ruff.toml](ruff.toml). Its rules cover correctness, NumPy, pytest, imports, and modernization, with allowances for notebook cells. Dated mathematical proof artifacts retain their original formatting. From the repository root, run:

```sh
uv run --project research/interactive ruff check .
uv run --project research/interactive ruff format --check .
uv run --project research/interactive python research/interactive/scripts/lint_staged_python.py --imports
uv run --locked --project research/interactive basedpyright --project .vscode/basedpyright.json --warnings
```

Reusable workbench Python lives in `research/interactive/ruglab/`. The notebook and tests call into the package, and the dated theory scripts serve as standalone verification. Imports in `ruglab` must resolve to the package, the standard library, or a declared dependency approved by the boundary check. Use static imports so the hook and CI can check them.

The pre-commit gate runs Ruff and Basedpyright on indexed research Python. Ruff checks staged Python files, or all indexed research Python when its configuration changes. Basedpyright checks the full indexed research tree when Python, its type-check configuration, or the research dependency files change. Stage the manifest and lockfile together after updating dependencies. App and documentation commits run the whitespace and Markdown checks without invoking uv or installing Python.

CI runs Ruff, the import boundary check, and Basedpyright using the locked research environment. Basedpyright uses its standard ruleset with a wildcard import exception for notebook sources. CI also runs the workbench tests and fresh-kernel notebook execution on Linux. Notebook tests create a temporary kernel specification using their current interpreter.

### Local validation workflows

Run these commands from the repository root after installing the relevant development dependencies.

- `scripts/hooks/pre-commit` previews the commit gate for staged changes.
- `scripts/check-pr` runs the commit gate on a simulated merge of the checked-out commit into `origin/main`.
- `scripts/check-pr main feature/my-change` checks a specified source ref against a specified target ref.
- `scripts/check-ci` runs the repository-wide CI hygiene checks, including Markdown, math rendering, Ruff, the Python import boundary, and Basedpyright.
- `scripts/check-ci --with-tests` also runs the Markdown integration tests and the Python workbench tests, including fresh-kernel notebook execution.

The PR check uses committed content in a temporary checkout and preserves the current branch, index, and working tree. Fetch the target branch first when you need its latest remote state. The command reuses installed dependencies. Set up the dependencies required by the PR before checking it.
