from astock_pipeline.config import PipelineOptions
from astock_pipeline.pipeline.run import run_pipeline
from astock_pipeline.storage.json_store import load_json


def test_pipeline_run_offline_creates_required_artifacts(tmp_path):
    output_dir = tmp_path / "贵州茅台"

    report_path = run_pipeline(
        code="600519",
        name="贵州茅台",
        output_dir=output_dir,
        options=PipelineOptions(offline=True, skip_kronos=True, skip_backtest=True),
    )

    assert report_path.exists()
    assert (output_dir / "data" / "raw").exists()
    assert (output_dir / "data" / "normalized" / "market_snapshot.json").exists()
    assert (output_dir / "quality" / "source_health.json").exists()
    assert (output_dir / "analysis" / "evidence_pack.md").exists()
    assert (output_dir / "analysis" / "signal_summary.json").exists()
    assert (output_dir / "analysis" / "backtest_summary.json").exists()
    quality = load_json(output_dir / "quality" / "source_health.json")
    assert quality["overall_status"] == "partial"
