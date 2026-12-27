from pathlib import Path
from fce.safety import inspect_resources

def test_inspection_reports_storage(tmp_path: Path):
    report = inspect_resources(tmp_path)
    assert report["disk_free_bytes"] > 0
    assert "temperatures_c" in report
