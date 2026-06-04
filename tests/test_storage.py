from datetime import datetime

from astock_pipeline.schemas.base import SourceMeta, SourceResult
from astock_pipeline.storage.json_store import load_json, save_source_result


def test_save_source_result_writes_json_with_meta(tmp_path):
    result = SourceResult(
        meta=SourceMeta(
            source="mock_source",
            code="600519",
            name="贵州茅台",
            fetched_at=datetime.now(),
            status="partial",
            warnings=["sample"],
        ),
        data={"items": []},
    )

    path = save_source_result(result, tmp_path, "mock_source")
    payload = load_json(path)

    assert path.name == "mock_source.json"
    assert payload["meta"]["source"] == "mock_source"
    assert payload["meta"]["warnings"] == ["sample"]
