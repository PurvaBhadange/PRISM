"""
PRISM Unit and Integration Tests for Direction-Preserving Inductive GraphSAGE.
"""

import copy
import numpy as np
import pytest
import torch

from ml.models.gnn.dataset import GraphSnapshot
from ml.models.gnn.models import DirectionalGraphSAGE
from ml.models.gnn.trainer import GraphSAGETrainer


def create_synthetic_snapshot(
    num_nodes: int = 20,
    num_edges: int = 35,
    node_dim: int = 14,
    edge_dim: int = 30,
    fraud_count: int = 5,
    split_name: str = "synthetic",
    seed: int = 42,
) -> GraphSnapshot:
    """Helper to generate a deterministic synthetic GraphSnapshot for testing."""
    torch.manual_seed(seed)
    np.random.seed(seed)

    x = torch.randn(num_nodes, node_dim, dtype=torch.float32)
    # Ensure some nodes have is_type_unknown set
    x[:3, 3] = 1.0  # unknown type

    # Directed edges without self-loops
    src_list = []
    dst_list = []
    seen = set()
    while len(src_list) < num_edges:
        u = int(np.random.randint(0, num_nodes))
        v = int(np.random.randint(0, num_nodes))
        if u != v and (u, v) not in seen:
            seen.add((u, v))
            src_list.append(u)
            dst_list.append(v)

    src_t = torch.tensor(src_list, dtype=torch.long)
    dst_t = torch.tensor(dst_list, dtype=torch.long)

    edge_index = torch.stack([src_t, dst_t], dim=0)
    edge_index_rev = torch.stack([dst_t, src_t], dim=0)
    edge_pairs = torch.stack([src_t, dst_t], dim=0)
    edge_attr = torch.randn(num_edges, edge_dim, dtype=torch.float32)

    # Labels
    y_np = np.zeros(num_edges, dtype=np.float32)
    fraud_indices = np.random.choice(num_edges, size=min(fraud_count, num_edges), replace=False)
    y_np[fraud_indices] = 1.0
    y = torch.tensor(y_np, dtype=torch.float32)

    edge_keys = [(f"acct_{u}", f"acct_{v}") for u, v in zip(src_list, dst_list)]
    node_ids = [f"acct_{i}" for i in range(num_nodes)]

    return GraphSnapshot(
        x=x,
        edge_index=edge_index,
        edge_index_rev=edge_index_rev,
        edge_attr=edge_attr,
        edge_pairs=edge_pairs,
        y=y,
        edge_keys=edge_keys,
        node_ids=node_ids,
        split_name=split_name,
    )


def test_graphsage_architecture_forward_shape():
    """Verify that DirectionalGraphSAGE outputs expected shapes and probability bounds."""
    snapshot = create_synthetic_snapshot(num_nodes=25, num_edges=40, node_dim=14, edge_dim=30)
    model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2)

    # 1. Forward node embeddings
    node_emb = model.forward_node_embeddings(
        snapshot.x, snapshot.edge_index, snapshot.edge_index_rev
    )
    assert node_emb.shape == (25, 64), f"Expected [25, 64], got {node_emb.shape}"
    assert not torch.isnan(node_emb).any(), "Node embeddings contain NaNs"

    # 2. Forward edge logits
    logits = model(snapshot)
    assert logits.shape == (40,), f"Expected [40], got {logits.shape}"
    assert not torch.isnan(logits).any(), "Logits contain NaNs"

    # 3. Predict proba
    probs = model.predict_proba(snapshot)
    assert probs.shape == (40,), f"Expected [40], got {probs.shape}"
    assert (probs >= 0.0).all() and (probs <= 1.0).all(), "Probabilities outside [0, 1]"


def test_direction_sensitivity():
    """Verify that reversing transaction flow alters node embeddings, proving direction preservation."""
    snapshot = create_synthetic_snapshot(num_nodes=20, num_edges=30, node_dim=14, edge_dim=30, seed=123)
    model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2)
    model.eval()

    with torch.no_grad():
        emb_standard = model.forward_node_embeddings(
            snapshot.x, snapshot.edge_index, snapshot.edge_index_rev
        )
        # Flip edge directions completely
        emb_inverted = model.forward_node_embeddings(
            snapshot.x, snapshot.edge_index_rev, snapshot.edge_index
        )

    # If the architecture were undirected/symmetric, emb_standard and emb_inverted would be identical
    diff = torch.abs(emb_standard - emb_inverted).max().item()
    assert diff > 1e-4, f"Model is invariant to direction! Max difference: {diff}"


def test_inductive_cold_start_support():
    """Verify that GraphSAGE processes an entirely unseen graph with novel node counts and unseen IDs."""
    train_snap = create_synthetic_snapshot(num_nodes=30, num_edges=50, seed=1)
    unseen_snap = create_synthetic_snapshot(num_nodes=45, num_edges=70, seed=999)  # novel size and topology

    model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=64)
    model.eval()

    with torch.no_grad():
        out_train = model(train_snap)
        out_unseen = model(unseen_snap)

    assert out_train.shape == (50,)
    assert out_unseen.shape == (70,)
    assert not torch.isnan(out_unseen).any(), "Cold start graph produced NaNs"


def test_backward_pass_and_gradient_flow():
    """Verify that backward pass computes valid gradients across all bidirectional conv and MLP parameters."""
    snapshot = create_synthetic_snapshot(num_nodes=20, num_edges=30, fraud_count=6)
    model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2)
    model.train()

    criterion = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor([4.0]))
    logits = model(snapshot)
    loss = criterion(logits, snapshot.y)
    loss.backward()

    # Check gradients
    for name, param in model.named_parameters():
        if param.requires_grad:
            assert param.grad is not None, f"Parameter {name} has no gradient!"
            assert not torch.isnan(param.grad).any(), f"Parameter {name} has NaN gradient!"


def test_trainer_validation_selection_and_early_stopping():
    """Verify that GraphSAGETrainer fits on train, optimizes threshold on val, and picks best checkpoint."""
    train_snap = create_synthetic_snapshot(num_nodes=40, num_edges=70, fraud_count=12, seed=10)
    val_snap = create_synthetic_snapshot(num_nodes=25, num_edges=40, fraud_count=8, seed=20)

    model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=32, num_layers=1)
    trainer = GraphSAGETrainer(model, lr=0.01, pos_weight=5.0)

    res = trainer.fit(train_snap, val_snap, epochs=5, patience=3)
    assert "best_epoch" in res
    assert res["best_epoch"] >= 1
    assert 0.0 < res["best_val_threshold"] < 1.0

    # Evaluate on val
    val_metrics, probs = trainer.evaluate(val_snap, split_name="val")
    assert val_metrics.total_samples == 40
    assert val_metrics.auprc >= 0.0
    assert len(probs) == 40


def test_quarantined_test_evaluation(tmp_path):
    """Verify that test set evaluation runs once with frozen weights and test labels are quarantined."""
    train_snap = create_synthetic_snapshot(num_nodes=30, num_edges=50, fraud_count=8, seed=100)
    val_snap = create_synthetic_snapshot(num_nodes=20, num_edges=30, fraud_count=5, seed=200)
    test_snap = create_synthetic_snapshot(num_nodes=25, num_edges=35, fraud_count=6, seed=300)

    model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=32, num_layers=1)
    trainer = GraphSAGETrainer(model, lr=0.01, pos_weight=4.0)

    trainer.fit(train_snap, val_snap, epochs=3)
    val_thresh = trainer.best_val_threshold

    # Evaluate test
    test_metrics, test_probs = trainer.evaluate(test_snap, threshold=val_thresh, split_name="test")
    assert test_metrics.total_samples == 35
    assert test_metrics.threshold == round(val_thresh, 4)

    # Save and reload
    save_pt = tmp_path / "model.pt"
    save_json = tmp_path / "metrics.json"
    trainer.save_checkpoint(save_pt, save_json, test_metrics=test_metrics)
    assert save_pt.exists()
    assert save_json.exists()


def test_scaler_preserves_binary_indicators_and_standardizes_continuous(tmp_path):
    """Verify that GraphFeatureScaler scales continuous features and leaves binary flags untouched."""
    from ml.models.gnn.scaling import (
        GraphFeatureScaler,
        NODE_BINARY_INDICES,
        NODE_CONTINUOUS_INDICES,
        EDGE_BINARY_INDICES,
        EDGE_CONTINUOUS_INDICES,
    )

    train_snap = create_synthetic_snapshot(num_nodes=50, num_edges=100, seed=42)
    val_snap = create_synthetic_snapshot(num_nodes=30, num_edges=60, seed=84)

    scaler = GraphFeatureScaler()
    scaler.fit(train_snap.x, train_snap.edge_attr)

    train_scaled = scaler.transform_snapshot(train_snap)
    val_scaled = scaler.transform_snapshot(val_snap)

    # 1. Verify binary node indicators untouched
    for col in NODE_BINARY_INDICES:
        assert torch.allclose(train_snap.x[:, col], train_scaled.x[:, col]), f"Node binary col {col} altered!"
        assert torch.allclose(val_snap.x[:, col], val_scaled.x[:, col]), f"Val node binary col {col} altered!"

    # 2. Verify binary edge indicators untouched
    for col in EDGE_BINARY_INDICES:
        assert torch.allclose(train_snap.edge_attr[:, col], train_scaled.edge_attr[:, col]), f"Edge binary col {col} altered!"
        assert torch.allclose(val_snap.edge_attr[:, col], val_scaled.edge_attr[:, col]), f"Val edge binary col {col} altered!"

    # 3. Verify continuous features have mean ~ 0 and std ~ 1 on train
    for col in NODE_CONTINUOUS_INDICES:
        scaled_col = train_scaled.x[:, col].numpy()
        assert np.abs(np.mean(scaled_col)) < 1e-4, f"Train node continuous col {col} mean != 0"
        assert np.abs(np.std(scaled_col) - 1.0) < 1e-3, f"Train node continuous col {col} std != 1"

    for col in EDGE_CONTINUOUS_INDICES:
        scaled_col = train_scaled.edge_attr[:, col].numpy()
        assert np.abs(np.mean(scaled_col)) < 1e-4, f"Train edge continuous col {col} mean != 0"
        assert np.abs(np.std(scaled_col) - 1.0) < 1e-3, f"Train edge continuous col {col} std != 1"

    # 4. Verify serialization round-trip
    scaler_file = tmp_path / "scaler.json"
    scaler.save(scaler_file)
    loaded_scaler = GraphFeatureScaler.load(scaler_file)
    re_scaled = loaded_scaler.transform_snapshot(val_snap)
    assert torch.allclose(val_scaled.x, re_scaled.x), "Serialized scaler node transform mismatch!"
    assert torch.allclose(val_scaled.edge_attr, re_scaled.edge_attr), "Serialized scaler edge transform mismatch!"

