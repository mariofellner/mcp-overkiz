# mcp-overkiz MCP server

MCP server for controlling lights and roller shutters/blinds using [pyoverkiz](https://github.com/iMicknl/python-overkiz-api). Works with Somfy TaHoma, TaHoma Switch, Connexoon, and all other Overkiz-compatible gateways.

## Features

This fork adds **roller shutter / blind support** on top of the original light control:

- Automatic device discovery from your Overkiz/Somfy account
- Supports positionable shutters (percentage) and up/down-only shutters
- Tested with Somfy TaHoma Switch and UpDownExteriorVenetianBlind devices

## Components

### Resources

- `light://` URI scheme for light devices (On/Off state)
- `shutter://` URI scheme for roller shutters/blinds (position or open/closed state)

### Tools

**Lights:**
- `list-lights` — List all lights and their current status
- `light-on` — Turn on a light by name
- `light-off` — Turn off a light by name

**Roller Shutters / Blinds:**
- `list-shutters` — List all shutters and their current position (0=open, 100=closed)
- `shutter-open` — Fully open a shutter by name
- `shutter-close` — Fully close a shutter by name
- `shutter-position` — Set a shutter to a specific position (0-100%)
- `shutter-stop` — Stop a moving shutter

**Discovery:**
- `list-all-devices` — List ALL Overkiz devices with their widget type (useful for debugging)

### Supported Device Widgets

**Lights:** Light, OnOff, LightController

**Shutters:** RollerShutter, PositionableRollerShutter, UpDownRollerShutter, StatefulRollerShutter, PositionableScreen, PositionableExteriorVenetianBlind, ExteriorVenetianBlind, UpDownExteriorVenetianBlind, Shutter, Blind

## Configuration

Environment variables:
- `OVERKIZ_USERNAME` — Your Overkiz/Somfy account email
- `OVERKIZ_PASSWORD` — Your Overkiz/Somfy account password
- `OVERKIZ_SERVER` — Server identifier (default: `somfy_europe`)

Available servers: `somfy_europe`, `somfy_america`, `somfy_oceania`, `atlantic_cozytouch`, `thermor_cozytouch`, `sauter_cozytouch`, `rexel`, `hi_kumo_europe`, `hi_kumo_asia`, `hi_kumo_oceania`, `nexity`, `simu_livein2`, `brandt`, `flexom`, `hexaom_hexaconnect`, `ubiwizz`

## Quickstart

### Claude Desktop / Claude Code

Add to `~/.mcp.json` or Claude Desktop config:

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

### Example Usage

Once connected, you can control your devices with natural language:

- "List all my shutters"
- "Close the bedroom shutter"
- "Open all shutters in the living room"
- "Set the bathroom shutter to 50%"
- "Stop the kitchen shutter"
- "Turn on the hallway light"
- "What devices do I have?"

## Credits

Original project by [phimage](https://github.com/phimage/mcp-overkiz). This fork adds roller shutter/blind support.
