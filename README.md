# mcp-overkiz

> MCP server for controlling Somfy roller shutters, blinds, and lights via the Overkiz API.
> Works with **TaHoma**, **TaHoma Switch**, **Connexoon**, and all Overkiz-compatible gateways.

Built on [pyoverkiz](https://github.com/iMicknl/python-overkiz-api). This fork extends the [original project](https://github.com/phimage/mcp-overkiz) with roller shutter/blind support, tilt control, favorite positions, scenario execution, and device identification.

---

## Tools

### Roller Shutters & Blinds

| Tool | Description |
|------|-------------|
| `list-shutters` | List all shutters with current state and supported features |
| `shutter-open` | Fully open a shutter |
| `shutter-close` | Fully close a shutter |
| `shutter-stop` | Stop a moving shutter |
| `shutter-position` | Set shutter to specific position (0-100%, positionable shutters only) |
| `shutter-my` | Move to saved favorite position (Somfy "My" button) |
| `shutter-tilt` | Tilt slats up (more light) or down (less light) for venetian blinds |
| `shutter-identify` | Briefly jog a shutter to identify which physical device it is |

### Lights

| Tool | Description |
|------|-------------|
| `list-lights` | List all lights with current on/off status |
| `light-on` | Turn on a light |
| `light-off` | Turn off a light |

### Scenarios

| Tool | Description |
|------|-------------|
| `list-scenarios` | List all TaHoma scenarios configured in the Somfy app |
| `run-scenario` | Execute a scenario by name (e.g. "Guten Morgen", "Nacht") |

### Discovery

| Tool | Description |
|------|-------------|
| `list-all-devices` | List ALL Overkiz devices with widget types and available commands |

---

## Setup

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OVERKIZ_USERNAME` | Yes | Your Somfy/Overkiz account email |
| `OVERKIZ_PASSWORD` | Yes | Your Somfy/Overkiz account password |
| `OVERKIZ_SERVER` | No | Server region (default: `somfy_europe`) |

<details>
<summary>Available server regions</summary>

`somfy_europe` `somfy_america` `somfy_oceania` `atlantic_cozytouch` `thermor_cozytouch` `sauter_cozytouch` `rexel` `hi_kumo_europe` `hi_kumo_asia` `hi_kumo_oceania` `nexity` `simu_livein2` `brandt` `flexom` `hexaom_hexaconnect` `ubiwizz`
</details>

### Claude Desktop / Claude Code

Add to `~/.mcp.json` or `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "overkiz": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/mariofellner/mcp-overkiz.git", "mcp-overkiz"],
      "env": {
        "OVERKIZ_USERNAME": "your-email@example.com",
        "OVERKIZ_PASSWORD": "your-password",
        "OVERKIZ_SERVER": "somfy_europe"
      }
    }
  }
}
```

### Development

```bash
git clone https://github.com/mariofellner/mcp-overkiz.git
cd mcp-overkiz
uv run mcp-overkiz
```

---

## Usage Examples

Once connected, control your devices with natural language:

**Shutters:**
- "List all my shutters"
- "Close the bedroom shutter"
- "Open all living room shutters"
- "Tilt the bathroom slats down for privacy"
- "Move the kitchen shutter to my favorite position"
- "Which shutter is 'Gang oben'? Identify it."

**Scenarios:**
- "Run the 'Nacht' scenario"
- "What scenarios do I have?"
- "Execute 'Guten Morgen'"

**Lights:**
- "Turn on the hallway light"
- "List all lights"

**Discovery:**
- "What devices are connected to my TaHoma?"

---

## Supported Devices

**Lights:** Light, OnOff, LightController

**Shutters/Blinds:** RollerShutter, PositionableRollerShutter, UpDownRollerShutter, StatefulRollerShutter, PositionableScreen, PositionableExteriorVenetianBlind, ExteriorVenetianBlind, UpDownExteriorVenetianBlind, Shutter, Blind

The server automatically detects device capabilities and only exposes relevant tools (e.g. `shutter-tilt` only appears if your devices support tilt commands).

---

## Credits

Original project by [phimage](https://github.com/phimage/mcp-overkiz).
