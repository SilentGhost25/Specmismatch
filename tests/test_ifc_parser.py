"""Tests for openBIM IFC STEP parser and buildingSMART benchmark integration."""
from pathlib import Path

from specmismatch.core.ifc_parser import parse_ifc_file, ifc_to_building_model_3d


def test_parse_duplex_apartment_benchmark():
    benchmark_path = Path(__file__).resolve().parents[1] / "data" / "benchmarks" / "duplex_apartment.ifc"
    assert benchmark_path.exists(), "Benchmark IFC file must exist"

    ifc_model = parse_ifc_file(benchmark_path)
    assert ifc_model.schema == "IFC2X3"
    assert len(ifc_model.entities) > 20

    # Verify building storeys
    storeys = ifc_model.get_by_type("IFCBUILDINGSTOREY")
    assert len(storeys) == 2

    # Convert to SpecMismatch 3D digital twin
    model_3d = ifc_to_building_model_3d(ifc_model, project_id="bench_proj", run_id="bench_run")
    assert model_3d.story_count == 2
    assert model_3d.model_mode == "extracted"
    assert len(model_3d.components) >= 10

    # Verify multi-material distribution
    dist = model_3d.material_distribution
    assert "concrete" in dist and dist["concrete"] >= 4
    assert "steel" in dist and dist["steel"] >= 2
    assert "brick" in dist and dist["brick"] >= 1
    assert "glass" in dist and dist["glass"] >= 1
    assert "timber" in dist and dist["timber"] >= 1

    # Check specific component properties
    brick_wall = next((c for c in model_3d.components if c.id == "WALL-W01"), None)
    assert brick_wall is not None
    assert brick_wall.material_category == "brick"
    assert brick_wall.material_visual["color"] == 0xb45309

    steel_col = next((c for c in model_3d.components if c.id == "COL-G02"), None)
    assert steel_col is not None
    assert steel_col.material_category == "steel"

    timber_roof = next((c for c in model_3d.components if c.id == "ROOF-01"), None)
    assert timber_roof is not None
    assert timber_roof.material_category == "timber"
