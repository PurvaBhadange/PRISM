"""
PRISM In-Memory Data Store & Fast Graph Access
Loads surveillance artifacts, cleaned transactions, and NetworkX directed graph
once at application startup to provide sub-millisecond query latency.
"""

from __future__ import annotations

import gc
import json
import logging
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

import networkx as nx
import numpy as np
import pandas as pd

from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split
from backend.app.services.decision_service import DecisionService

logger = logging.getLogger("PRISM.DataStore")


class _LazyAccountStatsMapping(Mapping):
    """Read-only mapping that computes account stats on demand from the NetworkX graph."""

    def __init__(self, store_ref: "PRISMDataStore") -> None:
        self._store = store_ref

    def __getitem__(self, account_id: str) -> Dict[str, Any]:
        g = self._store.graph
        if account_id not in g:
            raise KeyError(account_id)
        tot_sent = float(sum(d.get("total_amount", 0.0) for _, _, d in g.out_edges(account_id, data=True)))
        tot_recv = float(sum(d.get("total_amount", 0.0) for _, _, d in g.in_edges(account_id, data=True)))
        out_txns = int(sum(d.get("transaction_count", 0) for _, _, d in g.out_edges(account_id, data=True)))
        in_txns = int(sum(d.get("transaction_count", 0) for _, _, d in g.in_edges(account_id, data=True)))
        return {
            "account_id": account_id,
            "in_degree": int(g.in_degree(account_id)),
            "out_degree": int(g.out_degree(account_id)),
            "total_sent_usd": tot_sent,
            "total_received_usd": tot_recv,
            "net_flow_usd": tot_recv - tot_sent,
            "transaction_count": out_txns + in_txns,
            "associated_alert_ids": self._store.account_to_alerts.get(account_id, []),
            "associated_incident_ids": self._store.account_to_incidents.get(account_id, []),
            "is_flagged": account_id in self._store.account_to_alerts,
        }

    def __iter__(self) -> Iterator[str]:
        return iter(self._store.graph.nodes())

    def __len__(self) -> int:
        return self._store.graph.number_of_nodes()

    def __contains__(self, account_id: object) -> bool:
        return account_id in self._store.graph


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
        self.alert_to_incident: Dict[str, str] = {}
        self.account_stats: Mapping[str, Dict[str, Any]] = _LazyAccountStatsMapping(self)

        # Deduplicated distinct alerted volumes and partition totals
        self.distinct_alerted_txn_ids: Set[str] = set()
        self.alerted_volume_by_partition: Dict[str, float] = {}
        self.tier1_volume_by_partition: Dict[str, float] = {}
        self.total_volume_by_partition: Dict[str, float] = {}

        self.active_graph_backend: str = os.getenv("PRISM_GRAPH_BACKEND", "networkx").lower().strip()
        from backend.app.services.graph_backend import NetworkXGraphBackend
        self.graph_backend = NetworkXGraphBackend(self.graph)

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
                inc_id = inc["incident_id"]
                for aid in inc.get("alert_ids", []):
                    self.alert_to_incident[aid] = inc_id

            # Attach incident_id to all alerts
            for a in self.alerts_list:
                a["incident_id"] = self.alert_to_incident.get(a["alert_id"])
        logger.info(f"Loaded {len(self.incidents_list):,} incidents and mapped alert incident linkages.")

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
            del df_raw
            gc.collect()
            self._enrich_alerts_with_partition_and_recurrence()
            self._enrich_incidents_and_compute_distinct_flow()
            gc.collect()
            grouped = self._build_networkx_graph()
            del grouped
            gc.collect()
            self._precompute_account_stats(pd.DataFrame())
            from backend.app.services.graph_backend import FalkorDBGraphBackend, NetworkXGraphBackend
            if self.active_graph_backend == "falkordb":
                self.graph_backend = FalkorDBGraphBackend()
            else:
                self.graph_backend = NetworkXGraphBackend(
                    graph=self.graph,
                    account_stats=self.account_stats,
                    account_to_alerts=self.account_to_alerts,
                )
            logger.info(f"Loaded {len(self.df_clean):,} cleaned transactions and initialized {self.active_graph_backend} graph backend.")

        self.is_loaded = True
        gc.collect()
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

            if "escalation" in a and isinstance(a["escalation"], dict):
                a["escalation"]["label"] = a["recurrence_label"]

    def _enrich_incidents_and_compute_distinct_flow(self) -> None:
        """Deduplicate incident aggregate flows and compute distinct alerted transaction volume per partition independently from raw transactions."""
        if self.df_clean.empty:
            return

        logger.info("Computing distinct alerted transaction volumes and deduplicating incident flows...")
        amt_col = "amount_usd" if "amount_usd" in self.df_clean.columns else "amount"

        # 1. Split partitions using canonical chronological splitter
        train_df, val_df, test_df, _ = chronological_split(self.df_clean)
        val_ids = set(val_df["transaction_id"])
        test_ids = set(test_df["transaction_id"])

        total_v = {
            "train": float(train_df[amt_col].sum()),
            "val": float(val_df[amt_col].sum()),
            "test": float(test_df[amt_col].sum()),
        }
        del train_df, val_df, test_df
        gc.collect()
        total_v["oos"] = total_v["val"] + total_v["test"]
        total_v["total"] = total_v["train"] + total_v["oos"]
        self.total_volume_by_partition = {k: round(v, 2) for k, v in total_v.items()}

        # Precompute edge & node mappings to transaction IDs and amounts
        edge_txns: Dict[Tuple[str, str], List[Tuple[str, float, str]]] = {}
        node_txns: Dict[str, List[Tuple[str, float, str]]] = {}

        for row in self.df_clean[["transaction_id", "sender_id", "receiver_id", amt_col]].itertuples(index=False):
            tid = str(row[0])
            s = str(row[1])
            r = str(row[2])
            amt = float(row[3])

            if tid in val_ids:
                part = "val"
            elif tid in test_ids:
                part = "test"
            else:
                part = "train"

            item = (tid, amt, part)
            edge_txns.setdefault((s, r), []).append(item)
            node_txns.setdefault(s, []).append(item)
            node_txns.setdefault(r, []).append(item)

        # 2. Map alert_id -> dict of {transaction_id: (amount, partition)}
        alert_txns: Dict[str, Dict[str, Tuple[float, str]]] = {}
        distinct_all_txns: Dict[str, Tuple[float, str]] = {}

        for a in self.alerts_list:
            aid = a.get("alert_id", "")
            ents = a.get("entities", [])
            pt = a.get("pattern_type", "")
            src = a.get("source", "")
            m_txns: Dict[str, Tuple[float, str]] = {}

            if src == "ml" or pt == "ML-Detected Anomaly":
                if len(ents) >= 2:
                    for tid, amt, part in edge_txns.get((ents[0], ents[1]), []):
                        m_txns[tid] = (amt, part)
            elif pt == "Circular Transaction":
                for i in range(len(ents)):
                    u, v = ents[i], ents[(i + 1) % len(ents)]
                    for tid, amt, part in edge_txns.get((u, v), []):
                        m_txns[tid] = (amt, part)
            elif pt == "Rapid Layering":
                for i in range(len(ents) - 1):
                    u, v = ents[i], ents[i + 1]
                    for tid, amt, part in edge_txns.get((u, v), []):
                        m_txns[tid] = (amt, part)
            elif pt == "Smurfing / Structuring":
                target = ents[0]
                for sender in ents[1:]:
                    for tid, amt, part in edge_txns.get((sender, target), []):
                        m_txns[tid] = (amt, part)
            elif pt == "Shell Company Funnel":
                target = ents[0]
                for tid, amt, part in node_txns.get(target, []):
                    m_txns[tid] = (amt, part)
            elif pt == "Dormant Activation":
                target = ents[0]
                for (u, v), txns in edge_txns.items():
                    if u == target:
                        for tid, amt, part in txns:
                            m_txns[tid] = (amt, part)

            alert_txns[aid] = m_txns
            distinct_all_txns.update(m_txns)

        self.distinct_alerted_txn_ids = set(distinct_all_txns.keys())

        # 3. Compute distinct alerted volume per partition
        alerted_v = {"train": 0.0, "val": 0.0, "test": 0.0, "oos": 0.0, "total": 0.0}
        for tid, (amt, part) in distinct_all_txns.items():
            alerted_v[part] += amt
            alerted_v["total"] += amt
            if part in ("val", "test"):
                alerted_v["oos"] += amt
        self.alerted_volume_by_partition = {k: round(v, 2) for k, v in alerted_v.items()}

        # 4. Compute Tier 1 distinct alerted volume per partition
        t1_txns: Dict[str, Tuple[float, str]] = {}
        for a in self.alerts_list:
            if a.get("tier") == 1:
                ents = a.get("entities", [])
                if len(ents) >= 2:
                    for tid, amt, part in edge_txns.get((ents[0], ents[1]), []):
                        t1_txns[tid] = (amt, part)

        t1_v = {"train": 0.0, "val": 0.0, "test": 0.0, "oos": 0.0, "total": 0.0}
        for tid, (amt, part) in t1_txns.items():
            t1_v[part] += amt
            t1_v["total"] += amt
            if part in ("val", "test"):
                t1_v["oos"] += amt
        self.tier1_volume_by_partition = {k: round(v, 2) for k, v in t1_v.items()}

        # 5. Deduplicate incident total_flow across constituent member transactions and calculate incident partitions
        for inc in self.incidents_list:
            inc_txns: Dict[str, float] = {}
            inc_parts: Set[str] = set()
            oos_count = 0
            for aid in inc.get("alert_ids", []):
                for tid, (amt, _) in alert_txns.get(aid, {}).items():
                    inc_txns[tid] = amt
                alert_obj = self.alerts_by_id.get(aid)
                if alert_obj:
                    part = alert_obj.get("partition", "train")
                    inc_parts.add(part)
                    if part in ("val", "test"):
                        oos_count += 1
            if inc_txns:
                inc["total_flow"] = round(sum(inc_txns.values()), 2)
            inc["partitions"] = [p for p in ["train", "val", "test"] if p in inc_parts]
            inc["out_of_sample_alert_count"] = oos_count
        self.incidents_by_id = {inc["incident_id"]: inc for inc in self.incidents_list}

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
        """Retained for compatibility; account stats are served lazily from the graph."""
        self.account_stats = _LazyAccountStatsMapping(self)

    def get_ego_graph(
        self,
        account_id: str,
        hops: int = 1,
        max_nodes: int = 100,
        max_edges: int = 150,
    ) -> Dict[str, Any]:
        """
        Extract directed ego subgraph around an account up to `hops` (1 to 3),
        capped at max_nodes and max_edges via active GraphBackend.
        """
        return self.graph_backend.ego_graph(
            account_id=account_id,
            hops=hops,
            max_nodes=max_nodes,
            max_edges=max_edges,
        )


# Global store instance
store = PRISMDataStore()
