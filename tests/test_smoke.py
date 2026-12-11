import shutil
import tempfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fstudio3_mcp import parser, writer


def run_smoke(v2_dir: Path, dvp_dir: Path) -> None:
    # 0. HMI & PLC catalog tests (105 Flexem models + 530 PLC drivers)
    cat = parser.list_supported_models("FE6070")
    assert cat["total_catalog_models"] >= 100 and len(cat["matches"]) > 0
    plcs = parser.list_supported_plcs("Siemens")
    assert plcs["total_plc_drivers"] >= 500 and len(plcs["matches"]) > 0
    assert len(parser.list_supported_plcs("Inovance")["matches"]) > 0
    assert len(parser.list_supported_plcs("Mitsubishi")["matches"]) > 0
    assert parser.get_register_table("Siemens S7-1200,S7-1500(S7-Plus,Symbolic Addressing)(Ethernet)") is not None

    tags = parser.read_variable_tags(v2_dir)
    assert 'variable_tag_details_v2' in tags

    # 1. Local HMI test (LB10, LW20)
    s2 = parser.get_screen_controls(v2_dir, "1")
    assert s2["controls"][0]["addresses"] == ["LB10"]
    assert s2["controls"][1]["addresses"] == ["LW20"]

    # 2. Delta DVP test (Device1:M10, Device1:D100)
    devs = parser.list_devices(dvp_dir)
    assert any(d["alias"] == "Device1" and d["plc_name"] == "DELTA DVP" for d in devs)

    sd = parser.get_screen_controls(dvp_dir, "1")
    assert sd["controls"][0]["addresses"] == ["Device1:M10"]
    assert sd["controls"][1]["addresses"] == ["Device1:D100"]


    # 3. Delta DVP X/Y & BitIndicatorLight test (Y2, D100, X0)
    xy_dir = Path("artifacts/file_generation/ttl=63d/intermediate/one_btn_dvp_xy/one_btn")
    s_xy = parser.get_screen_controls(xy_dir, "1")
    assert s_xy["controls"][0]["addresses"] == ["Device1:Y2"]
    assert s_xy["controls"][1]["addresses"] == ["Device1:D100"]
    assert s_xy["controls"][2]["addresses"] == ["Device1:X0"]


    # 4. Flexem FL5-FC5 Modbus-TCP test (PLC:1X1, PLC:0X1)
    flex_dir = Path("artifacts/file_generation/ttl=63d/intermediate/one_btn_flexem/one_btn")
    fdevs = parser.list_devices(flex_dir)
    assert any(d["alias"] == "PLC" and d["plc_name"] == "FL5-FC5 Modbus-TCP TAG" and d.get("ip") == "192.168.11.200" for d in fdevs)
    sf = parser.get_screen_controls(flex_dir, "1")
    assert sf["controls"][3]["addresses"] == ["PLC:1X1"]
    assert sf["controls"][4]["addresses"] == ["PLC:0X1"]
    assert sf["controls"][4]["texts"] == ["STARTF"]


    # 5. Flexem FL5-FC5 Modbus-TCP Word test (PLC:4X1, PLC:3X1)
    flex_word_dir = Path("artifacts/file_generation/ttl=63d/intermediate/one_btn_flexem_word/one_btn")
    sfw = parser.get_screen_controls(flex_word_dir, "1")
    assert sfw["controls"][5]["addresses"] == ["PLC:4X1"]
    assert sfw["controls"][6]["addresses"] == ["PLC:3X1"]

    with tempfile.TemporaryDirectory() as tmp:
        copied = Path(tmp) / "proj"
        shutil.copytree(dvp_dir, copied)
        btn_uid = sd["controls"][0]["unique_id"]
        num_uid = sd["controls"][1]["unique_id"]

        res = writer.clone_control(copied, "1", btn_uid, x=330, y=280, text="STOP", address="Device1:M11")
        writer.set_control_address(copied, "1", num_uid, "Device1:D101")

        updated = parser.get_screen_controls(copied, "1")
        assert len(updated["controls"]) == 3
        assert updated["controls"][1]["addresses"] == ["Device1:D101"]
        assert updated["controls"][2]["addresses"] == ["Device1:M11"]
        assert updated["controls"][2]["texts"] == ["STOP"]

        conflicts = parser.check_address_conflicts(copied)
        assert "Device1:M11" in conflicts["usage"]

        # Test cloning Flexem PLC:0X2
        with tempfile.TemporaryDirectory() as tmp2:
            copied2 = Path(tmp2) / "proj_flex"
            shutil.copytree(flex_dir, copied2)
            fbtn_uid = sf["controls"][4]["unique_id"]
            res2 = writer.clone_control(copied2, "1", fbtn_uid, x=240, y=280, text="STOPF", address="PLC:0X2")
            writer.set_plc_ip(copied2, "PLC", "192.168.1.50", 502)
            assert any(d.get("ip") == "192.168.1.50" for d in parser.list_devices(copied2))
            s_new = writer.create_screen(copied2, "手动调试")
            assert s_new["screen_id"] == 2
            s_clone = writer.clone_screen(copied2, "1", "参数设置")
            assert s_clone["screen_id"] == 3
            assert len(parser.get_screen_controls(copied2, "3")["controls"]) == 6

            uf = parser.get_screen_controls(copied2, "1")
            assert uf["controls"][5]["addresses"] == ["PLC:0X2"]
            assert uf["controls"][5]["texts"] == ["STOPF"]

    # 6. Test create_project with 7/10/15 templates
    tpl_root = Path("artifacts/file_generation/ttl=63d/intermediate/templates")
    if tpl_root.exists():
        with tempfile.TemporaryDirectory() as tmp_proj:
            for sz, expected_model, expected_res in [("7", "FE3370C", "800x480"), ("10", "FE6400WE", "1024x600"), ("15", "FE6156H", "1920x1080")]:
                p_res = writer.create_project(tmp_proj, f"proj_{sz}", sz, templates_root=tpl_root)
                assert p_res["model"] == expected_model
                assert p_res["resolution"] == expected_res
                assert (Path(p_res["project_dir"]) / f"proj_{sz}.fsprj").exists()

        print("V0.7.0 SMOKE TEST PASSED:", res["new_unique_id"], res2["new_unique_id"])


if __name__ == "__main__":
    run_smoke(
        Path("artifacts/file_generation/ttl=63d/intermediate/one_btn_v2/one_btn"),
        Path("artifacts/file_generation/ttl=63d/intermediate/one_btn_dvp"),
    )
