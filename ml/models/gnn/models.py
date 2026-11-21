"""
PRISM Direction-Preserving Inductive GraphSAGE Architecture.
Performs edge-level fraud classification over dynamic financial transaction graphs.
Preserves fund flow (forward) and counterparty citation (reverse) directions,
combines node embeddings with 30-dim edge features, and supports unseen cold-start nodes.
"""

from __future__ import annotations

import logging
from typing import Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GATv2Conv, SAGEConv

from ml.models.gnn.dataset import GraphSnapshot

logger = logging.getLogger(__name__)


class DirectionalGraphSAGE(nn.Module):
    """
    Direction-Preserving Inductive GraphSAGE for Edge Classification.

    Architecture:
    1. Bidirectional Node Embedding:
       - Forward SAGEConv along edge_index (u -> v, fund flow)
       - Reverse SAGEConv along edge_index_rev (v -> u, counterparty citation)
       - Layer-wise concatenation, LayerNorm, and Dropout
    2. Edge Representation:
       - Concatenates source node embedding h_u, destination node embedding h_v,
         and 30-dimensional edge attributes a_uv.
    3. Edge Classifier Head:
       - Multi-Layer Perceptron (MLP) with residual capacity and dropout
       - Outputs raw logits for binary classification.
    """

    def __init__(
        self,
        node_in_dim: int = 14,
        edge_in_dim: int = 30,
        hidden_dim: int = 64,
        num_layers: int = 2,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.node_in_dim = node_in_dim
        self.edge_in_dim = edge_in_dim
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.dropout_rate = dropout

        if hidden_dim % 2 != 0:
            raise ValueError(f"hidden_dim must be divisible by 2 for bidirectional concatenation, got {hidden_dim}")

        half_dim = hidden_dim // 2

        # Layer 1: Node in_dim (14) -> Forward (half_dim) + Reverse (half_dim) = hidden_dim
        self.conv_fwd_1 = SAGEConv(node_in_dim, half_dim, aggr="mean")
        self.conv_rev_1 = SAGEConv(node_in_dim, half_dim, aggr="mean")
        self.norm_1 = nn.LayerNorm(hidden_dim)

        # Layer 2 (Optional multi-layer): hidden_dim -> Forward (half_dim) + Reverse (half_dim) = hidden_dim
        if num_layers > 1:
            self.conv_fwd_2 = SAGEConv(hidden_dim, half_dim, aggr="mean")
            self.conv_rev_2 = SAGEConv(hidden_dim, half_dim, aggr="mean")
            self.norm_2 = nn.LayerNorm(hidden_dim)
        else:
            self.conv_fwd_2 = None
            self.conv_rev_2 = None
            self.norm_2 = None

        self.dropout = nn.Dropout(dropout)

        # Edge Classifier MLP:
        # Input dimension = h_u (hidden_dim) + h_v (hidden_dim) + edge_attr (edge_in_dim)
        edge_mlp_in_dim = 2 * hidden_dim + edge_in_dim
        self.edge_mlp = nn.Sequential(
            nn.Linear(edge_mlp_in_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward_node_embeddings(
        self,
        x: torch.Tensor,
        edge_index: torch.Tensor,
        edge_index_rev: torch.Tensor,
    ) -> torch.Tensor:
        """
        Compute direction-preserving node representations.
        
        Args:
            x: Node feature matrix [N, node_in_dim]
            edge_index: Forward flow edges [2, E] (u -> v)
            edge_index_rev: Reverse citation edges [2, E] (v -> u)
            
        Returns:
            h: Bidirectional node embeddings [N, hidden_dim]
        """
        # Hop 1
        h_fwd = self.conv_fwd_1(x, edge_index)
        h_rev = self.conv_rev_1(x, edge_index_rev)
        h = torch.cat([h_fwd, h_rev], dim=-1)
        h = self.norm_1(h)
        h = F.relu(h)
        h = self.dropout(h)

        # Hop 2
        if self.num_layers > 1 and self.conv_fwd_2 is not None and self.conv_rev_2 is not None:
            h_fwd2 = self.conv_fwd_2(h, edge_index)
            h_rev2 = self.conv_rev_2(h, edge_index_rev)
            h2 = torch.cat([h_fwd2, h_rev2], dim=-1)
            h = self.norm_2(h2)
            h = F.relu(h)
            h = self.dropout(h)

        return h

    def forward_edge_logits(
        self,
        node_embeddings: torch.Tensor,
        edge_pairs: torch.Tensor,
        edge_attr: torch.Tensor,
    ) -> torch.Tensor:
        """
        Compute edge classification logits from endpoint node embeddings and edge attributes.
        
        Args:
            node_embeddings: [N, hidden_dim]
            edge_pairs: [2, E] containing (src_idx, dst_idx)
            edge_attr: [E, edge_in_dim]
            
        Returns:
            logits: [E] raw logit scores
        """
        src_indices = edge_pairs[0]
        dst_indices = edge_pairs[1]

        h_u = node_embeddings[src_indices]  # [E, hidden_dim]
        h_v = node_embeddings[dst_indices]  # [E, hidden_dim]

        # Concatenate [h_u, h_v, edge_attr]
        edge_repr = torch.cat([h_u, h_v, edge_attr], dim=-1)  # [E, 2*hidden_dim + edge_in_dim]
        logits = self.edge_mlp(edge_repr).squeeze(-1)          # [E]
        return logits

    def forward(self, snapshot: GraphSnapshot) -> torch.Tensor:
        """
        End-to-end forward pass on a GraphSnapshot.
        
        Args:
            snapshot: PyG GraphSnapshot containing x, edge_index, edge_index_rev, edge_pairs, edge_attr
            
        Returns:
            logits: [E] tensor of edge fraud prediction logits
        """
        node_embeddings = self.forward_node_embeddings(
            x=snapshot.x,
            edge_index=snapshot.edge_index,
            edge_index_rev=snapshot.edge_index_rev,
        )
        return self.forward_edge_logits(
            node_embeddings=node_embeddings,
            edge_pairs=snapshot.edge_pairs,
            edge_attr=snapshot.edge_attr,
        )

    def predict_proba(self, snapshot: GraphSnapshot) -> torch.Tensor:
        """
        Compute edge fraud probabilities via sigmoid activation.
        
        Args:
            snapshot: PyG GraphSnapshot
            
        Returns:
            probs: [E] tensor of predicted probabilities in [0, 1]
        """
        self.eval()
        with torch.no_grad():
            logits = self.forward(snapshot)
            probs = torch.sigmoid(logits)
        return probs


class DirectionalGAT(nn.Module):
    """
    Direction-Preserving Graph Attention Network (GATv2) for Edge Classification.
    Uses separate forward (fund flow) and reverse (counterparty citation) operators
    with multi-head attention (4 heads) and an edge-MLP classifier head.
    """

    def __init__(
        self,
        node_in_dim: int = 14,
        edge_in_dim: int = 30,
        hidden_dim: int = 64,
        num_layers: int = 2,
        heads: int = 4,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.node_in_dim = node_in_dim
        self.edge_in_dim = edge_in_dim
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.heads = heads
        self.dropout_rate = dropout

        if hidden_dim % (2 * heads) != 0:
            raise ValueError(f"hidden_dim must be divisible by 2*heads ({2*heads}), got {hidden_dim}")

        half_dim = hidden_dim // 2
        head_dim = half_dim // heads

        # Layer 1
        self.conv_fwd_1 = GATv2Conv(node_in_dim, head_dim, heads=heads, concat=True, dropout=dropout)
        self.conv_rev_1 = GATv2Conv(node_in_dim, head_dim, heads=heads, concat=True, dropout=dropout)
        self.norm_1 = nn.LayerNorm(hidden_dim)

        # Layer 2
        if num_layers > 1:
            self.conv_fwd_2 = GATv2Conv(hidden_dim, head_dim, heads=heads, concat=True, dropout=dropout)
            self.conv_rev_2 = GATv2Conv(hidden_dim, head_dim, heads=heads, concat=True, dropout=dropout)
            self.norm_2 = nn.LayerNorm(hidden_dim)
        else:
            self.conv_fwd_2 = None
            self.conv_rev_2 = None
            self.norm_2 = None

        self.dropout = nn.Dropout(dropout)

        # Edge Classifier MLP (identical width and head to DirectionalGraphSAGE)
        edge_mlp_in_dim = 2 * hidden_dim + edge_in_dim
        self.edge_mlp = nn.Sequential(
            nn.Linear(edge_mlp_in_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward_node_embeddings(
        self,
        x: torch.Tensor,
        edge_index: torch.Tensor,
        edge_index_rev: torch.Tensor,
    ) -> torch.Tensor:
        # Hop 1
        h_fwd = self.conv_fwd_1(x, edge_index)
        h_rev = self.conv_rev_1(x, edge_index_rev)
        h = torch.cat([h_fwd, h_rev], dim=-1)
        h = self.norm_1(h)
        h = F.relu(h)
        h = self.dropout(h)

        # Hop 2
        if self.num_layers > 1 and self.conv_fwd_2 is not None and self.conv_rev_2 is not None:
            h_fwd2 = self.conv_fwd_2(h, edge_index)
            h_rev2 = self.conv_rev_2(h, edge_index_rev)
            h2 = torch.cat([h_fwd2, h_rev2], dim=-1)
            h = self.norm_2(h2)
            h = F.relu(h)
            h = self.dropout(h)

        return h

    def forward_edge_logits(
        self,
        node_embeddings: torch.Tensor,
        edge_pairs: torch.Tensor,
        edge_attr: torch.Tensor,
    ) -> torch.Tensor:
        src_indices = edge_pairs[0]
        dst_indices = edge_pairs[1]
        h_u = node_embeddings[src_indices]
        h_v = node_embeddings[dst_indices]
        edge_repr = torch.cat([h_u, h_v, edge_attr], dim=-1)
        return self.edge_mlp(edge_repr).squeeze(-1)

    def forward(self, snapshot: GraphSnapshot) -> torch.Tensor:
        node_embeddings = self.forward_node_embeddings(
            x=snapshot.x,
            edge_index=snapshot.edge_index,
            edge_index_rev=snapshot.edge_index_rev,
        )
        return self.forward_edge_logits(
            node_embeddings=node_embeddings,
            edge_pairs=snapshot.edge_pairs,
            edge_attr=snapshot.edge_attr,
        )

    def predict_proba(self, snapshot: GraphSnapshot) -> torch.Tensor:
        self.eval()
        with torch.no_grad():
            logits = self.forward(snapshot)
            probs = torch.sigmoid(logits)
        return probs
