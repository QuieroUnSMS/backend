from pathlib import Path

import yaml

from app.main import app


def test_openapi_contract_parity() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    contract = yaml.safe_load((repo_root / "openapi.yaml").read_text(encoding="utf-8"))
    generated = app.openapi()

    assert generated["info"]["version"] == contract["info"]["version"]
    assert set(generated["paths"].keys()) == set(contract["paths"].keys())

    for path, methods in contract["paths"].items():
        gen_methods = generated["paths"][path]
        assert set(gen_methods.keys()) == set(methods.keys())

    logout_op = generated["paths"]["/session"]["delete"]
    assert logout_op["operationId"] == "logoutSession"
    assert "204" in logout_op["responses"]
    assert "401" in logout_op["responses"]

    assert "/me/purchase-history" not in generated["paths"]
    for prefix in ("/numbers", "/services", "/providers"):
        assert not any(path.startswith(prefix) for path in generated["paths"])
    schemas = generated["components"]["schemas"]
    assert "PurchaseHistoryEntry" not in schemas
    assert "PurchaseHistoryCreate" not in schemas

    assert generated["info"]["version"] == "0.5.0"
    admin_status_op = generated["paths"]["/admin/status"]["get"]
    assert admin_status_op["operationId"] == "getAdminStatus"
    assert "200" in admin_status_op["responses"]
    assert "401" in admin_status_op["responses"]
    assert admin_status_op["security"] == [{"adminBearerAuth": []}]

    security_schemes = generated["components"]["securitySchemes"]
    assert security_schemes["adminBearerAuth"] == {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "opaque",
    }

    admin_status_schema = schemas["AdminStatusRead"]
    assert admin_status_schema["required"] == ["status"]
    assert admin_status_schema["properties"]["status"]["const"] == "ok"
