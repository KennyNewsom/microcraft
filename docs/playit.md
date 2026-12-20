# External connections through playit.gg

## Requirements

- A working [Microcraft installation](../README.md), including the flashed micro:bit,
  Node.js, Python, and the Java compatibility setup for the Windows launcher.
- A Playit account and the [Windows agent](https://playit.gg/download/windows)
  on the server PC. Run the agent and follow its link to associate it with your account.
- For automatic startup through **Start Microcraft.bat**, install the agent as
  the Windows service `playitd`. Check with `Get-Service playitd` in PowerShell.
  The manual launch option below also works with the standalone agent.
- A signed-in Minecraft Java account for each player.

## Connect the tunnel

1. Select the linked computer in the [Playit dashboard](https://playit.gg/account/tunnels)
   and create a **Minecraft Java** TCP tunnel. A Bedrock UDP tunnel cannot carry Java traffic.

| Setting | Value |
| --- | --- |
| Local address | `127.0.0.1` |
| Local port | `25565` |
| Proxy Protocol | **None** |

Microcraft expects the normal Minecraft handshake. Do not enable HAProxy PROXY
headers: this bridge does not parse them. [playit's explanation](https://playit.gg/support/what-is-proxy-protocol/).
No router port-forward or additional inbound firewall rule is required for the
same-PC tunnel. The public playit address belongs in friends' Minecraft clients,
not in `MICROCRAFT_HOST` or the tunnel's local target.

2. In the Microcraft folder, copy [microcraft.example.json](../microcraft.example.json)
   to `microcraft.local.json`. If the local file exists, merge the `playit` section
   into it so you keep your board settings. Git ignores the local file.

```json
{
  "playit": {
    "enabled": true,
    "publicAddress": "your-server.gg",
    "localIP": "127.0.0.1",
    "port": 25565
  }
}
```

3. Replace `your-server.gg` with the tunnel's public address, including its port
   if supplied. This field only controls the join message. The dashboard controls
   routing. Match `localIP` and `port` to the tunnel's local target.
4. Stop any previous bridge, reset the micro:bit and wait for **L**. Run
   **Start Microcraft.bat**. It starts the service if needed. Alternatively,
   keep the agent running yourself and launch the bridge from PowerShell:

```powershell
npm.cmd run start:playit
```

With the example settings, after 10,000 exact echoes the bridge listens on `127.0.0.1:25565` with
Minecraft account verification enabled. Friends use the tunnel's public address
in **Minecraft Java 26.1, 26.2 or 26.3**. On this PC, use `localhost:25565`. Initial terrain
streaming still takes about 14 seconds. The tunnel does not change MCU gameplay,
the four-player limit, RAM capacity, world saves, or the startup gate.

The agent must stay online while players connect. The public port can differ from
the local port; use exactly the address/port playit provides. Java tunnel hostnames
may use DNS SRV records, allowing players to omit an explicit port.

## Optional settings

Set `enabled` to `false` to skip service startup and the public join message.
This does not stop an existing agent or disable a dashboard tunnel. Disable
the tunnel in Playit to cut off public access. The explicit `start:playit`
command forces Playit mode. Environment settings override the JSON listener.

- `MICROCRAFT_LISTEN_PORT`: local listener port, default `25565`. Match it in playit.
- `MICROCRAFT_HOST`: local bind address. Playit mode defaults to `127.0.0.1`.
  Set `0.0.0.0` if direct LAN connections are also needed.
- `MICROCRAFT_NETWORK=playit`: enables the same defaults with `npm.cmd start`.
- `MICROCRAFT_ONLINE_MODE=true|false`: explicit authentication override. Public
  and LAN modes default to `true`; players need valid Minecraft Java accounts.
  Use `--test-player` on the bridge for a private movement-only bot.

Ordinary `npm.cmd start` also verifies accounts by default. Environment
overrides persist in the PowerShell session, so remove an old override before
expecting the profile default to apply.

## Checking the tunnel

```powershell
node tools/check_endpoint.js YOUR-PLAYIT-HOSTNAME
# Or, when playit gives an explicit port:
node tools/check_endpoint.js YOUR-PLAYIT-HOSTNAME 12345
```

This checks Minecraft status without occupying a player slot. If local status
works but the public address fails, check the playit agent is online and that the
tunnel targets the exact local address/port above with Proxy Protocol disabled.
Authentication and actual gameplay still require a signed-in Minecraft client.

Run `npm.cmd run setup:versions` once with JDK 17+ installed. The bridge launches
ViaProxy automatically on the configured public port and binds its internal
26.1 backend to a random loopback port. Profiles are handed off with a temporary
secret and matched to the backend connection before login. The internal listener
rejects connections that did not complete this handoff. Point the tunnel at
the configured listener, never the internal backend or control panel.

## Chat and skins

Authenticated mode forwards Mojang's signed skin properties and validates player
chat certificates, message signatures, and acknowledgement history. Player chat
is relayed unchanged using Java 26.1 signed chat packets. Reconnect after updating
the bridge to receive the new profile and secure-chat configuration. If Minecraft
reports an expired chat key, restart the game to refresh its account certificate.

The normal listener advertises and enforces secure chat. The keys belong to the
players and are issued by Mojang; no server certificate purchase is necessary.
Explicit `MICROCRAFT_ONLINE_MODE=false` keeps the unverified-chat warning.

Offline LAN/test mode has no authenticated skin profile and uses system messages
for unsigned chat; it does not advertise secure chat. Slash commands are not
implemented. Authentication and chat processing run on the PC and do not consume
the micro:bit's chunk memory.
