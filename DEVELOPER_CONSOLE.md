# wealihub License System

## License durations

The developer console creates keys for exactly:
- 1 day
- 7 days
- 15 days
- 30 days
- Forever

The selected duration starts on the first successful activation, not when you generate the key. The API calculates expiry using server UTC time and stores the activation timestamp, so unused keys do not lose time. A forever key has no expiry. Revoked keys stop validating. Runtime validation returns validity, server time, activation time, expiry and remaining seconds.

## Roblox Studio example

This implementation uses official Roblox Studio APIs, not a third-party executor.

1. Deploy \`control_center/key_service.py\` on a trusted host with HTTPS.
2. Set \`WEALIHUB_ADMIN_PASSWORD\` before starting the API.
3. Set \`API_BASE\` in \`roblox_studio/KeyGate.server.lua\` to the deployed HTTPS API.
4. Enable HttpService requests in your own Roblox experience.
5. Put \`KeyGate.server.lua\` in \`ServerScriptService\`.
6. Put \`KeyActivation.client.lua\` in \`StarterPlayer/StarterPlayerScripts\`.

The LocalScript displays the activation window. The server script calls the license API and sets \`WealiHubAuthorized\` on the Player. It rechecks active keys every 60 seconds so revocations and expiry are enforced server-side. Your own server-side game features must check this attribute before granting licensed functionality.

## Desktop application setup

При запуске `main.py` приложение запрашивает пароль разработчика, если `WEALIHUB_ADMIN_PASSWORD` не задана. Введённый пароль используется только в памяти текущего процесса и не сохраняется в файлах. Поэтому его потребуется ввести снова при следующем запуске. Если окно пароля закрыть или оставить пустым, основное приложение запустится, но Developer Console останется недоступна.

## Local developer setup

\`\`\`powershell
$env:WEALIHUB_ADMIN_PASSWORD = "use-a-long-unique-password"
python -m control_center.key_service
\`\`\`

In a second terminal:

\`\`\`powershell
python developer_console.py
\`\`\`

The local API binds to 127.0.0.1:8765 by default. A Roblox server cannot reach your PC's localhost; deploy the API over HTTPS for a live experience.

## Security notes

The API stores only SHA-256 key hashes. The raw key is displayed once when generated. Do not embed admin credentials in Lua or a client script. The Roblox client only submits the key; validation happens on the server. Never authorize licensed functionality based only on client-side UI state.

This is an initial implementation. Rate limiting, audit events and production deployment hardening remain outstanding. Unit tests are in `tests/test_license_service.py` and run through GitHub Actions on pushes and pull requests.
