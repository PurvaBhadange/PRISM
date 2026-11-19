"""
PRISM In-Memory Data Store & Fast Graph Access
Loads surveillance artifacts, cleaned transactions, and NetworkX directed graph
once at application startup to provide sub-millisecond query latency.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
import numpy as np
import pandas as pd

from ml.preprocessing.cleaner import clean_and_sort_transactions
from backend.app.services.decision_service import DecisionService

logger = logging.getLogger("PRISM.DataStore")


class PRISMDataStore:
    """Singleton in-memory datastore holding surveillance outputs and network graph."""

    def __init__(
        self,
        outputs_dir: str = "data/processed/pipeline_outputs_v2",
        transactions_path: str = "data/processed/ibm_aml/transactions.parquet",
        model_card_path: str = "data/models/OPERATIONAL_MODEL.json",
        db_path: Optional[str] = None,
    ):
        self.outputs_dir = Path(outputs_dir)
        self.transactions_path = Path(transactions_path)
        self.model_card_path = Path(model_card_path)
        self.db_path = db_path if db_path is not None else os.getenv("PRISM_DB_PATH", "data/decisions.db")

        self.summary: Dict[str, Any] = {}
        self.alerts_list: List[Dict[str, Any]] = []
        self.alerts_by_id: Dict[str, Dict[str, Any]] = {}
        self.incidents_list: List[Dict[str, Any]] = []
        self.incidents_by_id: Dict[str, Dict[str, Any]] = {}
        self.model_card: Dict[str, Any] = {}

        self.df_clean: pd.DataFrame = pd.DataFrame()
        self.graph: nx.DiGraph = nx.DiGraph()

        # Fast entity lookups
        self.account_to_alerts: Dict[str, List[str]] = {}
        self.account_to_incidents: Dict[str, List[str]] = {}
        self.account_stats: Dict[str, Dict[str, Any]] = {}

        self._decision_service: DecisionService = DecisionService(db_path=self.db_path)
        self.is_loaded: bool = False

    @property
    def decision_service(self) -> DecisionService:
        current_env = os.getenv("PRISM_DB_PATH")
        if current_env and current_env != self._decision_service.db_path:
            self._decision_service = DecisionService(db_path=current_env)
        return self._decision_service

    @decision_service.setter
    def decision_service(self, svc: DecisionService) -> None:
        self._decision_service = svc

    def load(self) -> None:
        """Load all surveillance artifacts and construct graph once at startup."""
        if self.is_loaded:
            return

        logger.info(f"Loading surveillance artifacts from {self.outputs_dir}...")

        # 1. Pipeline Summary
        summary_file = self.outputs_dir / "pipeline_summary.json"
        if summary_file.exists():
            with open(summary_file, "r", encoding="utf-8") as f:
                self.summary = json.load(f)
        else:
            logger.warning(f"Summary file not found at {summary_file}")

        # 2. Alerts
        alerts_file = self.outputs_dir / "prism_alerts.json"
        if alerts_file.exists():
            with open(alerts_file, "r", encoding="utf-8") as f:
                self.alerts_list = json.load(f)
            self.alerts_by_id = {a["alert_id"]: a for a in self.alerts_list}
            for a in self.alerts_list:
                for ent in a.get("entities", []):
                    self.account_to_alerts.setdefault(ent, []).append(a["alert_id"])
        logger.info(f"Loaded {len(self.alerts_list):,} alerts.")

        # 3. Incidents
        incidents_file = self.outputs_dir / "prism_incidents.json"
        if incidents_file.exists():
            with open(incidents_file, "r", encoding="utf-8") as f:
                self.incidents_list = json.load(f)
            self.incidents_by_id = {inc["incident_id"]: inc for inc in self.incidents_list}
            for inc in self.incidents_list:
                for ent in inc.get("entities", []):
                    self.account_to_incidents.setdefault(ent, []).append(inc["incident_id"])
        logger.info(f"Loaded {len(self.incidents_list):,} incidents.")

        # 4. Model Card
        if self.model_card_path.exists():
            with open(self.model_card_path, "r", encoding="utf-8") as f:
                self.model_card = json.load(f)
        else:
            logger.warning(f"Model card not found at {self.model_card_path}")

        # 5. Cleaned Transactions
        if self.transactions_path.exists():
            logger.info(f"Loading and indexing transactions from {self.transactions_path}...")
            df_raw = pd.read_parquet(self.transactions_path)
            self.df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
            grouped = self._build_networkx_graph()
            self._precompute_account_stats(grouped)
            self._enrich_alerts_with_partition_and_recurrence()
            logger.info(f"Loaded {len(self.df_clean):,} cleaned transactions and constructed directed graph.")

        self.is_loaded = True
        logger.info("PRISMDataStore initialization complete.")

    def _enrich_alerts_with_partition_and_recurrence(self) -> None:
        """Enrich all alerts in-memory with 'partition' (train/val/test) and neutral 'recurrence_label'."""
        logger.info("Enriching alerts with partition boundaries and neutral recurrence labels...")
        t_val_start = "2022-09-07 16:43:00"
        t_test_start = "2022-09-09 04:41:00"

        # Precompute edge last timestamps
        edge_last_ts = {}
        if not self.df_clean.empty:
            for u, v, ts in zip(self.df_clean["sender_id"], self.df_clean["receiver_id"], self.df_clean["timestamp"]):
                edge_last_ts[f"{u}->{v}"] = str(ts)

        for a in self.alerts_list:
            ents = a.get("entities", [])
            edge_key = f"{ents[0]}->{ents[1]}" if len(ents) >= 2 else None
            ts = edge_last_ts.get(edge_key) if edge_key else None
            if not ts and a.get("timestamp"):
                ts = str(a["timestamp"])

            if ts is None or ts <= t_val_start:
                part = "train"
            elif ts <= t_test_start:
                part = "val"
            else:
                part = "test"
            a["partition"] = part

            # Neutral recurrence label
            lvl = a.get("escalation", {}).get("level", 1)
            if lvl == 1:
                a["recurrence_label"] = "Seen in 1 window"
            elif lvl == 2:
                a["recurrence_label"] = "Seen in 2 windows"
            else:
                a["recurrence_label"] = "Seen in 3+ windows"

    def _build_networkx_graph(self) -> pd.DataFrame:
        """Construct an in-memory directed NetworkX multigraph/graph of all transactions."""
        self.graph = nx.DiGraph()
        amt_col = "amount_usd" if "amount_usd" in self.df_clean.columns else "amount"

        # Edge aggregates
        grouped = self.df_clean.groupby(["sender_id", "receiver_id"]).agg(
            total_amount=(amt_col, "sum"),
            transaction_count=("transaction_id", "count"),
            is_fraud=("is_fraud", "any"),
        ).reset_index()

        edges_to_add = [
            (
                str(row.sender_id),
                str(row.receiver_id),
                {
                    "total_amount": float(row.total_amount),
                    "transaction_count": int(row.transaction_count),
                    "is_fraud": bool(row.is_fraud),
                },
            )
            for row in grouped.itertuples(index=False)
        ]
        self.graph.add_edges_from(edges_to_add)
        return grouped

    def _precompute_account_stats(self, grouped: pd.DataFrame) -> None:
        """Precompute degrees and total in/out volume for all entities."""
        amt_col = "amount_usd" if "amount_usd" in self.df_clean.columns else "amount"

        sent_df = self.df_clean.groupby("sender_id").agg(
            total_sent=(amt_col, "sum"),
            out_txns=("transaction_id", "count"),
        )
        recv_df = self.df_clean.groupby("receiver_id").agg(
            total_recv=(amt_col, "sum"),
            in_txns=("transaction_id", "count"),
        )

        out_deg_dict = grouped["sender_id"].value_counts().to_dict()
        in_deg_dict = grouped["receiver_id"].value_counts().to_dict()

        all_accounts = set(self.df_clean["sender_id"]).union(set(self.df_clean["receiver_id"]))
        sent_dict = sent_df.to_dict(orient="index")
        recv_dict = recv_df.to_dict(orient="index")

        for acct in all_accounts:
            s_info = sent_dict.get(acct)
            r_info = recv_dict.get(acct)

            tot_sent = float(s_info["total_sent"]) if s_info else 0.0
            tot_recv = float(r_info["total_recv"]) if r_info else 0.0
            out_deg = int(out_deg_dict.get(acct, 0))
            in_deg = int(in_deg_dict.get(acct, 0))
            n_txns = (int(s_info["out_txns"]) if s_info else 0) + (int(r_info["in_txns"]) if r_info else 0)

            self.account_stats[acct] = {
                "account_id": acct,
                "in_degree": in_deg,
                "out_degree": out_deg,
                "total_sent_usd": tot_sent,
                "total_received_usd": tot_recv,
                "net_flow_usd": tot_recv - tot_sent,
                "transaction_count": n_txns,
                "associated_alert_ids": self.account_to_alerts.get(acct, []),
                "associated_incident_ids": self.account_to_incidents.get(acct, []),
                "is_flagged": len(self.account_to_alerts.get(acct, [])) > 0,
            }

    def get_ego_graph(
        self,
        account_id: str,
        hops: int = 1,
        max_nodes: int = 100,
        max_edges: int = 150,
    ) -> Dict[str, Any]:
        """
        Extract directed ego subgraph around an account up to `hops` (1 to 3),
        capped at max_nodes and max_edges.
        """
        if account_id not in self.graph:
            return {"account_id": account_id, "hops": hops, "node_count": 0, "edge_count": 0, "nodes": [], "links": []}

        # BFS ego expansion
        visited_nodes: Set[str] = {account_id}
        frontier: Set[str] = {account_id}

        for _ in range(hops):
            next_frontier: Set[str] = set()
            for n in frontier:
                successors = set(self.graph.successors(n))
                predecessors = set(self.graph.predecessors(n))
                neighbors = successors.union(predecessors)
                for nbr in neighbors:
                    if nbr not in visited_nodes:
                        visited_nodes.add(nbr)
                        next_frontier.add(nbr)
                        if len(visited_nodes) >= max_nodes:
                            break
                if len(visited_nodes) >= max_nodes:
                    break
            frontier = next_frontier
            if len(visited_nodes) >= max_nodes:
                break

        subg = self.graph.subgraph(visited_nodes)

        nodes: List[Dict[str, Any]] = []
        for n in subg.nodes():
            stats = self.account_stats.get(n, {})
            tot_vol = stats.get("total_sent_usd", 0.0) + stats.get("total_received_usd", 0.0)
            nodes.append({
                "id": str(n),
                "in_degree": self.graph.in_degree(n),
                "out_degree": self.graph.out_degree(n),
                "total_volume": float(tot_vol),
                "is_target": str(n) == account_id,
                "is_flagged": len(self.account_to_alerts.get(str(n), [])) > 0,
            })

        links: List[Dict[str, Any]] = []
        for u, v, data in subg.edges(data=True):
            if len(links) >= max_edges:
                break
            links.append({
                "source": str(u),
                "target": str(v),
                "total_amount": float(data.get("total_amount", 0.0)),
                "transaction_count": int(data.get("transaction_count", 1)),
                "is_fraud": bool(data.get("is_fraud", False)),
            })

        return {
            "account_id": account_id,
            "hops": hops,
            "node_count": len(nodes),
            "edge_count": len(links),
            "nodes": nodes,
            "links": links,
        }


# Global store instance
store = PRISMDataStore()
