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

# Known RegisterId mappings by PLC/device family
LOCAL_REGISTERS = {
    "254": ("LB", "Bit"),
    "65791": ("LW", "Word"),
}

DELTA_DVP_REGISTERS = {
    "0": ("X", "Bit"),
    "1": ("Y", "Bit"),
    "2": ("M", "Bit"),
    "65545": ("D", "Word"),
}

FLEXEM_MODBUS_TCP_REGISTERS = {
    "0": ("1X", "Bit"),
    "1": ("0X", "Bit"),
    "65539": ("3X", "Word"),
    "65540": ("4X", "Word"),
}

PLC_REGISTER_MAP: dict[str, dict[str, tuple[str, str]]] = {
    "LOCAL": LOCAL_REGISTERS,
    "DELTA DVP": DELTA_DVP_REGISTERS,
    "FL5-FC5 Modbus-TCP TAG": FLEXEM_MODBUS_TCP_REGISTERS,
}

_PLC_CATALOG_CACHE: list[dict[str, Any]] | None = None


def _load_plc_catalog() -> list[dict[str, Any]]:
    global _PLC_CATALOG_CACHE
    if _PLC_CATALOG_CACHE is None:
        import json

        catalog_path = Path(__file__).resolve().parent / "data" / "plc_registers.json"
        if catalog_path.exists():
            _PLC_CATALOG_CACHE = json.loads(catalog_path.read_text(encoding="utf-8"))
        else:
            _PLC_CATALOG_CACHE = []
    return _PLC_CATALOG_CACHE


def list_supported_plcs(query: str | None = None) -> dict[str, Any]:
    """Search across all 530 supported Flexem PLC drivers and their register tables."""
    catalog = _load_plc_catalog()
    matched = catalog
    if query:
        q = query.strip().lower()
        matched = [
            p for p in catalog
            if q in p["plc_name"].lower() or q in p["brand"].lower() or q == p["plc_id"].lower()
        ]
    return {
        "total_plc_drivers": len(catalog),
        "matches": matched[:15] if query else [],
    }


def get_register_table(plc_name: str, plc_id: str | None = None) -> dict[str, tuple[str, str]] | None:
    """Resolve register map by empirically verified map, PLCID/PLCName from plc_registers.json, or Modbus fallback."""
    if plc_name in PLC_REGISTER_MAP:
        return PLC_REGISTER_MAP[plc_name]

    catalog = _load_plc_catalog()
    if plc_id:
        for entry in catalog:
            if entry["plc_id"] == str(plc_id):
                return {r["register_id"]: (r["name"], r["width"]) for r in entry["regs"]}
    if plc_name:
        for entry in catalog:
            if entry["plc_name"] == plc_name:
                return {r["register_id"]: (r["name"], r["width"]) for r in entry["regs"]}

    if "modbus" in plc_name.lower():
        return FLEXEM_MODBUS_TCP_REGISTERS
    return None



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



HMI_MODELS: dict[str, dict[str, str]] = {
    "7": {"size": "7", "model": "FE3370C", "hmi_id": "2410", "resolution": "800x480"},
    "10": {"size": "10", "model": "FE6400WE", "hmi_id": "2440", "resolution": "1024x600"},
    "15": {"size": "15", "model": "FE6156H", "hmi_id": "2120", "resolution": "1920x1080"},
}


def list_supported_models(query: str | None = None) -> dict[str, Any]:
    """Return default 7/10/15 presets and search across all 105 Flexem HMI models."""
    import json

    catalog_path = Path(__file__).resolve().parent / "data" / "hmi_models.json"
    all_models: list[dict[str, Any]] = []
    if catalog_path.exists():
        all_models = json.loads(catalog_path.read_text(encoding="utf-8"))

    matched = all_models
    if query:
        q = query.strip().lower()
        matched = [
            m for m in all_models
            if q in m["model"].lower() or q in m["hmi_id"].lower() or q in m["lcd_size"].lower() or q in m["resolution"].lower()
        ]

    return {
        "default_presets": list(HMI_MODELS.values()),
        "total_catalog_models": len(all_models),
        "matches": matched[:20] if query else [],
    }


def list_devices(project_dir: str | Path) -> list[dict[str, Any]]:
    """Parse HMI/System/ConnectInfo.cfg to list LOCAL HMI and configured external PLCs."""
    cfg_path = Path(project_dir) / "HMI" / "System" / "ConnectInfo.cfg"
    if not cfg_path.exists():
        raise FileNotFoundError(f"ConnectInfo.cfg not found in {project_dir}")
    root = ET.parse(cfg_path).getroot()

    devices: list[dict[str, Any]] = []
    local_id = root.findtext("fs:DeviceId", "", NS)
    if local_id:
        devices.append({
            "alias": "LOCAL",
            "plc_name": "LOCAL",
            "plc_id": "LOCAL",
            "port": "INTERNAL",
            "device_id": local_id,
        })

    for port in root.findall(".//fs:LocalConnectionInfo/fs:Ports/fs:PortInfo", NS):
        if port.findtext("fs:IsUsed", "false", NS).lower() != "true":
            continue
        devices.append({
            "alias": port.findtext("fs:DeviceAlias", "", NS) or port.findtext("fs:PortName", "", NS),
            "plc_name": port.findtext("fs:PLCName", "", NS),
            "plc_id": port.findtext("fs:PLCID", "", NS),
            "port": port.findtext("fs:PortName", "", NS),
            "work_mode": port.findtext("fs:WorkMode", "", NS),
            "baud": port.findtext("fs:Baud", "", NS),
            "device_id": port.findtext("fs:DeviceId", "", NS),
        })

    for eth in root.findall(".//fs:EthernetConnectionInfo/fs:EthernetPLCInfos/*", NS) + root.findall(".//fs:EthernetConnectionInfo/fs:InternetPLCInfos/fs:InternetPLCInfo", NS):
        dev_id = eth.findtext("fs:DeviceId", "", NS)
        if dev_id:
            ip = eth.findtext("fs:IPAddressInputInfo/fs:Fixed", "", NS) or eth.findtext("fs:IP", "", NS)
            tcp_port = eth.findtext("fs:IPPort/fs:Constant", "", NS)
            devices.append({
                "alias": eth.findtext("fs:DeviceAlias", "", NS) or eth.findtext("fs:PLCName", "", NS),
                "plc_name": eth.findtext("fs:PLCName", "", NS),
                "plc_id": eth.findtext("fs:PLCID", "", NS),
                "port": f"TCP:{tcp_port}" if tcp_port else "ETHERNET",
                "ip": ip,
                "device_id": dev_id,
            })
    return devices


def _build_device_lookup(project_dir: str | Path) -> dict[str, dict[str, Any]]:
    try:
        return {d["device_id"]: d for d in list_devices(project_dir) if d.get("device_id")}
    except FileNotFoundError:
        return {}


def decode_raw_address(raw_el: ET.Element, device_lookup: dict[str, dict[str, Any]] | None = None) -> str:
    reg_id = raw_el.findtext("fs:RegisterId", "", NS)
    main_addr = raw_el.findtext("fs:MainAddress", "0", NS) or "0"
    dev_id = raw_el.findtext("fs:DeviceId", "", NS)
    if not reg_id:
        return ""

    dev = (device_lookup or {}).get(dev_id)
    alias = dev["alias"] if dev else ""
    plc_name = dev["plc_name"] if dev else ""
    plc_id = dev.get("plc_id") if dev else None

    reg_table = get_register_table(plc_name, plc_id=plc_id)
    if not reg_table and reg_id in LOCAL_REGISTERS:
        reg_table = LOCAL_REGISTERS

    if reg_table and reg_id in reg_table:
        prefix, _ = reg_table[reg_id]
        return f"{alias}:{prefix}{main_addr}" if alias and alias != "LOCAL" else f"{prefix}{main_addr}"

    base = f"REG{reg_id}:{main_addr}"
    return f"{alias}:{base}" if alias and alias != "LOCAL" else base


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
    device_lookup = _build_device_lookup(project_dir)
    root = ET.parse(wcfg).getroot()
    graphicses = root.find("fs:Graphicses", NS)
    controls: list[dict[str, Any]] = []
    if graphicses is not None:
        for idx, g in enumerate(graphicses):
            gtype = g.attrib.get(f"{{{XSI_NS}}}type", "Unknown")
            pos = g.find("fs:DisplaySettings/fs:Position", NS)
            texts = [t.text for t in g.findall(".//fs:Text", NS) if t.text]
            raws = g.findall(".//fs:Raw", NS)
            addresses = [decode_raw_address(r, device_lookup) for r in raws if decode_raw_address(r, device_lookup)]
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
    devices = list_devices(project_dir)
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
        "devices": devices,
        "total_screens": len(screens),
        "basic_screens": basic_screens,
        "sqlite_tables_count": len(db_tables),
    }


def read_variable_tags(project_dir: str | Path, device_alias: str | None = None) -> dict[str, Any]:
    """Read VariableTagDetailsV2, VariableTagNodeInfo, VariableTagMapping, and VariableTagComments from fs2.s3db."""
    import json

    db_path = Path(project_dir) / "HMI" / "System" / "fs2.s3db"
    if not db_path.exists():
        raise FileNotFoundError(f"fs2.s3db not found in {project_dir}")

    dev_lookup = _build_device_lookup(project_dir)
    target_dev_id: str | None = None
    if device_alias:
        for dev in dev_lookup.values():
            if device_alias.lower() in (dev.get("alias", "").lower(), dev.get("plc_name", "").lower()):
                target_dev_id = dev["device_id"]
                break
        if target_dev_id is None:
            raise ValueError(f"Device '{device_alias}' not found in ConnectInfo.cfg.")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        details_rows = []
        for r in conn.execute("SELECT DeviceId, TagDetails, IsDeleted FROM VariableTagDetailsV2 WHERE COALESCE(IsDeleted, 0) = 0").fetchall():
            if target_dev_id and r["DeviceId"] != target_dev_id:
                continue
            raw_text = r["TagDetails"] or ""
            parsed_details: Any = raw_text
            if raw_text.lstrip().startswith(("{", "[")):
                try:
                    parsed_details = json.loads(raw_text)
                except Exception:
                    pass
            dev = dev_lookup.get(r["DeviceId"], {})
            details_rows.append({
                "device_id": r["DeviceId"],
                "device_alias": dev.get("alias", ""),
                "plc_name": dev.get("plc_name", ""),
                "tag_details": parsed_details,
            })

        nodes = [dict(r) for r in conn.execute("SELECT * FROM VariableTagNodeInfo").fetchall()]
        comments = [
            dict(r) for r in conn.execute("SELECT DeviceId, FullName, Comments FROM VariableTagComments").fetchall()
            if not target_dev_id or r["DeviceId"] == target_dev_id
        ]
        mappings = [
            dict(r) for r in conn.execute("SELECT Id, DeviceId, IsDeleted FROM VariableTagMapping WHERE COALESCE(IsDeleted, 0) = 0").fetchall()
            if not target_dev_id or r["DeviceId"] == target_dev_id
        ]
    finally:
        conn.close()

    return {
        "variable_tag_details_v2": details_rows,
        "variable_tag_nodes": nodes,
        "variable_tag_comments": comments,
        "variable_tag_mappings": mappings,
    }
