"""
PRISM Graph Backend Abstraction Layer
Provides unified interface GraphBackend with NetworkX and FalkorDB implementations.
Selected via PRISM_GRAPH_BACKEND environment variable ('networkx' | 'falkordb').
"""

from __future__ import annotations

import os
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Set

import networkx as nx


class GraphBackend(ABC):
    """Abstract base interface for graph analytics in PRISM."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Returns the name identifier of the graph backend."""
        pass

    @abstractmethod
    def ego_graph(
        self,
        account_id: str,
        hops: int = 1,
        max_nodes: int = 100,
        max_edges: int = 150,
    ) -> Dict[str, Any]:
        """
        Extracts directed ego subgraph around `account_id` up to `hops` (1 to 3),
        capped at `max_nodes` and `max_edges`.
        """
        pass

    @abstractmethod
    def cycles_through(
        self,
        account_id: str,
        max_len: int = 6,
        limit: int = 50,
        timeout_ms: int = 5000,
    ) -> List[List[str]]:
        """
        Finds directed cycles passing through `account_id` of length <= max_len.
        Capped by `limit` and `timeout_ms`.
        """
        pass

    @abstractmethod
    def top_counterparties(
        self,
        account_id: str,
        n: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Aggregates immediate transacting counterparties ordered by total amount.
        """
        pass

    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """Returns topology statistics of the active graph."""
        pass


class NetworkXGraphBackend(GraphBackend):
    """In-memory NetworkX implementation of GraphBackend."""

    def __init__(
        self,
        graph: nx.DiGraph,
        account_stats: Optional[Dict[str, Any]] = None,
        account_to_alerts: Optional[Dict[str, List[Any]]] = None,
    ):
        self.graph = graph
        self.account_stats = account_stats or {}
        self.account_to_alerts = account_to_alerts or {}

    @property
    def name(self) -> str:
        return "networkx"

    def ego_graph(
        self,
        account_id: str,
        hops: int = 1,
        max_nodes: int = 100,
        max_edges: int = 150,
    ) -> Dict[str, Any]:
        if account_id not in self.graph:
            return {
                "account_id": account_id,
                "hops": hops,
                "node_count": 0,
                "edge_count": 0,
                "nodes": [],
                "links": [],
            }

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
                "in_degree": int(self.graph.in_degree(n)),
                "out_degree": int(self.graph.out_degree(n)),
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

    def cycles_through(
        self,
        account_id: str,
        max_len: int = 6,
        limit: int = 50,
        timeout_ms: int = 5000,
    ) -> List[List[str]]:
        if account_id not in self.graph:
            return []

        start_time = time.time()
        timeout_sec = timeout_ms / 1000.0
        cycles: List[List[str]] = []

        # DFS search starting from account_id looking for paths leading back to account_id
        stack: List[Tuple[str, List[str]]] = [(account_id, [account_id])]

        while stack and len(cycles) < limit:
            if (time.time() - start_time) > timeout_sec:
                break
            curr, path = stack.pop()
            for succ in self.graph.successors(curr):
                if succ == account_id and len(path) >= 2:
                    cycles.append(path + [account_id])
                    if len(cycles) >= limit:
                        break
                elif succ not in path and len(path) < max_len:
                    stack.append((succ, path + [succ]))

        return cycles

    def top_counterparties(
        self,
        account_id: str,
        n: int = 10,
    ) -> List[Dict[str, Any]]:
        if account_id not in self.graph:
            return []

        counts: Dict[str, Dict[str, Any]] = {}

        # Outgoing edges
        for _, v, data in self.graph.out_edges(account_id, data=True):
            cp = str(v)
            if cp not in counts:
                counts[cp] = {"counterparty": cp, "transaction_count": 0, "total_amount": 0.0}
            counts[cp]["transaction_count"] += int(data.get("transaction_count", 1))
            counts[cp]["total_amount"] += float(data.get("total_amount", 0.0))

        # Incoming edges
        for u, _, data in self.graph.in_edges(account_id, data=True):
            cp = str(u)
            if cp not in counts:
                counts[cp] = {"counterparty": cp, "transaction_count": 0, "total_amount": 0.0}
            counts[cp]["transaction_count"] += int(data.get("transaction_count", 1))
            counts[cp]["total_amount"] += float(data.get("total_amount", 0.0))

        sorted_cps = sorted(counts.values(), key=lambda x: x["total_amount"], reverse=True)
        return sorted_cps[:n]

    def get_stats(self) -> Dict[str, Any]:
        return {
            "backend": "networkx",
            "node_count": self.graph.number_of_nodes(),
            "edge_count": self.graph.number_of_edges(),
        }


class FalkorDBGraphBackend(GraphBackend):
    """FalkorDB graph database implementation of GraphBackend."""

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        password: Optional[str] = None,
        graph_name: str = "prism",
        client: Optional[Any] = None,
    ):
        self.host = host or os.getenv("FALKORDB_HOST", "127.0.0.1")
        self.port = int(port or os.getenv("FALKORDB_PORT", "6379"))
        self.password = password or os.getenv("FALKORDB_PASSWORD") or None
        self.graph_name = graph_name or os.getenv("FALKORDB_GRAPH_NAME", "prism")
        self._custom_client = client
        self._driver: Optional[Any] = None
        self._graph: Optional[Any] = None

    @property
    def name(self) -> str:
        return "falkordb"

    def _get_graph(self) -> Any:
        if self._custom_client is not None:
            return self._custom_client

        if self._graph is None:
            from falkordb import FalkorDB
            self._driver = FalkorDB(
                host=self.host,
                port=self.port,
                password=self.password,
            )
            self._graph = self._driver.select_graph(self.graph_name)
        return self._graph

    def ego_graph(
        self,
        account_id: str,
        hops: int = 1,
        max_nodes: int = 100,
        max_edges: int = 150,
    ) -> Dict[str, Any]:
        """
        Extracts ego graph using parameterized Cypher path query.
        """
        graph = self._get_graph()
        safe_hops = min(max(1, int(hops)), 3)

        # Query nodes in k-hop neighborhood using parameterized query
        cypher_nodes = f"""
        MATCH (target:Account {{id: $account_id}})
        OPTIONAL MATCH p = (target)-[:TRANSFER*1..{safe_hops}]-(nbr:Account)
        WITH target, collect(DISTINCT nbr) AS nbrs
        RETURN target.id AS target_id, [n IN nbrs | n.id] AS neighbor_ids
        """
        res_nodes = graph.query(cypher_nodes, params={"account_id": account_id})

        if not res_nodes.result_set or not res_nodes.result_set[0][0]:
            return {
                "account_id": account_id,
                "hops": hops,
                "node_count": 0,
                "edge_count": 0,
                "nodes": [],
                "links": [],
            }

        all_node_ids = {account_id}
        nbr_ids = res_nodes.result_set[0][1] or []
        for n_id in nbr_ids:
            if len(all_node_ids) >= max_nodes:
                break
            all_node_ids.add(n_id)

        node_list = list(all_node_ids)

        # Query links between discovered nodes using parameterized query
        cypher_links = """
        MATCH (src:Account)-[r:TRANSFER]->(dst:Account)
        WHERE src.id IN $node_ids AND dst.id IN $node_ids
        RETURN src.id AS source, dst.id AS target, sum(r.amount_usd) AS total_amount, count(r) AS transaction_count
        LIMIT $max_edges
        """
        res_links = graph.query(
            cypher_links,
            params={"node_ids": node_list, "max_edges": max_edges},
        )

        nodes = []
        for nid in node_list:
            nodes.append({
                "id": str(nid),
                "in_degree": 0,
                "out_degree": 0,
                "total_volume": 0.0,
                "is_target": str(nid) == account_id,
                "is_flagged": False,
            })

        links = []
        if res_links.result_set:
            for row in res_links.result_set:
                links.append({
                    "source": str(row[0]),
                    "target": str(row[1]),
                    "total_amount": float(row[2] or 0.0),
                    "transaction_count": int(row[3] or 1),
                    "is_fraud": False,
                })

        return {
            "account_id": account_id,
            "hops": hops,
            "node_count": len(nodes),
            "edge_count": len(links),
            "nodes": nodes,
            "links": links,
        }

    def cycles_through(
        self,
        account_id: str,
        max_len: int = 6,
        limit: int = 50,
        timeout_ms: int = 5000,
    ) -> List[List[str]]:
        graph = self._get_graph()
        safe_max_len = min(max(2, int(max_len)), 6)
        cypher = f"""
        MATCH p = (a:Account {{id: $account_id}})-[:TRANSFER*2..{safe_max_len}]->(a)
        RETURN [n IN nodes(p) | n.id] AS cycle
        LIMIT $limit
        """
        res = graph.query(
            cypher,
            params={"account_id": account_id, "limit": limit},
            timeout=timeout_ms,
        )

        cycles = []
        if res.result_set:
            for row in res.result_set:
                cycles.append(row[0])
        return cycles

    def top_counterparties(
        self,
        account_id: str,
        n: int = 10,
    ) -> List[Dict[str, Any]]:
        graph = self._get_graph()
        cypher = """
        MATCH (a:Account {id: $account_id})-[r:TRANSFER]-(b:Account)
        RETURN b.id AS counterparty, count(r) AS transaction_count, sum(r.amount_usd) AS total_amount
        ORDER BY total_amount DESC
        LIMIT $n
        """
        res = graph.query(cypher, params={"account_id": account_id, "n": n})
        results = []
        if res.result_set:
            for row in res.result_set:
                results.append({
                    "counterparty": str(row[0]),
                    "transaction_count": int(row[1] or 0),
                    "total_amount": float(row[2] or 0.0),
                })
        return results

    def get_stats(self) -> Dict[str, Any]:
        graph = self._get_graph()
        q_nodes = "MATCH (a:Account) RETURN count(a)"
        q_edges = "MATCH ()-[r:TRANSFER]->() RETURN count(r)"
        r_nodes = graph.query(q_nodes)
        r_edges = graph.query(q_edges)
        node_cnt = r_nodes.result_set[0][0] if r_nodes.result_set else 0
        edge_cnt = r_edges.result_set[0][0] if r_edges.result_set else 0
        return {
            "backend": "falkordb",
            "node_count": node_cnt,
            "edge_count": edge_cnt,
        }
