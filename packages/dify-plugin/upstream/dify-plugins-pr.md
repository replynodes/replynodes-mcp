<!--
Prepared, NOT opened. Target repository: langgenius/dify-plugins
Package path to add: replynodes/replynodes/replynodes-0.1.0.difypkg
(built from this directory: packages/dify-plugin/dist-pkg/replynodes-0.1.0.difypkg)
Suggested PR title: Add replynodes/replynodes 0.1.0
-->

# Plugin Submission

## Plugin information

- **Author**: replynodes
- **Plugin name**: replynodes
- **Version**: 0.1.0
- **Source repository**: https://github.com/replynodes/replynodes-mcp/tree/master/packages/dify-plugin
- **Contact**: support@replynodes.com

## Submission type

- [x] New plugin
- [ ] Version update

## What changed

New tool plugin for the ReplyNodes API (https://replynodes.com). One provider with one credential (`replynodes_api_key`, secret-input, validated with `GET /v1/agent/status`) and five tools:

- URL to Markdown (`/v1/webcontext/scrape`)
- Web Search (`/v1/web/search`)
- Crawl Site (`/v1/webcontext/crawl`)
- Brand Lookup (`/v1/brand/retrieve`)
- Logo Lookup (`/v1/brand/logo`)

Tags: `search`, `rag`. Labels and descriptions are provided in `en_US` and `zh_Hans`. Because this is a new plugin, the PR adds the plugin source and the packaged `replynodes/replynodes/replynodes-0.1.0.difypkg` under `replynodes/replynodes/`, as the repository README describes for new plugins. Exclude `tests/`, `upstream/`, `.venv/` and caches from the PR; only runtime sources, docs and the package are needed.

## Risk level

- [ ] Low risk
- [ ] Medium risk
- [x] High risk

Reason: URL to Markdown and Crawl Site take user-provided URLs and have the ReplyNodes service fetch and crawl them, which the requirements classify as crawling arbitrary URLs. All requests go to the fixed host `https://api.replynodes.com`; the plugin itself makes no request to a user-supplied URL.

## Required checks

- [x] I have read and followed the [Marketplace submission requirements](https://github.com/langgenius/dify-plugins/blob/main/docs/plugin-submission-requirements.md).
- [x] I have read and comply with the [Plugin Development Guidelines](https://docs.dify.ai/en/develop-plugin/publishing/standards/contributor-covenant-code-of-conduct).
- [ ] I tested this plugin on Dify Community Edition and Dify Cloud, or documented any limitation below.
- [x] The package contains only files needed at runtime.
- [x] The package does not contain secrets, local credentials, `.env` files, `.git` directories, virtual environments, caches, logs, or IDE files.
- [x] The package does not contain executables or bundled binaries, or I explained why they are required below.
- [x] The plugin README includes setup steps, usage instructions, required APIs or credentials, connection requirements, and the source repository link.
- [x] The plugin includes `PRIVACY.md` or a hosted privacy policy, and `manifest.yaml` references it.
- [x] All user-facing text is primarily in English, with any localized README files following the [i18n guidance](https://docs.dify.ai/en/develop-plugin/features-and-specs/plugin-types/multilingual-readme).

## Security and privacy notes

- Arbitrary URL fetching and crawling: URL to Markdown and Crawl Site pass a user-provided `http`/`https` URL to the ReplyNodes API, which fetches it server-side. Other schemes (`file:`, `ftp:`, `javascript:` and so on) and URLs without a host are rejected by the plugin before any request is made. The plugin never connects to the user-supplied URL itself.
- User-controlled network destination: none. The only destination is `https://api.replynodes.com` (redirects are not followed).
- Inputs: URLs, domains (Logo Lookup requires a bare domain), `max_pages` 1 to 50, `max_depth` 1 to 3, `limit` 1 to 50, `page` 1 or 2 and `max_chars` up to 1048576 are validated and range-checked.
- Timeouts: every request has a timeout (30 s; 100 s for crawl).
- Credentials: the API key is sent only as a Bearer header, is not logged, and is removed from error messages. Error messages are built from the HTTP status, API error code and `request_id`.
- Data: the plugin sends the API key and the tool inputs to api.replynodes.com and stores nothing itself. See `PRIVACY.md` in the package. No sensitive-category data (health, financial, biometric, children, authentication, location) is handled by design.
- No command/code/SQL execution, filesystem access, browser automation or bundled binaries.
- Dependencies: `dify_plugin>=0.4.0,<0.12.0` and `requests>=2.31.0,<3.0.0`.

## Local validation

```
# unit tests (HTTP mocked, Python 3.12 uv venv, dify_plugin 0.11.2)
$ .venv/bin/python -m pytest
42 passed

# package
$ dify plugin package dify-plugin -o dify-plugin/dist-pkg/replynodes-0.1.0.difypkg
INFO plugin packaged successfully     (Dify plugin CLI 0.6.20; 24 files, no tests/caches/venv/.env)

# governance scripts from langgenius/dify-plugins, against replynodes/replynodes/replynodes-0.1.0.difypkg
check_manifest_tags.py     -> 0 errors
check_packaging_rules.py   -> 0 blocking findings, 0 warnings
check_near_duplicates.py   -> 0 blocking findings, 0 warnings
```

Not done: a run against a live ReplyNodes API (needs an API key) and an install test on Dify CE / Dify Cloud. Those boxes are left unchecked in "Required checks" until they are done; tick or explain before opening the PR.

## Reviewer notes

- Single multi-tool plugin; there are no sibling plugins from this author.
- `manifest.yaml` tags are limited to `search` and `rag` because the Dify plugin SDK (0.11.2) validates tags against a smaller enum than the Marketplace vocabulary (it rejects `document`).
- Source repository: a separate standalone repository is not required. The requirements ask for a link to the source repository in the README; it points to the public monorepo subdirectory `replynodes/replynodes-mcp/packages/dify-plugin` (the same repository holds the `@replynodes/mcp` package). The `.difypkg` also contains the full Python source (no build step).
