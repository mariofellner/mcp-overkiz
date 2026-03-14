import asyncio
import os
import urllib.parse

from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server import NotificationOptions, Server
import mcp.server.stdio
from pydantic import AnyUrl

from pyoverkiz.client import OverkizClient
from pyoverkiz.models import Command
from pyoverkiz.enums import ExecutionState
from pyoverkiz.const import SUPPORTED_SERVERS

# Overkiz configuration (get from environment variables)
OVERKIZ_USERNAME = os.environ.get("OVERKIZ_USERNAME", "")
OVERKIZ_PASSWORD = os.environ.get("OVERKIZ_PASSWORD", "")
OVERKIZ_SERVER = os.environ.get("OVERKIZ_SERVER", "somfy_europe")

# Overkiz client and devices cache
overkiz_client = None
light_devices = {}
shutter_devices = {}
scenarios = []

# Widget keywords for device type detection
LIGHT_WIDGETS = ("Light", "OnOff", "LightController")
SHUTTER_WIDGETS = (
    "RollerShutter", "PositionableRollerShutter",
    "UpDownRollerShutter", "StatefulRollerShutter",
    "PositionableScreen", "PositionableExteriorVenetianBlind",
    "ExteriorVenetianBlind", "UpDownExteriorVenetianBlind",
    "Shutter", "Blind",
)

server = Server("overkiz-mcp")


async def initialize_overkiz_client():
    global overkiz_client, light_devices, shutter_devices, scenarios

    if not OVERKIZ_USERNAME or not OVERKIZ_PASSWORD:
        print("Overkiz credentials not configured. Set OVERKIZ_USERNAME and OVERKIZ_PASSWORD environment variables.")
        return False

    overkiz_server = SUPPORTED_SERVERS.get(OVERKIZ_SERVER)
    if not overkiz_server:
        print("Overkiz server not configured. Set OVERKIZ_SERVER environment variable.")
        return False

    overkiz_client = OverkizClient(
        username=OVERKIZ_USERNAME,
        password=OVERKIZ_PASSWORD,
        server=overkiz_server,
    )
    await overkiz_client.login()

    devices = await overkiz_client.get_devices()

    for device in devices:
        widget = device.widget or ""
        if any(kw in widget for kw in LIGHT_WIDGETS):
            light_devices[device.label] = device
        if any(kw in widget for kw in SHUTTER_WIDGETS):
            shutter_devices[device.label] = device

    try:
        scenarios = await overkiz_client.get_scenarios()
    except Exception:
        scenarios = []

    print(f"Discovered {len(light_devices)} lights, {len(shutter_devices)} shutters, {len(scenarios)} scenarios")
    return True


# --------------- helpers ---------------

def _get_state_value(device, state_name):
    try:
        for s in device.states:
            if s.name == state_name:
                return s.value
    except Exception:
        pass
    return None


async def _get_fresh_state(device, state_name):
    try:
        states = await overkiz_client.get_state(device.device_url)
        for s in states:
            if s.name == state_name:
                return s.value
    except Exception:
        pass
    return None


async def _execute_and_wait(device, commands):
    execution_id = await overkiz_client.execute_commands(
        device.device_url, commands
    )
    current = await overkiz_client.get_current_execution(execution_id)
    while current and current.state != ExecutionState.COMPLETED:
        await asyncio.sleep(1)
        current = await overkiz_client.get_current_execution(execution_id)
    await server.request_context.session.send_resource_list_changed()


def _text(msg):
    return [types.TextContent(type="text", text=msg)]


def _find_shutter(name):
    if not shutter_devices:
        return None, _text("No shutter devices available.")
    if name not in shutter_devices:
        available = ", ".join(shutter_devices.keys())
        return None, _text(f"Shutter '{name}' not found. Available: {available}")
    return shutter_devices[name], None


def _has_command(device, cmd_name):
    if device.definition and device.definition.commands:
        return any(c.command_name == cmd_name for c in device.definition.commands)
    return False


# --------------- resources ---------------

@server.list_resources()
async def handle_list_resources() -> list[types.Resource]:
    resources = []

    for light_name, device in light_devices.items():
        state = _get_state_value(device, "core:OnOffState")
        state_str = ("On" if state else "Off") if state is not None else "Unknown"
        encoded = urllib.parse.quote(light_name)
        resources.append(
            types.Resource(
                uri=AnyUrl(f"light://{encoded}"),
                name=f"Light: {light_name}",
                description=f"Overkiz light: {light_name} ({state_str})",
                mimeType="application/json",
            )
        )

    for shutter_name, device in shutter_devices.items():
        position = _get_state_value(device, "core:ClosureState")
        pos_str = f"{position}% closed" if position is not None else "Unknown"
        encoded = urllib.parse.quote(shutter_name)
        resources.append(
            types.Resource(
                uri=AnyUrl(f"shutter://{encoded}"),
                name=f"Shutter: {shutter_name}",
                description=f"Overkiz shutter: {shutter_name} ({pos_str})",
                mimeType="application/json",
            )
        )

    return resources


@server.read_resource()
async def handle_read_resource(uri: AnyUrl) -> str:
    uri_str = str(uri)

    if uri_str.startswith("light://"):
        light_name = urllib.parse.unquote(uri_str.replace("light://", ""))
        if light_name not in light_devices:
            raise ValueError(f"Light not found: {light_name}")
        state = _get_state_value(light_devices[light_name], "core:OnOffState")
        state_str = ("On" if state else "Off") if state is not None else "Unknown"
        return f'{{"name": "{light_name}", "state": "{state_str}"}}'

    if uri_str.startswith("shutter://"):
        shutter_name = urllib.parse.unquote(uri_str.replace("shutter://", ""))
        if shutter_name not in shutter_devices:
            raise ValueError(f"Shutter not found: {shutter_name}")
        position = _get_state_value(shutter_devices[shutter_name], "core:ClosureState")
        pos_str = str(position) if position is not None else "Unknown"
        return f'{{"name": "{shutter_name}", "position": "{pos_str}"}}'

    raise ValueError(f"Unsupported URI scheme: {uri}")


@server.list_prompts()
async def handle_list_prompts() -> list[types.Prompt]:
    return []


@server.get_prompt()
async def handle_get_prompt(
    name: str, arguments: dict[str, str] | None
) -> types.GetPromptResult:
    raise ValueError(f"Unknown prompt: {name}")


# --------------- tools ---------------

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    tools = []

    if light_devices:
        tools.extend([
            types.Tool(
                name="list-lights",
                description="List all available lights and their current status",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="light-on",
                description="Turn on a light by name",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Light name"}},
                    "required": ["name"],
                },
            ),
            types.Tool(
                name="light-off",
                description="Turn off a light by name",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Light name"}},
                    "required": ["name"],
                },
            ),
        ])

    if shutter_devices:
        tools.extend([
            types.Tool(
                name="list-shutters",
                description="List all roller shutters / blinds and their current state",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="shutter-open",
                description="Fully open a roller shutter by name",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Shutter name"}},
                    "required": ["name"],
                },
            ),
            types.Tool(
                name="shutter-close",
                description="Fully close a roller shutter by name",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Shutter name"}},
                    "required": ["name"],
                },
            ),
            types.Tool(
                name="shutter-position",
                description="Set a roller shutter to a specific position (0=fully open, 100=fully closed). Only works on positionable shutters.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Shutter name"},
                        "position": {"type": "integer", "description": "Target position 0-100 (0=open, 100=closed)", "minimum": 0, "maximum": 100},
                    },
                    "required": ["name", "position"],
                },
            ),
            types.Tool(
                name="shutter-stop",
                description="Stop a roller shutter that is currently moving",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Shutter name"}},
                    "required": ["name"],
                },
            ),
            types.Tool(
                name="shutter-my",
                description="Move a roller shutter to its saved favorite position (Somfy 'My' button)",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Shutter name"}},
                    "required": ["name"],
                },
            ),
            types.Tool(
                name="shutter-tilt",
                description="Tilt the slats/lamellae of a venetian blind up or down for light control without fully opening/closing",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Shutter name"},
                        "direction": {"type": "string", "enum": ["up", "down"], "description": "'up' tilts slats open (more light), 'down' tilts slats closed (less light)"},
                    },
                    "required": ["name", "direction"],
                },
            ),
            types.Tool(
                name="shutter-identify",
                description="Briefly jog a roller shutter so you can identify which physical shutter it is",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Shutter name"}},
                    "required": ["name"],
                },
            ),
        ])

    if scenarios:
        tools.extend([
            types.Tool(
                name="list-scenarios",
                description="List all TaHoma scenarios configured in the Somfy app",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="run-scenario",
                description="Execute a TaHoma scenario by name (e.g. 'Nacht', 'Guten Morgen', 'Alle öffnen')",
                inputSchema={
                    "type": "object",
                    "properties": {"name": {"type": "string", "description": "Scenario name (exact match)"}},
                    "required": ["name"],
                },
            ),
        ])

    # Always provide a list-all-devices tool for discovery
    tools.append(
        types.Tool(
            name="list-all-devices",
            description="List ALL Overkiz devices with their widget type and available commands (useful for debugging)",
            inputSchema={"type": "object", "properties": {}},
        )
    )

    return tools


@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:

    # ---- list all devices (debug/discovery) ----
    if name == "list-all-devices":
        devices = await overkiz_client.get_devices()
        lines = []
        for d in devices:
            cmds = []
            if d.definition and d.definition.commands:
                cmds = [c.command_name for c in d.definition.commands]
            cmd_str = f"  commands: {cmds}" if cmds else ""
            lines.append(f"- {d.label}  [widget: {d.widget}]{cmd_str}")
        return _text("All Overkiz devices:\n" + "\n".join(lines) if lines else "No devices found.")

    # ---- lights ----
    if name == "list-lights":
        if not light_devices:
            return _text("No light devices available.")
        info = []
        for light_name, device in light_devices.items():
            state = await _get_fresh_state(device, "core:OnOffState")
            info.append(f"- {light_name}: {state if state is not None else 'Unknown'}")
        return _text("Available lights:\n" + "\n".join(info))

    if name == "light-on":
        light_name = (arguments or {}).get("name", "")
        if light_name not in light_devices:
            return _text(f"Light '{light_name}' not found. Available: {', '.join(light_devices.keys())}")
        try:
            await _execute_and_wait(light_devices[light_name], [Command("on")])
            return _text(f"Turned on '{light_name}'")
        except Exception as e:
            return _text(f"Failed to turn on '{light_name}': {e}")

    if name == "light-off":
        light_name = (arguments or {}).get("name", "")
        if light_name not in light_devices:
            return _text(f"Light '{light_name}' not found. Available: {', '.join(light_devices.keys())}")
        try:
            await _execute_and_wait(light_devices[light_name], [Command("off")])
            return _text(f"Turned off '{light_name}'")
        except Exception as e:
            return _text(f"Failed to turn off '{light_name}': {e}")

    # ---- shutters ----
    if name == "list-shutters":
        if not shutter_devices:
            return _text("No shutter devices available.")
        info = []
        for shutter_name, device in shutter_devices.items():
            position = await _get_fresh_state(device, "core:ClosureState")
            open_closed = await _get_fresh_state(device, "core:OpenClosedState")
            has_tilt = _has_command(device, "tiltPositive")
            has_my = _has_command(device, "my")
            features = []
            if has_tilt:
                features.append("tilt")
            if has_my:
                features.append("my")
            feat_str = f" [{', '.join(features)}]" if features else ""
            if position is not None:
                pos_str = f"{position}% closed"
            elif open_closed is not None:
                pos_str = str(open_closed)
            else:
                pos_str = "up/down only"
            info.append(f"- {shutter_name}: {pos_str}{feat_str}")
        return _text("Available shutters:\n" + "\n".join(info))

    if name == "shutter-open":
        shutter_name = (arguments or {}).get("name", "")
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        try:
            await _execute_and_wait(device, [Command("open")])
            return _text(f"Opening '{shutter_name}'")
        except Exception as e:
            return _text(f"Failed to open '{shutter_name}': {e}")

    if name == "shutter-close":
        shutter_name = (arguments or {}).get("name", "")
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        try:
            await _execute_and_wait(device, [Command("close")])
            return _text(f"Closing '{shutter_name}'")
        except Exception as e:
            return _text(f"Failed to close '{shutter_name}': {e}")

    if name == "shutter-position":
        shutter_name = (arguments or {}).get("name", "")
        position = (arguments or {}).get("position", 0)
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        if not _has_command(device, "setClosure"):
            return _text(f"'{shutter_name}' is an up/down-only shutter and does not support positioning. Use shutter-open, shutter-close, or shutter-my instead.")
        try:
            await _execute_and_wait(device, [Command("setClosure", [position])])
            return _text(f"Setting '{shutter_name}' to {position}% closed")
        except Exception as e:
            return _text(f"Failed to set position for '{shutter_name}': {e}")

    if name == "shutter-stop":
        shutter_name = (arguments or {}).get("name", "")
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        try:
            await _execute_and_wait(device, [Command("stop")])
            return _text(f"Stopped '{shutter_name}'")
        except Exception as e:
            return _text(f"Failed to stop '{shutter_name}': {e}")

    if name == "shutter-my":
        shutter_name = (arguments or {}).get("name", "")
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        if not _has_command(device, "my"):
            return _text(f"'{shutter_name}' does not support the 'my' favorite position command.")
        try:
            await _execute_and_wait(device, [Command("my")])
            return _text(f"Moving '{shutter_name}' to favorite (My) position")
        except Exception as e:
            return _text(f"Failed to move '{shutter_name}' to My position: {e}")

    if name == "shutter-tilt":
        shutter_name = (arguments or {}).get("name", "")
        direction = (arguments or {}).get("direction", "up")
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        cmd = "tiltPositive" if direction == "up" else "tiltNegative"
        if not _has_command(device, cmd):
            return _text(f"'{shutter_name}' does not support tilt commands.")
        try:
            await _execute_and_wait(device, [Command(cmd)])
            return _text(f"Tilting '{shutter_name}' slats {direction}")
        except Exception as e:
            return _text(f"Failed to tilt '{shutter_name}': {e}")

    if name == "shutter-identify":
        shutter_name = (arguments or {}).get("name", "")
        device, err = _find_shutter(shutter_name)
        if err:
            return err
        if not _has_command(device, "identify"):
            return _text(f"'{shutter_name}' does not support the identify command.")
        try:
            await _execute_and_wait(device, [Command("identify")])
            return _text(f"Identifying '{shutter_name}' — it should jog briefly")
        except Exception as e:
            return _text(f"Failed to identify '{shutter_name}': {e}")

    # ---- scenarios ----
    if name == "list-scenarios":
        if not scenarios:
            return _text("No scenarios configured in TaHoma.")
        info = [f"- {s.label}" for s in scenarios]
        return _text("Available TaHoma scenarios:\n" + "\n".join(info))

    if name == "run-scenario":
        scenario_name = (arguments or {}).get("name", "")
        if not scenarios:
            return _text("No scenarios configured in TaHoma.")
        match = None
        for s in scenarios:
            if s.label == scenario_name:
                match = s
                break
        if not match:
            available = ", ".join(s.label for s in scenarios)
            return _text(f"Scenario '{scenario_name}' not found. Available: {available}")
        try:
            await overkiz_client.execute_scenario(match.oid)
            return _text(f"Running scenario '{scenario_name}'")
        except Exception as e:
            return _text(f"Failed to run scenario '{scenario_name}': {e}")

    raise ValueError(f"Unknown tool: {name}")


async def main():
    if not await initialize_overkiz_client():
        return

    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="overkiz-mcp",
                server_version="0.3.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )
