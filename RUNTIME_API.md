# wealihub Runtime API

This API is the first backend layer for the separate Runtime component. It manages Runtime identities, heartbeats, and versioned configuration snapshots. It does not execute scripts or accept arbitrary code.

## Transport and storage

- Local desktop API: `http://127.0.0.1:8765`.
- A remote Roblox Studio server cannot access the desktop computer's localhost. Deploy the API behind HTTPS before connecting a remote experience.
- Runtime tokens are generated once and only their SHA-256 hashes are stored. Keep each token in server-side secret storage; never place it in a Roblox LocalScript or expose it to clients.
- Runtime configuration is validated against `DEFAULT_CONFIG`; unknown fields and invalid primitive types/ranges are rejected.
- SQLite data is stored in the user's wealihub data directory.

Do not expose the current built-in HTTP server directly to the public internet. Production deployment still needs TLS termination, rate limiting, request-size controls at the reverse proxy, audit logging, secret rotation, and operational monitoring.

## Admin endpoints

First authenticate:

```http
POST /admin/login
Content-Type: application/json

{"password":"<developer password>"}
```

The response contains a bearer token with an eight-hour lifetime. Send it as `Authorization: Bearer <token>`.

### Create a Runtime identity

```http
POST /admin/runtimes
Authorization: Bearer <admin token>
Content-Type: application/json

{"label":"Studio server 1"}
```

The response contains `runtime_id` and a one-time `WHR-` token. Store that token securely in the server-side environment of the Runtime. It cannot be retrieved again from the database.

### List Runtime instances

```http
GET /admin/runtimes
Authorization: Bearer <admin token>
```

Statuses are `never_connected`, `online`, `stale`, `offline`, or `disabled`. Default thresholds are 90 seconds for online and 180 seconds for stale.

### Publish a configuration snapshot

```http
POST /admin/runtimes/<runtime_id>/config
Authorization: Bearer <admin token>
Content-Type: application/json

{"config":{"farming":{"travel_method":"Mixed","lucky_target":9}}}
```

The API merges omitted fields with the approved defaults and increments the configuration version.

### Disable a Runtime identity

```http
POST /admin/runtimes/<runtime_id>/disable
Authorization: Bearer <admin token>
Content-Type: application/json

{}
```

Disabled identities can no longer send heartbeats.

## Runtime endpoint

Send a heartbeat every 30 seconds. The sequence must increase monotonically for each Runtime identity.

```http
POST /runtime/heartbeat
Content-Type: application/json

{
  "runtime_id":"<runtime id>",
  "token":"<runtime token>",
  "sequence":1,
  "config_version":0
}
```

When the reported config version is behind, the response includes the latest validated `config` and its `config_version`. Persist the last applied version locally before reporting it on the next heartbeat. Repeated sequence numbers are idempotent; lower sequence numbers are rejected.

## Current implementation boundary

Implemented: SQLite registry, one-time Runtime tokens, token hash verification, monotonic heartbeat sequence, online/stale/offline status calculation, config versioning, schema validation, admin and Runtime HTTP endpoints, Desktop Control Center management page, and unit/integration tests.

Not yet implemented: HTTPS production hosting, token rotation, audit log, automatic push (Runtime polls through heartbeat), Lua Runtime client for Roblox Studio, and remote deployment. The API is local-only until a trusted HTTPS deployment is configured.
