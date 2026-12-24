# wealihub Developer Console

This is the first key-management implementation for wealihub 2.0.0.

## Components

- \`control_center/key_service.py\`: SQLite-backed key API.
- \`developer_console.py\`: password-protected desktop key manager.
- \`roblox_studio/KeyGate.server.lua\`: server-side example for an experience you own in Roblox Studio. It is not an executor script.

## Start the API (Windows PowerShell)

Set a private developer password before starting the API:

\`\`\`powershell
$env:WEALIHUB_ADMIN_PASSWORD = "use-a-long-unique-password"
python -m control_center.key_service
\`\`\`

The API binds to 127.0.0.1:8765 by default. In another terminal:

\`\`\`powershell
python developer_console.py
\`\`\`

Optional settings:

- \`WEALIHUB_API_HOST\` — defaults to \`127.0.0.1\`.
- \`WEALIHUB_API_PORT\` — defaults to \`8765\`.
- \`WEALIHUB_API_URL\` — desktop console API address.
- \`WEALIHUB_ADMIN_PASSWORD\` — required; never hardcode it in source.
- \`WEALIHUB_KEY_DB\` — SQLite database path.

## Key behavior

- Keys are generated with a cryptographically secure random generator.
- Only SHA-256 hashes are stored in SQLite.
- The raw key is shown once at creation; save it securely.
- Keys can be listed, assigned labels, given an expiry, and revoked.
- Runtime verification returns only whether the key is currently valid.
- Admin bearer tokens expire after eight hours and are held in server memory.

## Deployment requirements

The local API is for development and desktop testing. A Roblox Studio server cannot reach your PC's localhost. For a live experience, deploy the API behind HTTPS on a trusted host, set a strong developer password, restrict administrative routes, configure backups and rate limits, and set \`API_BASE\` in the Lua example to that HTTPS address. Do not expose the development HTTP listener directly to the internet.

The Lua example must be placed in ServerScriptService in your own Roblox Studio experience, with HttpService enabled. Do not put secret keys in a LocalScript or trust a client-side authorization result.

## Current limitations

This is an initial implementation, not a production-ready licensing platform. It still needs automated tests, request rate limiting, admin account provisioning/rotation, audit history, and hardened deployment configuration. No runtime injection or third-party executor integration is included.
