"""
PRISM FalkorDB Idempotent Ingestion Script
Loads transaction data into FalkorDB using batched UNWIND and MERGE operations with parameterized Cypher queries.
Schema: (:Account {id}) -[:TRANSFER {txn_id, amount_usd, ts, partition}]-> (:Account)
Index: Account.id
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from falkordb import FalkorDB


def compute_partition(ts_str: str) -> str:
    """Canonical chronological partition boundaries."""
    t_val_start = "2022-09-07 16:43:00"
    t_test_start = "2022-09-09 04:41:00"
    if ts_str <= t_val_start:
        return "train"
    elif ts_str <= t_test_start:
        return "val"
    else:
        return "test"


def ingest_transactions(
    parquet_path: str,
    host: str = "127.0.0.1",
    port: int = 6379,
    password: str | None = None,
    graph_name: str = "prism",
    batch_size: int = 2000,
    wipe: bool = False,
) -> int:
    path = Path(parquet_path)
    if not path.exists():
        print(f"Error: Transaction data not found at {path}", file=sys.stderr)
        return 1

    print(f"Connecting to FalkorDB at {host}:{port} (graph: '{graph_name}')...")
    try:
        driver = FalkorDB(host=host, port=port, password=password)
        graph = driver.select_graph(graph_name)
    except Exception as e:
        print(f"Failed to connect to FalkorDB: {e}", file=sys.stderr)
        return 1

    if wipe:
        print("Clearing existing graph...")
        try:
            graph.delete()
            graph = driver.select_graph(graph_name)
        except Exception:
            pass

    print(f"Loading transaction dataset from {path}...")
    df = pd.read_parquet(path)
    print(f"Total transactions to ingest: {len(df):,}")

    # Ensure schema index
    print("Creating index on (:Account.id)...")
    try:
        graph.query("CREATE INDEX FOR (a:Account) ON (a.id)")
    except Exception as e:
        # Index may already exist
        print(f"Notice: Index setup: {e}")

    # Prepare batches
    amt_col = "amount_usd" if "amount_usd" in df.columns else "amount"
    records: List[Dict[str, Any]] = []

    print("Transforming transactions for UNWIND batch ingestion...")
    for _, row in df.iterrows():
        ts_val = str(row["timestamp"])
        records.append({
            "txn_id": str(row["transaction_id"]),
            "sender": str(row["sender_id"]),
            "receiver": str(row["receiver_id"]),
            "amount_usd": float(row[amt_col]),
            "ts": ts_val,
            "partition": compute_partition(ts_val),
        })

    # Parameterized batch ingestion query
    cypher_ingest = """
    UNWIND $batch AS row
    MERGE (src:Account {id: row.sender})
    MERGE (dst:Account {id: row.receiver})
    CREATE (src)-[:TRANSFER {
        txn_id: row.txn_id,
        amount_usd: row.amount_usd,
        ts: row.ts,
        partition: row.partition
    }]->(dst)
    """

    total_batches = (len(records) + batch_size - 1) // batch_size
    print(f"Ingesting {len(records):,} records in {total_batches} batches of up to {batch_size}...")

    for i in range(0, len(records), batch_size):
        batch = records[i : i + batch_size]
        batch_num = (i // batch_size) + 1
        try:
            graph.query(cypher_ingest, params={"batch": batch})
            if batch_num % 10 == 0 or batch_num == total_batches:
                print(f"  Processed batch {batch_num}/{total_batches} ({(i + len(batch)):,} / {len(records):,})")
        except Exception as e:
            print(f"Error executing batch {batch_num}: {e}", file=sys.stderr)
            return 1

    print("Ingestion complete. Verifying graph statistics...")
    res_nodes = graph.query("MATCH (a:Account) RETURN count(a)")
    res_edges = graph.query("MATCH ()-[r:TRANSFER]->() RETURN count(r)")
    node_count = res_nodes.result_set[0][0] if res_nodes.result_set else 0
    edge_count = res_edges.result_set[0][0] if res_edges.result_set else 0
    print(f"FalkorDB Graph '{graph_name}' contains {node_count:,} accounts and {edge_count:,} transfers.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest PRISM transactions into FalkorDB")
    parser.add_argument(
        "--data-path",
        default="data/processed/ibm_aml/transactions.parquet",
        help="Path to transactions parquet",
    )
    parser.add_argument("--host", default=os.getenv("FALKORDB_HOST", "127.0.0.1"), help="FalkorDB host")
    parser.add_argument("--port", type=int, default=int(os.getenv("FALKORDB_PORT", "6379")), help="FalkorDB port")
    parser.add_argument("--password", default=os.getenv("FALKORDB_PASSWORD"), help="FalkorDB password")
    parser.add_argument("--graph-name", default=os.getenv("FALKORDB_GRAPH_NAME", "prism"), help="Graph identifier")
    parser.add_argument("--batch-size", type=int, default=2000, help="Batch size for UNWIND")
    parser.add_argument("--wipe", action="store_true", help="Delete existing graph before ingesting")

    args = parser.parse_args()
    return ingest_transactions(
        parquet_path=args.data_path,
        host=args.host,
        port=args.port,
        password=args.password,
        graph_name=args.graph_name,
        batch_size=args.batch_size,
        wipe=args.wipe,
    )


if __name__ == "__main__":
    sys.exit(main())
