"""MCP Server for Flexem FStudio 3 HMI projects."""

from __future__ import annotations

import json
from mcp.server.fastmcp import FastMCP

from . import parser, writer

mcp = FastMCP("fstudio3-mcp")


@mcp.tool(annotations={"readOnlyHint": True})
def inspect_project(project_dir: str) -> str:
    """Inspect a Flexem FStudio 3 project directory (metadata, Basic screens, SQLite tables)."""
    return json.dumps(parser.inspect_project(project_dir), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def list_screens(project_dir: str) -> str:
    """List all HMI screens (.wcfg) in a FStudio 3 project."""
    return json.dumps(parser.list_screens(project_dir), ensure_ascii=False, indent=2)


@mcp.tool(annotations={"readOnlyHint": True})
def get_screen_controls(project_dir: str, screen_id: str) -> str:
    """List all controls (SwitchInfo, NumericCharInfo, etc.), positions, texts, and decoded register addresses."""
    return json.dumps(parser.get_screen_controls(project_dir, screen_id), ensure_ascii=False, indent=2)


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
    """Clone an existing control on a FStudio 3 screen to a new coordinate, optionally setting size, label, and local address (e.g. LB10, LW20)."""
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
    """Update the local HMI register address (e.g. LB0, LB10, LW20) of an existing control."""
    res = writer.set_control_address(
        project_dir=project_dir,
        screen_id_or_uid=screen_id,
        control_unique_id=control_unique_id,
        address=address,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
