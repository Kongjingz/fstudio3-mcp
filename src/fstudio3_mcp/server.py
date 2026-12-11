"""MCP Server for Flexem FStudio 3 HMI projects."""

from __future__ import annotations

import json
from mcp.server.fastmcp import FastMCP

from . import parser, writer

mcp = FastMCP("fstudio3-mcp")


@mcp.tool(annotations={"readOnlyHint": True})
def inspect_project(project_dir: str) -> str:
    """Inspect a Flexem FStudio 3 project directory (metadata, devices, Basic screens, SQLite tables)."""
    return json.dumps(parser.inspect_project(project_dir), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def list_devices(project_dir: str) -> str:
    """List LOCAL HMI and configured external PLC connections from ConnectInfo.cfg."""
    return json.dumps(parser.list_devices(project_dir), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def list_screens(project_dir: str) -> str:
    """List all HMI screens (.wcfg) in a FStudio 3 project."""
    return json.dumps(parser.list_screens(project_dir), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def get_screen_controls(project_dir: str, screen_id: str) -> str:
    """List all controls, positions, texts, and decoded register addresses (e.g. LB10, Device1:D100)."""
    return json.dumps(parser.get_screen_controls(project_dir, screen_id), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def read_variable_tags(project_dir: str, device_alias: str | None = None) -> str:
    """Read variable tag definitions from fs2.s3db (VariableTagDetailsV2, VariableTagNodeInfo, comments)."""
    return json.dumps(parser.read_variable_tags(project_dir, device_alias=device_alias), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def check_address_conflicts(project_dir: str) -> str:
    """Scan all Basic screens for register usage and detect duplicate address bindings."""
    return json.dumps(parser.check_address_conflicts(project_dir), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"destructiveHint": False})
def clone_control(
    project_dir: str,
    screen_id: str,
    source_unique_id: str,
    x: int,
    y: int,
    width: int | None = None,
    height: int | None = None,
    text: str | None = None,
    address: str | None = None,
) -> str:
    """Clone an existing control on a FStudio 3 screen to a new coordinate, optionally setting size, label, and address (e.g. LB11, Device1:M11)."""
    res = writer.clone_control(
        project_dir=project_dir,
        screen_id_or_uid=screen_id,
        source_unique_id=source_unique_id,
        x=x,
        y=y,
        width=width,
        height=height,
        text=text,
        address=address,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool(annotations={"destructiveHint": False})
def set_control_address(
    project_dir: str,
    screen_id: str,
    control_unique_id: str,
    address: str,
) -> str:
    """Update the register address of an existing control (e.g. LB10, LW20, Device1:M10, Device1:D100)."""
    res = writer.set_control_address(
        project_dir=project_dir,
        screen_id_or_uid=screen_id,
        control_unique_id=control_unique_id,
        address=address,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)




@mcp.tool(annotations={"destructiveHint": False})
def set_plc_ip(
    project_dir: str,
    device_alias: str,
    ip: str,
    port: int | None = None,
) -> str:
    """Update the IP address and optional TCP port of a network PLC in ConnectInfo.cfg."""
    res = writer.set_plc_ip(project_dir=project_dir, device_alias=device_alias, ip=ip, port=port)
    return json.dumps(res, ensure_ascii=False, indent=2)




@mcp.tool(annotations={"destructiveHint": False})
def create_screen(
    project_dir: str,
    name: str,
    screen_id: int | None = None,
    width: int | None = None,
    height: int | None = None,
) -> str:
    """Create a new blank Basic screen in FStudio 3 and register it in fs2.s3db."""
    res = writer.create_screen(project_dir=project_dir, name=name, screen_id=screen_id, width=width, height=height)
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool(annotations={"destructiveHint": False})
def clone_screen(
    project_dir: str,
    source_screen_id: str,
    name: str,
    new_screen_id: int | None = None,
) -> str:
    """Clone an existing Basic screen (layout & controls) to a new screen and register it in fs2.s3db."""
    res = writer.clone_screen(project_dir=project_dir, source_screen_id=source_screen_id, name=name, new_screen_id=new_screen_id)
    return json.dumps(res, ensure_ascii=False, indent=2)




@mcp.tool(annotations={"readOnlyHint": True})
def list_supported_plcs(query: str | None = None) -> str:
    """Search across all 530 supported Flexem PLC drivers (Siemens, Mitsubishi, Inovance, Omron, Delta, Modbus, etc.) and their register tables."""
    return json.dumps(parser.list_supported_plcs(query), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def list_supported_models(query: str | None = None) -> str:
    """List default 7/10/15 HMI presets or search across all 105 Flexem HMI models by name, size, or resolution."""
    return json.dumps(parser.list_supported_models(query), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"destructiveHint": False})
def create_project(
    output_dir: str,
    project_name: str,
    model_or_size: str = "10",
    templates_root: str | None = None,
) -> str:
    """Create a new FStudio 3 project for 7 (FE3370C), 10 (FE6400WE), or 15 (FE6156H) from local template folders."""
    res = writer.create_project(
        output_dir=output_dir,
        project_name=project_name,
        model_or_size=model_or_size,
        templates_root=templates_root,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
