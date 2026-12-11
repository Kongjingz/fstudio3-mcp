"""XML writer for Flexem FStudio 3 .wcfg screen files."""

from __future__ import annotations

import copy
import re
import uuid
from pathlib import Path

from lxml import etree as ET

from .parser import FS_NS, NS, REGISTER_NAME_TO_SPEC, find_wcfg_by_id

ADDR_RE = re.compile(r"^(LB|LW)(\d+)$", re.IGNORECASE)


def parse_local_address(address: str) -> tuple[str, str, int]:
    """Parse local HMI address like 'LB10' or 'LW20' into (register_id, address_width, offset)."""
    m = ADDR_RE.match(address.strip())
    if not m:
        raise ValueError(f"Unsupported address '{address}'. Currently supports local LB<n> / LW<n> (e.g. LB10, LW20).")
    reg_name = m.group(1).upper()
    offset = int(m.group(2))
    reg_id, width = REGISTER_NAME_TO_SPEC[reg_name]
    return reg_id, width, offset


def _apply_address_to_control(ctrl_el: ET._Element, address: str) -> int:
    """Update all <Raw> address nodes inside a control while preserving DataContractSerializer element order."""
    reg_id, width, offset = parse_local_address(address)
    raws = ctrl_el.findall(".//fs:Raw", NS)
    if not raws:
        raise ValueError("No <Raw> address element found in target control.")

    for raw in raws:
        aw_el = raw.find("fs:AddressWidth", NS)
        if aw_el is not None:
            aw_el.text = width

        rid_el = raw.find("fs:RegisterId", NS)
        if rid_el is not None:
            rid_el.text = reg_id

        ma_el = raw.find("fs:MainAddress", NS)
        if offset == 0:
            if ma_el is not None:
                raw.remove(ma_el)
        else:
            if ma_el is None:
                ma_el = ET.Element(f"{{{FS_NS}}}MainAddress")
                # .NET DataContractSerializer requires <MainAddress> immediately before <RegisterId>
                if rid_el is not None:
                    rid_idx = list(raw).index(rid_el)
                    raw.insert(rid_idx, ma_el)
                else:
                    raw.append(ma_el)
            ma_el.text = str(offset)
    return len(raws)


def set_control_address(
    project_dir: str | Path,
    screen_id_or_uid: str,
    control_unique_id: str,
    address: str,
) -> dict[str, str | int]:
    """Update the register address (e.g. 'LB10', 'LW20') of an existing control."""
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

    updated = _apply_address_to_control(target, address)
    tree.write(str(wcfg), encoding="utf-8", xml_declaration=False)
    return {"unique_id": control_unique_id, "address": address.upper(), "updated_raw_nodes": updated, "wcfg_path": str(wcfg)}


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
        _apply_address_to_control(new_ctrl, address)

    graphicses.append(new_ctrl)
    tree.write(str(wcfg), encoding="utf-8", xml_declaration=False)

    return {
        "new_unique_id": new_uid,
        "new_component_id": new_cid,
        "address": address.upper() if address else "",
        "wcfg_path": str(wcfg),
    }
