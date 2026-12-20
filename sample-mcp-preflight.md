# Sample MCP Tool Discovery Report

Checked on December 1, 2026, using the accompanying Python preflight script and curl. The endpoints are publicly documented deployments. The checks used anonymous HTTP requests and covered discovery only.

| Deployment | Handshake `initialize` | Handshake `tools/list` | Stateless `server/discover` | Stateless `tools/list` |
| --- | --- | --- | --- | --- |
| [Unofficial Internet Archive MCP](https://archivedotorg-mcp-unofficial.defcronyke.workers.dev/mcp) | HTTP 200, JSON | HTTP 200, 17 tools | HTTP 400 | HTTP 400 |
| [Servo MCP](https://servo-mcp.defcronyke.workers.dev/mcp) | HTTP 200, server-sent events | HTTP 200, 28 tools | HTTP 200, advertises `2026-07-28` | HTTP 200, 28 tools |

Both endpoints negotiated `2025-11-25`, returned HTTP 202 for the initialized notification, and returned their tool lists without a pagination cursor. Servo also completed both stateless requests for the [July 2026 protocol revision](https://blog.modelcontextprotocol.io/posts/2026-07-28/). Configure clients for the handshake flow when connecting to the archive endpoint.

On November 30, the independent MCP Drift Watch probe also found 17 tools on the unofficial archive connector over `2025-11-25`. The maintainers merged it into their daily watch. [Probe results](https://github.com/flanj-io/mcp-drift-watch/issues/21) · [Merged watch entry](https://github.com/flanj-io/mcp-drift-watch/pull/23)

## Reproduce

Save the accompanying `mcp_preflight.py` and run it with Python 3 and curl.

```sh
python3 mcp_preflight.py https://archivedotorg-mcp-unofficial.defcronyke.workers.dev/mcp
python3 mcp_preflight.py https://servo-mcp.defcronyke.workers.dev/mcp
```
