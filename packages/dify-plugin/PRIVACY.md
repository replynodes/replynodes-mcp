# Privacy Policy

Plugin: ReplyNodes for Dify (`replynodes/replynodes`)

## What the plugin sends, and where

The plugin is a thin client for the ReplyNodes API at `https://api.replynodes.com`. When a tool runs, the plugin sends an HTTPS request to that API containing:

- your ReplyNodes API key, as an `Authorization: Bearer` header;
- the tool inputs you or your workflow provide: URLs (URL to Markdown, Crawl, Brand Lookup), search queries and options (Web Search), and domains (Brand Lookup, Logo Lookup), plus the optional limits and selectors for those tools.

The API key is also sent to `GET /v1/agent/status` when you save the credential, to check that it is valid.

The ReplyNodes service then fetches the requested web pages or looks up the requested data and returns the result to the plugin. How ReplyNodes handles requests and data is described in the ReplyNodes privacy policy: https://replynodes.com/privacy/

## What the plugin stores

The plugin itself stores nothing. It keeps no database, files, cache or logs of tool inputs or results. The API key is held only in Dify's encrypted provider credential storage and is used from memory at request time. The plugin does not write the API key, tool inputs or API responses to logs, and error messages it raises do not contain the API key.

## Other third parties

The plugin sends data to no service other than the ReplyNodes API. It contains no analytics or telemetry.

## Data you should not send

Tool inputs are sent to ReplyNodes as-is. Do not put secrets, personal data or private URLs (for example URLs that contain access tokens) into tool inputs unless you are comfortable with them being processed by ReplyNodes.

## Contact

support@replynodes.com
