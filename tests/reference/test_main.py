import subprocess
import sys
from pathlib import Path

from ridgeline.reference.__main__ import main

REPO = Path(__file__).resolve().parents[2]


def test_summary_on_real_data(capsys):
    assert main([str(REPO)]) == 0
    out = capsys.readouterr().out
    assert "products: 200" in out
    assert "cross-reference rows: 52" in out
    assert "customers: 10" in out
    assert "discontinued: 1" in out
    assert "RL150432 -> RL120374" in out
    assert "crossref_ambiguous" in out and "NF-610338" in out
    assert "crossref_target_discontinued" in out and "APX-HF-JIC08-90" in out
    assert "pkg qty differs" in out


def test_summary_reports_synthetic_problems(tmp_path, capsys):
    (tmp_path / "products.csv").write_text(
        "part_number,description,category,unit,list_price,status,replaced_by,primary_warehouse\n"
        "RL100001,A,Misc,EA,1,discontinued,RL100002,DAL\n"
        "RL100002,B,Misc,EA,1,discontinued,RL100001,DAL\n"
        "RL100002,B,Misc,EA,1,discontinued,RL100001,DAL\n"
    )
    (tmp_path / "cross_reference.csv").write_text(
        "competitor,competitor_part_number,ridgeline_part_number,notes,last_verified\nX,X-1,RL999999,,\n"
    )
    (tmp_path / "customers.csv").write_text("customer_id,name,region,pricing_tier\n")
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "duplicate_row" in out
    assert "broken_replacement" in out and "replacement_cycle" in out
    assert "crossref_target_missing" in out


def test_module_runs_as_script():
    result = subprocess.run(
        [sys.executable, "-m", "ridgeline.reference"],
        capture_output=True,
        text=True,
        cwd=REPO,
        env={"PYTHONPATH": str(REPO / "src")},
    )
    assert result.returncode == 0, result.stderr
    assert "products: 200" in result.stdout
