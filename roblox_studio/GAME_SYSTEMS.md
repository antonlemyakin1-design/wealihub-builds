# Roblox Studio integration boundary

The Game Systems page in the desktop app stores a local configuration profile. Its switches do not execute gameplay automation and do not connect to a third-party Roblox experience.

## Supported development target

These modules are intended only for an experience the project owner controls in Roblox Studio, using server-authoritative game logic and documented Roblox APIs.

- **Auto Farm** — configuration placeholder for a legitimate resource/reward loop implemented by the experience server.
- **PvP Training** — configuration placeholder for a training arena, practice targets and non-production test telemetry. It does not automate combat or target other players.
- **SBR Mode** — configuration placeholder for an owned game's queue, lobby and match lifecycle.
- **Auto Sell** — configuration placeholder for server-validated inventory sorting and sale rules.

## Configuration

The desktop app stores these options under `game_systems` in `data/settings.json`:

- `auto_farm`, `pvp_training`, `sbr_mode`, `auto_sell`: booleans
- `farm_target`: `Resources`, `Quest Rewards`, or `Training NPCs`
- `sell_limit`: `Common`, `Uncommon`, `Rare`, or `Epic`

These values are preferences only until an authorized Studio server integration is implemented. Never trust a client-provided setting to grant currency, items, wins, combat damage, or access. Validate rewards and state changes on the server.

No code is included for injecting into Real Executor, automating another creator's game, bypassing game protections, or manipulating other players' sessions.
