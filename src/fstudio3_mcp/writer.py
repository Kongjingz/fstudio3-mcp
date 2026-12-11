"""XML writer for Flexem FStudio 3 .wcfg screen files."""

from __future__ import annotations

import copy
import re
import uuid
from pathlib import Path

from lxml import etree as ET

from .parser import FS_NS, NS, PLC_REGISTER_MAP, find_wcfg_by_id, get_register_table, list_devices

REG_RE = re.compile(r"^([0-9]*[A-Za-z]+)(\d+)$")


def resolve_address_spec(project_dir: str | Path, address: str) -> dict[str, str | int | bool]:
    """Resolve 'LB10', 'LOCAL:LW20', or 'Device1:D100' into device_id, register_id, width, offset, is_external."""
    raw_addr = address.strip()
    if ":" in raw_addr:
        dev_key, reg_part = raw_addr.split(":", 1)
    else:
        dev_key, reg_part = "LOCAL", raw_addr

    devices = list_devices(project_dir)
    matched_dev = None
    for d in devices:
        if dev_key.lower() in (d["alias"].lower(), d["plc_name"].lower(), d["port"].lower()):
            matched_dev = d
            break
    if matched_dev is None:
        available = [f"{d['alias']}({d['plc_name']})" for d in devices]
        raise ValueError(f"Device '{dev_key}' not found in ConnectInfo.cfg. Available: {available}")

    plc_name = matched_dev["plc_name"]
    plc_id = matched_dev.get("plc_id")
    reg_table = get_register_table(plc_name, plc_id=plc_id)
    if not reg_table:
        raise ValueError(f"PLC '{plc_name}' register mapping not yet registered. Supported: {list(PLC_REGISTER_MAP.keys())}")

    name_to_spec = {name.upper(): (rid, width) for rid, (name, width) in reg_table.items()}
    reg_clean = reg_part.strip()
    reg_upper = reg_clean.upper()
    reg_name = None
    offset = None
    for candidate in sorted(name_to_spec.keys(), key=len, reverse=True):
        if reg_upper.startswith(candidate):
            tail = reg_clean[len(candidate):]
            if tail.isdigit():
                reg_name = candidate
                offset = int(tail)
                break
    if reg_name is None:
        m = REG_RE.match(reg_clean)
        if not m:
            raise ValueError(f"Invalid register '{reg_part}' in '{address}'. Expected e.g. LB10, LW20, M10, D100.")
        reg_name = m.group(1).upper()
        offset = int(m.group(2))
    if reg_name not in name_to_spec:
        raise ValueError(f"Register '{reg_name}' not supported for '{plc_name}'. Supported: {list(name_to_spec.keys())}")

    reg_id, width = name_to_spec[reg_name]
    return {
        "device_id": matched_dev["device_id"],
        "register_id": reg_id,
        "width": width,
        "offset": offset,
        "is_external": plc_name != "LOCAL",
    }


def _apply_address_to_control(project_dir: str | Path, ctrl_el: ET._Element, address: str) -> int:
    """Update all <Raw> & parent address nodes while preserving .NET DataContractSerializer element order."""
    spec = resolve_address_spec(project_dir, address)
    raws = ctrl_el.findall(".//fs:Raw", NS)
    if not raws:
        raise ValueError("No <Raw> address element found in target control.")

    for raw in raws:
        aw_el = raw.find("fs:AddressWidth", NS)
        if aw_el is not None:
            aw_el.text = str(spec["width"])

        dev_el = raw.find("fs:DeviceId", NS)
        if dev_el is not None:
            dev_el.text = str(spec["device_id"])

        rid_el = raw.find("fs:RegisterId", NS)
        if rid_el is not None:
            rid_el.text = str(spec["register_id"])

        ma_el = raw.find("fs:MainAddress", NS)
        if spec["offset"] == 0:
            if ma_el is not None:
                raw.remove(ma_el)
        else:
            if ma_el is None:
                ma_el = ET.Element(f"{{{FS_NS}}}MainAddress")
                if rid_el is not None:
                    raw.insert(list(raw).index(rid_el), ma_el)
                else:
                    raw.append(ma_el)
            ma_el.text = str(spec["offset"])

        # Handle <Speed>Normal</Speed> on parent <Address> / <ReadAddress> for external PLCs
        parent = raw.getparent()
        if parent is not None:
            speed_el = parent.find("fs:Speed", NS)
            if spec["is_external"]:
                if speed_el is None:
                    speed_el = ET.Element(f"{{{FS_NS}}}Speed")
                    speed_el.text = "Normal"
                    union_el = parent.find("fs:UnionKey", NS)
                    if union_el is not None:
                        parent.insert(list(parent).index(union_el), speed_el)
                    else:
                        parent.append(speed_el)
            elif speed_el is not None:
                parent.remove(speed_el)

    return len(raws)


def set_control_address(
    project_dir: str | Path,
    screen_id_or_uid: str,
    control_unique_id: str,
    address: str,
) -> dict[str, str | int]:
    """Update the register address (e.g. 'LB10', 'Device1:D100') of an existing control."""
    wcfg = find_wcfg_by_id(project_dir, screen_id_or_uid)
    parser = ET.XMLParser(remove_blank_text=False)
    tree = ET.parse(str(wcfg), parser)
    root = tree.getroot()
    graphicses = root.find("fs:Graphicses", NS)
    if graphicses is None:
        raise ValueError(f"No <Graphicses> element found in {wcfg}")

    target = None
    for g in graphicses:
        if g.findtext("fs:UniqueId", "", NS) == control_unique_id:
            target = g
            break
    if target is None:
        raise ValueError(f"Control UniqueId '{control_unique_id}' not found in {wcfg}")

    updated = _apply_address_to_control(project_dir, target, address)
    tree.write(str(wcfg), encoding="utf-8", xml_declaration=False)
    return {"unique_id": control_unique_id, "address": address, "updated_raw_nodes": updated, "wcfg_path": str(wcfg)}


def clone_control(
    project_dir: str | Path,
    screen_id_or_uid: str,
    source_unique_id: str,
    x: int,
    y: int,
    width: int | None = None,
    height: int | None = None,
    text: str | None = None,
    address: str | None = None,
) -> dict[str, str]:
    """Clone an existing control on a screen with a new UniqueId, ComponentId, position, text, and optional address."""
    wcfg = find_wcfg_by_id(project_dir, screen_id_or_uid)
    parser = ET.XMLParser(remove_blank_text=False)
    tree = ET.parse(str(wcfg), parser)
    root = tree.getroot()
    graphicses = root.find("fs:Graphicses", NS)
    if graphicses is None:
        raise ValueError(f"No <Graphicses> element found in {wcfg}")

    template = None
    max_comp_id = 0
    max_z = 0
    for g in graphicses:
        cid_text = g.findtext("fs:ComponentId", "0", NS)
        z_text = g.findtext("fs:ZIndex", "0", NS)
        if cid_text.isdigit():
            max_comp_id = max(max_comp_id, int(cid_text))
        if z_text.isdigit():
            max_z = max(max_z, int(z_text))
        if g.findtext("fs:UniqueId", "", NS) == source_unique_id:
            template = g

    if template is None:
        raise ValueError(f"Control UniqueId '{source_unique_id}' not found in {wcfg}")

    new_ctrl = copy.deepcopy(template)
    new_uid = str(uuid.uuid4())
    new_cid = str(max_comp_id + 1)
    new_z = str(max_z + 1)

    uid_el = new_ctrl.find("fs:UniqueId", NS)
    if uid_el is not None:
        uid_el.text = new_uid
    cid_el = new_ctrl.find("fs:ComponentId", NS)
    if cid_el is not None:
        cid_el.text = new_cid
    z_el = new_ctrl.find("fs:ZIndex", NS)
    if z_el is not None:
        z_el.text = new_z

    pos = new_ctrl.find("fs:DisplaySettings/fs:Position", NS)
    if pos is not None:
        for tag, val in [("X", x), ("Y", y), ("Width", width), ("Height", height)]:
            if val is not None:
                el = pos.find(f"fs:{tag}", NS)
                if el is not None:
                    el.text = str(val)

    if text is not None:
        for t_el in new_ctrl.findall(".//fs:Statuses//fs:Text", NS):
            t_el.text = text

    if address is not None:
        _apply_address_to_control(project_dir, new_ctrl, address)

    graphicses.append(new_ctrl)
    tree.write(str(wcfg), encoding="utf-8", xml_declaration=False)

    return {
        "new_unique_id": new_uid,
        "new_component_id": new_cid,
        "address": address or "",
        "wcfg_path": str(wcfg),
    }


def set_plc_ip(
    project_dir: str | Path,
    device_alias: str,
    ip: str,
    port: int | None = None,
) -> dict[str, str | int]:
    """Update IP address and optional TCP port for a network PLC in ConnectInfo.cfg."""
    cfg_path = Path(project_dir) / "HMI" / "System" / "ConnectInfo.cfg"
    if not cfg_path.exists():
        raise FileNotFoundError(f"ConnectInfo.cfg not found in {project_dir}")
    parser = ET.XMLParser(remove_blank_text=False)
    tree = ET.parse(str(cfg_path), parser)
    root = tree.getroot()

    target = None
    for eth in root.findall(".//fs:EthernetConnectionInfo/fs:InternetPLCInfos/fs:InternetPLCInfo", NS):
        alias = eth.findtext("fs:DeviceAlias", "", NS)
        plc_name = eth.findtext("fs:PLCName", "", NS)
        if device_alias.lower() in (alias.lower(), plc_name.lower()):
            target = eth
            break
    if target is None:
        raise ValueError(f"Network PLC '{device_alias}' not found in ConnectInfo.cfg")

    fixed_el = target.find("fs:IPAddressInputInfo/fs:Fixed", NS)
    if fixed_el is None:
        raise ValueError("IPAddressInputInfo/Fixed element not found")
    fixed_el.text = ip.strip()

    if port is not None:
        port_el = target.find("fs:IPPort/fs:Constant", NS)
        if port_el is not None:
            port_el.text = str(port)

    tree.write(str(cfg_path), encoding="utf-8", xml_declaration=False)
    return {"device_alias": device_alias, "ip": ip.strip(), "port": port or 502, "cfg_path": str(cfg_path)}


EMPTY_WINDOW_XML = """<HMIWindowInfo xmlns="http://schemas.flexem.com/fs/model/1" xmlns:i="http://www.w3.org/2001/XMLSchema-instance"><GraphicsName/><IconKey/><UniqueId>{uid}</UniqueId><Graphicses/><Actions/><DataTransmissionListInfo><DataTransmission/></DataTransmissionListInfo><Height>{height}</Height><Id>{sid}</Id><IdPattern>Custom</IdPattern><Name>{name}</Name><TimerList><Timers/></TimerList><TitleSettingInfo><TitleSettingContentInfos/><Type>Label</Type><BackgroundColor>#FFC0C8C0</BackgroundColor><Version>1</Version></TitleSettingInfo><Width>{width}</Width><WindowBackground><BackgroundColor>White</BackgroundColor><ForegroundColor>Black</ForegroundColor><GradientMode>BackgroundEnds</GradientMode><IsAutoFit>true</IsAutoFit><Texture>pack://application:,,,/Flexem.Studio.Models;component/Images/Textures/texture00200.png</Texture><StatusId>-1</StatusId></WindowBackground><WindowBorder><BorderColor>Gray</BorderColor></WindowBorder><Version>3</Version><WindowEffects/><IsTransparentPng>true</IsTransparentPng></HMIWindowInfo>"""


def _allocate_basic_screen_id(project_dir: str | Path, requested_id: int | None) -> tuple[int, int, int]:
    """Return (screen_id, default_width, default_height) for a new Basic screen."""
    from .parser import list_screens

    basic = [s for s in list_screens(project_dir) if s["category"] == "Basic"]
    existing_ids = {int(s["id"]) for s in basic if str(s.get("id", "")).isdigit()}
    user_ids = [i for i in existing_ids if i < 29000]

    width, height = 1024, 600
    for s in basic:
        if s.get("id") == "1" and str(s.get("width", "")).isdigit() and str(s.get("height", "")).isdigit():
            width, height = int(s["width"]), int(s["height"])
            break

    if requested_id is not None:
        if requested_id in existing_ids:
            raise ValueError(f"Basic screen Id {requested_id} already exists.")
        sid = requested_id
    else:
        sid = (max(user_ids) + 1) if user_ids else 1
        while sid in existing_ids:
            sid += 1

    return sid, width, height


def _register_window_in_db(project_dir: str | Path, uid: str, sid: int, name: str) -> None:
    import sqlite3

    db_path = Path(project_dir) / "HMI" / "System" / "fs2.s3db"
    if not db_path.exists():
        raise FileNotFoundError(f"fs2.s3db not found in {project_dir}")

    short_name = f"B_{sid}"
    full_name = f"B_{sid}:{name}"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO WindowsInfo (WindowId, Name, FullName, WindowType, OrderId) VALUES (?, ?, ?, 'Basic', ?)",
            (uid, short_name, full_name, sid),
        )
        conn.execute(
            """INSERT INTO BuildCacheWindowInfo (
                WindowId, HasDataSample, HasPicture, HasTextLib, HasAddressLabel,
                HasAudio, HasWatchAddress, HasTagDevice, HasStructTagDevice,
                HasMacro, HasFomular, HasStringTable, HasFontStyle
            ) VALUES (?, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)""",
            (uid,),
        )
        conn.commit()
    finally:
        conn.close()


def create_screen(
    project_dir: str | Path,
    name: str,
    screen_id: int | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, str | int]:
    """Create a new blank Basic screen (.wcfg) and register it in fs2.s3db."""
    sid, def_w, def_h = _allocate_basic_screen_id(project_dir, screen_id)
    w = width or def_w
    h = height or def_h
    new_uid = str(uuid.uuid4())

    xml_str = EMPTY_WINDOW_XML.format(uid=new_uid, height=h, sid=sid, name=name, width=w)
    root = ET.fromstring(xml_str.encode("utf-8"))
    out_path = Path(project_dir) / "HMI" / "Frame" / "Basic" / f"{new_uid}.wcfg"
    ET.ElementTree(root).write(str(out_path), encoding="utf-8", xml_declaration=False)

    _register_window_in_db(project_dir, new_uid, sid, name)
    return {"screen_id": sid, "unique_id": new_uid, "name": name, "width": w, "height": h, "wcfg_path": str(out_path)}


def clone_screen(
    project_dir: str | Path,
    source_screen_id: str,
    name: str,
    new_screen_id: int | None = None,
) -> dict[str, str | int]:
    """Clone an existing Basic screen (including its layout & controls) to a new screen and register in fs2.s3db."""
    src_wcfg = find_wcfg_by_id(project_dir, source_screen_id, category="Basic")
    sid, _, _ = _allocate_basic_screen_id(project_dir, new_screen_id)
    new_uid = str(uuid.uuid4())

    parser = ET.XMLParser(remove_blank_text=False)
    tree = ET.parse(str(src_wcfg), parser)
    root = tree.getroot()

    uid_el = root.find("fs:UniqueId", NS)
    if uid_el is not None:
        uid_el.text = new_uid
    id_el = root.find("fs:Id", NS)
    if id_el is not None:
        id_el.text = str(sid)
    name_el = root.find("fs:Name", NS)
    if name_el is not None:
        name_el.text = name

    # Refresh control UniqueIds so cloned controls do not collide
    graphicses = root.find("fs:Graphicses", NS)
    ctrl_count = 0
    if graphicses is not None:
        for g in graphicses:
            ctrl_count += 1
            g_uid = g.find("fs:UniqueId", NS)
            if g_uid is not None:
                g_uid.text = str(uuid.uuid4())

    out_path = Path(project_dir) / "HMI" / "Frame" / "Basic" / f"{new_uid}.wcfg"
    tree.write(str(out_path), encoding="utf-8", xml_declaration=False)
    _register_window_in_db(project_dir, new_uid, sid, name)
    return {"screen_id": sid, "unique_id": new_uid, "name": name, "cloned_controls": ctrl_count, "wcfg_path": str(out_path)}


def _resolve_model_key(model_or_size: str) -> dict[str, str]:
    from .parser import HMI_MODELS

    q = model_or_size.strip().lower().replace("寸", "").replace('"', "")
    for key, info in HMI_MODELS.items():
        if q == key or q == info["model"].lower() or q == info["resolution"].lower():
            return info
    raise ValueError(f"Unsupported HMI model/size '{model_or_size}'. Supported: 7 (FE3370C), 10 (FE6400WE), 15 (FE6156H).")


def create_project(
    output_dir: str | Path,
    project_name: str,
    model_or_size: str = "10",
    templates_root: str | Path | None = None,
) -> dict[str, str]:
    """Create a new FStudio 3 project from a local template matching 7 (FE3370C), 10 (FE6400WE), or 15 (FE6156H)."""
    import os
    import shutil

    spec = _resolve_model_key(model_or_size)
    size_key = spec["size"]

    candidates = []
    if templates_root:
        candidates.append(Path(templates_root))
    env_dir = os.environ.get("FSTUDIO3_TEMPLATES_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.append(Path.home() / ".fstudio3_templates")

    src_dir = None
    for root in candidates:
        cand = root / size_key
        if cand.exists():
            fsprjs = list(cand.rglob("*.fsprj"))
            if fsprjs:
                src_dir = fsprjs[0].parent
                break
    if src_dir is None:
        raise FileNotFoundError(
            f"Template for '{spec['model']}' ({size_key}-inch) not found. "
            f"Place '{size_key}/' template folder in templates_root or set FSTUDIO3_TEMPLATES_DIR."
        )

    dest_dir = Path(output_dir) / project_name
    if dest_dir.exists():
        raise FileExistsError(f"Target project directory already exists: {dest_dir}")

    shutil.copytree(src_dir, dest_dir)
    old_fsprj = list(dest_dir.glob("*.fsprj"))[0]
    new_fsprj = dest_dir / f"{project_name}.fsprj"
    if old_fsprj != new_fsprj:
        old_fsprj.rename(new_fsprj)

    return {
        "project_dir": str(dest_dir),
        "project_file": new_fsprj.name,
        "model": spec["model"],
        "size": f"{size_key}\"",
        "hmi_id": spec["hmi_id"],
        "resolution": spec["resolution"],
    }
