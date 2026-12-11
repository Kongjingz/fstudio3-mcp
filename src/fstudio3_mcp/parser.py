"""Read-only parser for Flexem FStudio 3 project directories."""

from __future__ import annotations

import sqlite3
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

FS_NS = "http://schemas.flexem.com/fs/model/1"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
NS = {"fs": FS_NS, "i": XSI_NS}

# Known Flexem RegisterId mappings (LOCAL HMI registers verified on FStudio 3.0.15725.0)
REGISTER_ID_MAP = {
    "254": ("LB", "Bit"),
    "65791": ("LW", "Word"),
}
REGISTER_NAME_TO_SPEC = {name: (rid, width) for rid, (name, width) in REGISTER_ID_MAP.items()}


@dataclass
class ProjectMeta:
    project_file: str
    software_version: str
    model_version: str
    style_name: str
    theme_color: str
    enable_hmi: str


@dataclass
class ControlSummary:
    index: int
    control_type: str
    graphics_name: str
    unique_id: str
    component_id: str
    x: str | None
    y: str | None
    width: str | None
    height: str | None
    texts: list[str]
    addresses: list[str]
    register_ids: list[str]
    address_widths: list[str]
    device_ids: list[str]


def decode_raw_address(raw_el: ET.Element) -> str:
    reg_id = raw_el.findtext("fs:RegisterId", "", NS)
    main_addr = raw_el.findtext("fs:MainAddress", "0", NS) or "0"
    if reg_id in REGISTER_ID_MAP:
        prefix, _ = REGISTER_ID_MAP[reg_id]
        return f"{prefix}{main_addr}"
    return f"REG{reg_id}:{main_addr}" if reg_id else ""


def parse_project_meta(project_dir: str | Path) -> ProjectMeta:
    pdir = Path(project_dir)
    fsprj_files = list(pdir.glob("*.fsprj"))
    if not fsprj_files:
        raise FileNotFoundError(f"No .fsprj file found in {pdir}")
    fsprj = fsprj_files[0]
    root = ET.parse(fsprj).getroot()
    return ProjectMeta(
        project_file=fsprj.name,
        software_version=root.findtext("fs:SoftwareVersion", "", NS),
        model_version=root.findtext("fs:Version", "", NS),
        style_name=root.findtext("fs:CurrentStyleName", "", NS),
        theme_color=root.findtext("fs:CurrentThemeColorName", "", NS),
        enable_hmi=root.findtext("fs:EnableHMI", "", NS),
    )


def list_screens(project_dir: str | Path) -> list[dict[str, Any]]:
    pdir = Path(project_dir)
    frame_dir = pdir / "HMI" / "Frame"
    screens: list[dict[str, Any]] = []
    if not frame_dir.exists():
        return screens

    for category_dir in sorted(frame_dir.iterdir()):
        if not category_dir.is_dir():
            continue
        for wcfg in sorted(category_dir.glob("*.wcfg")):
            try:
                root = ET.parse(wcfg).getroot()
                graphicses = root.find("fs:Graphicses", NS)
                ctrl_count = len(graphicses) if graphicses is not None else 0
                screens.append({
                    "category": category_dir.name,
                    "file": str(wcfg.relative_to(pdir)),
                    "unique_id": root.findtext("fs:UniqueId", "", NS),
                    "id": root.findtext("fs:Id", "", NS),
                    "name": root.findtext("fs:Name", "", NS),
                    "width": root.findtext("fs:Width", "", NS),
                    "height": root.findtext("fs:Height", "", NS),
                    "control_count": ctrl_count,
                })
            except ET.ParseError:
                continue
    return screens


def find_wcfg_by_id(project_dir: str | Path, screen_id_or_uid: str, category: str = "Basic") -> Path:
    pdir = Path(project_dir)
    frame_dir = pdir / "HMI" / "Frame"
    candidates = sorted((frame_dir / category).glob("*.wcfg")) if (frame_dir / category).exists() else []
    candidates += [p for p in sorted(frame_dir.rglob("*.wcfg")) if p not in candidates]
    for wcfg in candidates:
        try:
            root = ET.parse(wcfg).getroot()
        except ET.ParseError:
            continue
        uid = root.findtext("fs:UniqueId", "", NS)
        sid = root.findtext("fs:Id", "", NS)
        name = root.findtext("fs:Name", "", NS)
        if screen_id_or_uid in (uid, sid, name, wcfg.stem):
            return wcfg
    raise FileNotFoundError(f"Screen '{screen_id_or_uid}' not found in {pdir}")


def get_screen_controls(project_dir: str | Path, screen_id_or_uid: str) -> dict[str, Any]:
    wcfg = find_wcfg_by_id(project_dir, screen_id_or_uid)
    root = ET.parse(wcfg).getroot()
    graphicses = root.find("fs:Graphicses", NS)
    controls: list[dict[str, Any]] = []
    if graphicses is not None:
        for idx, g in enumerate(graphicses):
            gtype = g.attrib.get(f"{{{XSI_NS}}}type", "Unknown")
            pos = g.find("fs:DisplaySettings/fs:Position", NS)
            texts = [t.text for t in g.findall(".//fs:Text", NS) if t.text]
            raws = g.findall(".//fs:Raw", NS)
            addresses = [decode_raw_address(r) for r in raws if decode_raw_address(r)]
            reg_ids = [r.findtext("fs:RegisterId", "", NS) for r in raws if r.findtext("fs:RegisterId", "", NS)]
            widths = [r.findtext("fs:AddressWidth", "", NS) for r in raws if r.findtext("fs:AddressWidth", "", NS)]
            dev_ids = [r.findtext("fs:DeviceId", "", NS) for r in raws if r.findtext("fs:DeviceId", "", NS)]
            summary = ControlSummary(
                index=idx,
                control_type=gtype,
                graphics_name=g.findtext("fs:GraphicsName", "", NS),
                unique_id=g.findtext("fs:UniqueId", "", NS),
                component_id=g.findtext("fs:ComponentId", "", NS),
                x=pos.findtext("fs:X", None, NS) if pos is not None else None,
                y=pos.findtext("fs:Y", None, NS) if pos is not None else None,
                width=pos.findtext("fs:Width", None, NS) if pos is not None else None,
                height=pos.findtext("fs:Height", None, NS) if pos is not None else None,
                texts=list(dict.fromkeys(texts)),
                addresses=list(dict.fromkeys(addresses)),
                register_ids=list(dict.fromkeys(reg_ids)),
                address_widths=list(dict.fromkeys(widths)),
                device_ids=list(dict.fromkeys(dev_ids)),
            )
            controls.append(asdict(summary))

    return {
        "screen_name": root.findtext("fs:Name", "", NS),
        "screen_id": root.findtext("fs:Id", "", NS),
        "unique_id": root.findtext("fs:UniqueId", "", NS),
        "width": root.findtext("fs:Width", "", NS),
        "height": root.findtext("fs:Height", "", NS),
        "controls": controls,
    }


def check_address_conflicts(project_dir: str | Path) -> dict[str, Any]:
    """Scan all Basic screens and build a register usage map + detect duplicate bindings."""
    usage: dict[str, list[dict[str, str]]] = {}
    for scr in list_screens(project_dir):
        if scr["category"] != "Basic":
            continue
        data = get_screen_controls(project_dir, scr["unique_id"])
        for ctrl in data["controls"]:
            for addr in ctrl["addresses"]:
                usage.setdefault(addr, []).append({
                    "screen_name": data["screen_name"],
                    "screen_id": data["screen_id"],
                    "control_type": ctrl["control_type"],
                    "unique_id": ctrl["unique_id"],
                    "text": "/".join(ctrl["texts"]),
                })
    conflicts = {k: v for k, v in usage.items() if len(v) > 1}
    return {"usage": usage, "conflicts": conflicts}


def inspect_project(project_dir: str | Path) -> dict[str, Any]:
    meta = parse_project_meta(project_dir)
    screens = list_screens(project_dir)
    basic_screens = [s for s in screens if s["category"] == "Basic"]
    db_path = Path(project_dir) / "HMI" / "System" / "fs2.s3db"
    db_tables: list[str] = []
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        db_tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        conn.close()
    return {
        "meta": asdict(meta),
        "total_screens": len(screens),
        "basic_screens": basic_screens,
        "sqlite_tables_count": len(db_tables),
    }
