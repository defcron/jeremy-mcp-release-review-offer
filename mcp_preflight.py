"""Inspect MCP tool discovery across two protocol revisions without calling tools."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlsplit

CLIENT = {"name": "release-preflight", "version": "1.0.0"}
STATELESS_VERSION = "2026-07-28"


def post(endpoint, method, params, request_id, headers=None):
    payload = {"jsonrpc": "2.0", "method": method, "params": params}
    if request_id is not None:
        payload["id"] = request_id

    with tempfile.TemporaryDirectory() as directory:
        header_path = Path(directory) / "headers"
        command = [
            "curl", "--silent", "--show-error", "--max-time", "10",
            "--max-filesize", "2097152", "--proto", "=https",
            "--dump-header", str(header_path),
            "--header", "Content-Type: application/json",
            "--header", "Accept: application/json, text/event-stream",
        ]
        for name, value in (headers or {}).items():
            command.extend(["--header", f"{name}: {value}"])
        command.extend(["--data-binary", "@-", endpoint])
        response = subprocess.run(command, input=json.dumps(payload), capture_output=True, text=True)
        raw_headers = header_path.read_text() if header_path.exists() else ""

    header_block = raw_headers.strip().split("\n\n")[-1].splitlines()
    if not header_block or not header_block[0].startswith("HTTP/"):
        raise RuntimeError(response.stderr.strip() or "No HTTP response")
    status = int(header_block[0].split()[1])
    fields = {name.lower(): value.strip() for name, value in
              (line.split(":", 1) for line in header_block[1:] if ":" in line)}
    transport = fields.get("content-type", "").split(";")[0]
    messages = []
    if transport == "application/json" and response.stdout.strip():
        messages.append(json.loads(response.stdout))
    elif transport == "text/event-stream":
        for event in response.stdout.split("\n\n"):
            data = "\n".join(line[5:].lstrip(" ") for line in event.splitlines()
                             if line.startswith("data:"))
            if data:
                messages.append(json.loads(data))
    matched = next((item for item in messages if isinstance(item, dict)
                    and request_id is not None and item.get("id") == request_id), {})
    result = matched.get("result") or {}
    error = matched.get("error") or {}
    session = fields.get("mcp-session-id")
    output = {
        "method": method,
        "http_status": status,
        "transport": transport or None,
        "session_issued": bool(session),
        "negotiated_version": result.get("protocolVersion"),
        "tools_on_first_page": len(result["tools"]) if isinstance(result.get("tools"), list) else None,
        "next_page": bool(result.get("nextCursor")),
        "rpc_error_code": error.get("code"),
    }
    if method == "server/discover":
        versions = result.get("supportedVersions")
        output["advertised_versions"] = versions if isinstance(versions, list) else None
    if response.returncode:
        output["transfer_exit_code"] = response.returncode
    return output, session


def inspect(endpoint):
    legacy, session = post(endpoint, "initialize", {
        "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": CLIENT,
    }, 1)
    checks = [dict(legacy, profile="legacy")]
    if legacy["negotiated_version"]:
        headers = {"MCP-Protocol-Version": legacy["negotiated_version"]}
        if session:
            headers["Mcp-Session-Id"] = session
        notice, _ = post(endpoint, "notifications/initialized", {}, None, headers)
        discovery, _ = post(endpoint, "tools/list", {}, 2, headers)
        checks.extend([dict(notice, profile="legacy"), dict(discovery, profile="legacy")])
    modern_params = {
        "_meta": {
            "io.modelcontextprotocol/protocolVersion": STATELESS_VERSION,
            "io.modelcontextprotocol/clientInfo": CLIENT,
            "io.modelcontextprotocol/clientCapabilities": {},
        },
    }
    for request_id, method in enumerate(("server/discover", "tools/list"), start=3):
        headers = {"MCP-Protocol-Version": STATELESS_VERSION, "Mcp-Method": method}
        modern, _ = post(endpoint, method, modern_params, request_id, headers)
        checks.append(dict(modern, profile=f"{STATELESS_VERSION} stateless"))
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint")
    args = parser.parse_args()
    parsed = urlsplit(args.endpoint)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        parser.error("Provide an HTTPS endpoint without embedded credentials.")
    try:
        print(json.dumps(inspect(args.endpoint), indent=2))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Could not inspect endpoint: {exc}\n")
