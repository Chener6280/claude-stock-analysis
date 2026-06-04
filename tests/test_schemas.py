from datetime import datetime

from astock_pipeline.schemas.base import SourceMeta, SourceResult, model_to_jsonable


def test_source_result_contains_required_meta_fields():
    result = SourceResult(
        meta=SourceMeta(
            source="mock",
            code="600519",
            name="贵州茅台",
            fetched_at=datetime.now(),
            status="success",
        ),
        data={"price": 1.0},
    )

    payload = model_to_jsonable(result)

    assert payload["meta"]["source"] == "mock"
    assert payload["meta"]["status"] == "success"
    assert payload["meta"]["schema_version"] == "1.0"
