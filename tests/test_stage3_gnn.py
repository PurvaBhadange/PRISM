"""Stage 3 Acceptance Tests - Extended GNN Evaluation & Operational Governance Freeze.

Verifies:
1. data/models/gnn_comparison.json exists and adheres to schema.
2. DirectionalGraphSAGE and DirectionalGAT results across random seeds 0, 1, 2.
3. Paired bootstrap statistics (1000 resamples) and delta-AUPRC with 95% CIs.
4. Fixed fusion grid search results.
5. Strict governance decision preserving operational XGBoost pipeline.
6. Backend /api/model-card exposes experimental_models payload.
"""

import json
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.api.dependencies import set_auth_service
from backend.app.main import app
from backend.app.services.auth_service import AuthService

COMPARISON_PATH = Path("data/models/gnn_comparison.json")


def test_01_gnn_comparison_json_schema():
    assert COMPARISON_PATH.is_file(), f"Expected {COMPARISON_PATH} to exist"
    with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Required top-level keys
    for key in ("status", "operational_baseline", "models", "paired_bootstrap", "fusion_evaluation", "final_decision"):
        assert key in data, f"Missing required key: {key}"

    assert data["status"] == "completed"
    assert "XGBoost" in data["operational_baseline"]["model"]
    assert 0.30 <= data["operational_baseline"]["test_auprc"] <= 0.40

    # Models must evaluate both GraphSAGE and GAT
    models = data["models"]
    assert "DirectionalGraphSAGE" in models, "DirectionalGraphSAGE missing"
    assert "DirectionalGAT" in models, "DirectionalGAT missing"

    for arch_key, model_data in models.items():
        assert "architecture" in model_data
        seeds = model_data.get("seeds") or model_data.get("aggregated_metrics", {}).get("seeds")
        assert seeds == [0, 1, 2]
        assert "aggregated_metrics" in model_data
        assert "test" in model_data["aggregated_metrics"]
        assert "auprc" in model_data["aggregated_metrics"]["test"]
        assert "roc_auc" in model_data["aggregated_metrics"]["test"]
        assert "runs" in model_data
        assert len(model_data["runs"]) == 3

    # Operational champion retention
    assert "XGB" in data["operational_baseline"]["model"]


def test_02_paired_bootstrap_results():
    with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    pb = data["paired_bootstrap"]
    assert pb["n_resamples"] == 1000
    assert "mean_diff" in pb
    assert "ci_95" in pb
    assert len(pb["ci_95"]) == 2


def test_03_fusion_evaluation():
    with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    fusion = data["fusion_evaluation"]
    assert "best_blend_weight_gnn" in fusion
    assert "grid_search" in fusion
    assert "xgb_val_base_auprc" in fusion
    assert "fusion_val_auprc" in fusion
    assert "val_auprc_gain" in fusion
    assert "decision" in fusion


def test_04_backend_model_card_endpoint():
    import secrets
    viewer_pwd = secrets.token_urlsafe(16) + "Aa1!"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
        auth_db_path = str(Path(temp_dir) / "test_auth_s3.db")
        auth_svc = AuthService(db_path=auth_db_path)
        set_auth_service(auth_svc)
        auth_svc.create_user("viewer_s3", viewer_pwd, role="viewer")

        try:
            with TestClient(app) as client:
                login_resp = client.post("/api/auth/login", json={"username": "viewer_s3", "password": viewer_pwd})
                assert login_resp.status_code == 200

                resp = client.get("/api/model-card")
                assert resp.status_code == 200
                payload = resp.json()

                assert "operational_model" in payload
                assert "governance_limits" in payload
                assert "experimental_models" in payload

                exp = payload["experimental_models"]
                assert exp is not None
                assert "operational_baseline" in exp
                assert "models" in exp
                assert "DirectionalGraphSAGE" in exp["models"]
                assert "DirectionalGAT" in exp["models"]
        finally:
            set_auth_service(None)


def test_05_report_updated():
    report_path = Path("docs/GRAPHSAGE_EVALUATION_REPORT.md")
    assert report_path.is_file()
    content = report_path.read_text(encoding="utf-8")
    assert "DirectionalGAT" in content
    assert "Paired Bootstrap" in content
    assert "Operational Model" in content
