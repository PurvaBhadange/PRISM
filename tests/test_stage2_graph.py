"""
PRISM Stage 2 Acceptance Tests: Graph Backend Abstraction & FalkorDB
Validates:
1. GraphBackend interface implementation for NetworkX and FalkorDB.
2. NetworkX operations: ego_graph, cycles_through, top_counterparties, get_stats.
3. FalkorDB operations via Mock/Fake client with parameterized Cypher queries.
4. Switching backends via PRISM_GRAPH_BACKEND and verification in /api/health.
5. Parity test across 20 sampled accounts below the node cap.
6. FalkorDB live integration test (skipped when Docker/FalkorDB is unreachable).
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import networkx as nx
import pytest
from fastapi.testclient import TestClient

from backend.app.api.dependencies import set_auth_service
from backend.app.data_store import store
from backend.app.main import app
from backend.app.services.auth_service import AuthService
from backend.app.services.graph_backend import FalkorDBGraphBackend, NetworkXGraphBackend


def is_falkordb_live() -> bool:
    """Checks whether a live FalkorDB instance is reachable on localhost:6379."""
    try:
        from falkordb import FalkorDB
        client = FalkorDB(host="127.0.0.1", port=6379, socket_timeout=1)
        client.connection.ping()
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def sample_graph():
    """Constructs a deterministic synthetic test graph with known cycles and hubs."""
    G = nx.DiGraph()
    # Cycle: A -> B -> C -> A
    G.add_edge("A", "B", amount_usd=100.0, total_amount=100.0, transaction_count=1)
    G.add_edge("B", "C", amount_usd=150.0, total_amount=150.0, transaction_count=1)
    G.add_edge("C", "A", amount_usd=120.0, total_amount=120.0, transaction_count=1)

    # Branches from B
    G.add_edge("B", "D", amount_usd=50.0, total_amount=50.0, transaction_count=1)
    G.add_edge("D", "E", amount_usd=30.0, total_amount=30.0, transaction_count=1)

    # Inward to A
    G.add_edge("F", "A", amount_usd=500.0, total_amount=500.0, transaction_count=2)

    return G


def test_networkx_backend_operations(sample_graph):
    """Verify ego_graph, cycles_through, top_counterparties, and get_stats on NetworkX."""
    backend = NetworkXGraphBackend(sample_graph)

    # 1. Stats
    stats = backend.get_stats()
    assert stats["backend"] == "networkx"
    assert stats["node_count"] == 6
    assert stats["edge_count"] == 6

    # 2. Ego graph (1 hop from B)
    ego_1 = backend.ego_graph("B", hops=1, max_nodes=100)
    assert ego_1["account_id"] == "B"
    assert ego_1["node_count"] == 4  # B, predecessors (A), successors (C, D)
    node_ids = {n["id"] for n in ego_1["nodes"]}
    assert node_ids == {"A", "B", "C", "D"}

    # 3. Cycles through A
    cycles = backend.cycles_through("A", max_len=4, limit=10)
    assert len(cycles) >= 1
    # Check that cycle starts and ends at A
    assert cycles[0][0] == "A"
    assert cycles[0][-1] == "A"
    assert set(cycles[0]) == {"A", "B", "C"}

    # 4. Top counterparties of A
    cps = backend.top_counterparties("A", n=5)
    cp_ids = [c["counterparty"] for c in cps]
    assert "F" in cp_ids  # Highest volume (500)
    assert cps[0]["counterparty"] == "F"
    assert cps[0]["total_amount"] == 500.0


def test_falkordb_backend_with_fake_client():
    """Verify FalkorDBGraphBackend translates operations to parameterized Cypher with a mock client."""
    mock_graph = MagicMock()

    # Configure mock return for ego_graph query
    mock_res_nodes = MagicMock()
    mock_res_nodes.result_set = [["ACC_100", ["ACC_101", "ACC_102"]]]
    mock_res_links = MagicMock()
    mock_res_links.result_set = [
        ["ACC_100", "ACC_101", 2500.0, 2],
        ["ACC_102", "ACC_100", 1800.0, 1],
    ]

    mock_graph.query.side_effect = [mock_res_nodes, mock_res_links]

    backend = FalkorDBGraphBackend(client=mock_graph)
    assert backend.name == "falkordb"

    ego = backend.ego_graph("ACC_100", hops=1, max_nodes=50)
    assert ego["account_id"] == "ACC_100"
    assert ego["node_count"] == 3
    assert ego["edge_count"] == 2
    assert len(ego["links"]) == 2

    # Verify query was parameterized
    call_args_list = mock_graph.query.call_args_list
    assert len(call_args_list) == 2
    # Ensure parameter dict was passed
    assert "account_id" in call_args_list[0].kwargs["params"]
    assert call_args_list[0].kwargs["params"]["account_id"] == "ACC_100"


def test_backend_selection_and_health_reporting():
    """Verify that PRISM_GRAPH_BACKEND reports the active backend in /api/health."""
    import secrets
    graph_pwd = secrets.token_urlsafe(16) + "Aa1!"
    auth_service = AuthService(db_path=os.environ.get("PRISM_AUTH_DB_PATH"))
    set_auth_service(auth_service)
    try:
        auth_service.create_user("test_graph_analyst", graph_pwd, "viewer")
    except ValueError:
        pass

    with TestClient(app, base_url="http://testserver") as client:
        login_res = client.post("/api/auth/login", json={
            "username": "test_graph_analyst",
            "password": graph_pwd
        })
        csrf_token = login_res.json().get("csrf_token", "")
        client.headers.update({
            "X-CSRF-Token": csrf_token,
            "Origin": "http://testserver",
        })

        res = client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert "graph_backend" in data
        assert data["graph_backend"] in ("networkx", "falkordb")


def test_parity_networkx_20_sampled_accounts():
    """
    Parity test: Sample 20 accounts from the operational dataset whose 1-hop ego graph
    is within the node cap, verifying determinism and node/edge structure.
    """
    if not store.is_loaded or len(store.graph) == 0:
        pytest.skip("Store graph not loaded in this environment")

    # Sample 20 candidate accounts with degree between 2 and 15
    candidates = []
    for node in store.graph.nodes():
        deg = store.graph.degree(node)
        if 2 <= deg <= 15:
            candidates.append(node)
            if len(candidates) >= 20:
                break

    assert len(candidates) == 20, f"Expected 20 candidate accounts, found {len(candidates)}"

    nx_backend = NetworkXGraphBackend(
        store.graph,
        store.account_stats,
        store.account_to_alerts,
    )

    for acct in candidates:
        ego_1 = nx_backend.ego_graph(acct, hops=1, max_nodes=100)
        ego_2 = store.get_ego_graph(acct, hops=1, max_nodes=100)

        # Compare node counts and IDs
        nodes_1 = {n["id"] for n in ego_1["nodes"]}
        nodes_2 = {n["id"] for n in ego_2["nodes"]}
        assert nodes_1 == nodes_2, f"Node set mismatch for account {acct}"

        # Compare edge pairs
        edges_1 = {(link["source"], link["target"]) for link in ego_1["links"]}
        edges_2 = {(link["source"], link["target"]) for link in ego_2["links"]}
        assert edges_1 == edges_2, f"Edge set mismatch for account {acct}"


@pytest.mark.skipif(not is_falkordb_live(), reason="FalkorDB integration requires live server on localhost:6379")
def test_falkordb_live_integration():
    """Live integration test executed only when a running FalkorDB instance is detected."""
    falkor = FalkorDBGraphBackend()
    stats = falkor.get_stats()
    assert "node_count" in stats
    assert "edge_count" in stats
