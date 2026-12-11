import shutil
import tempfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fstudio3_mcp import parser, writer


def run_smoke(v1_dir: Path, v2_dir: Path) -> None:
    # Check v1 (LB0, LW0)
    s1 = parser.get_screen_controls(v1_dir, "1")
    assert s1["controls"][0]["addresses"] == ["LB0"]
    assert s1["controls"][1]["addresses"] == ["LW0"]

    # Check v2 (LB10, LW20)
    s2 = parser.get_screen_controls(v2_dir, "1")
    assert s2["controls"][0]["addresses"] == ["LB10"]
    assert s2["controls"][1]["addresses"] == ["LW20"]

    with tempfile.TemporaryDirectory() as tmp:
        copied = Path(tmp) / "proj"
        shutil.copytree(v2_dir, copied)
        btn_uid = s2["controls"][0]["unique_id"]
        num_uid = s2["controls"][1]["unique_id"]

        # Clone button with new address LB11
        res = writer.clone_control(copied, "1", btn_uid, x=330, y=280, text="STOP", address="LB11")
        # Reset numeric display from LW20 -> LW0
        writer.set_control_address(copied, "1", num_uid, "LW0")

        updated = parser.get_screen_controls(copied, "1")
        assert len(updated["controls"]) == 3
        assert updated["controls"][1]["addresses"] == ["LW0"]
        assert updated["controls"][2]["addresses"] == ["LB11"]
        assert updated["controls"][2]["texts"] == ["STOP"]

        conflicts = parser.check_address_conflicts(copied)
        assert "LB11" in conflicts["usage"] and "LB11" not in conflicts["conflicts"]
        print("V0.2.0 SMOKE TEST PASSED:", res["new_unique_id"])


if __name__ == "__main__":
    run_smoke(
        Path("artifacts/file_generation/ttl=63d/intermediate/one_btn/one_btn"),
        Path("artifacts/file_generation/ttl=63d/intermediate/one_btn_v2/one_btn"),
    )
