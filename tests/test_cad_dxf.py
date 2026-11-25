"""Test CAD DXF parser for Blueprint Integrity."""

from pathlib import Path
import ezdxf
import pytest

from specmismatch.cad.dxf_parser import parse_dxf_drawing


def test_cad_dxf_parsing(tmp_path: Path):
    dxf_file = tmp_path / "test_framing.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    # Add a beam text label
    msp.add_text("B01", dxfattribs={"layer": "S-BEAM", "insert": (100.0, 200.0)})
    # Add a dimension near the beam
    dim = msp.add_linear_dim(
        base=(100.0, 210.0),
        p1=(100.0, 200.0),
        p2=(100.0, 260.0),
        dxfattribs={"layer": "S-DIMS", "text": "600"},
    )
    dim.render()
    doc.saveas(str(dxf_file))

    res = parse_dxf_drawing(dxf_file, project_id="PRJ-TEST")
    assert res.doc_id == "test_framing.dxf"
    assert len(res.entities) >= 1
    # Check that S-BEAM and S-DIMS layers were identified
    assert "S-BEAM" in res.layers
    # Check that text entity B01 was read
    texts = [e.text for e in res.entities if e.text]
    assert any("B01" in t for t in texts)
