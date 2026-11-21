import React, { useEffect, useState, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import ForceGraph2D from 'react-force-graph-2d';
import { api } from '../services/api';

export default function GraphViewPage() {
  const { id } = useParams();
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [hops, setHops] = useState(1);
  const [maxNodes, setMaxNodes] = useState(100);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const fgRef = useRef();
  const containerRef = useRef();
  const [dimensions, setDimensions] = useState({ width: 800, height: 600 });

  useEffect(() => {
    if (!containerRef.current) return;
    const updateDimensions = () => {
      if (containerRef.current) {
        const clientWidth = containerRef.current.clientWidth;
        if (clientWidth > 0) {
          setDimensions({
            width: clientWidth,
            height: Math.min(620, Math.max(450, window.innerHeight - 260)),
          });
        }
      }
    };
    updateDimensions();
    const observer = new ResizeObserver(updateDimensions);
    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);

  const fetchGraph = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getAccountGraph(id, hops, maxNodes);
      // Map API links to force-graph compatible format
      const formatted = {
        nodes: data.nodes.map((n) => ({
          ...n,
          val: n.is_target ? 12 : n.is_flagged ? 8 : 5,
        })),
        links: data.links.map((l) => ({
          ...l,
          source: l.source,
          target: l.target,
        })),
      };
      setGraphData(formatted);
      // Center graph after rendering
      setTimeout(() => {
        if (fgRef.current) {
          fgRef.current.zoomToFit(400, 20);
        }
      }, 500);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGraph();
  }, [id, hops, maxNodes]);

  return (
    <div className="space-y-4 max-w-full overflow-x-hidden">
      {/* Breadcrumb & Navigation */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center space-x-2 text-xs text-slate-500">
          <Link to={`/accounts/${id}`} className="hover:underline text-slate-700">
            Account Profile
          </Link>
          <span>/</span>
          <span className="font-mono text-slate-900 font-medium break-all">Ego Graph ({id})</span>
        </div>

        {/* Controls */}
        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center space-x-1">
            <label className="text-slate-500">Radius (Hops):</label>
            <select
              value={hops}
              onChange={(e) => setHops(parseInt(e.target.value, 10))}
              className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono"
            >
              <option value="1">1-Hop</option>
              <option value="2">2-Hops</option>
            </select>
          </div>

          <div className="flex items-center space-x-1">
            <label className="text-slate-500">Cap:</label>
            <select
              value={maxNodes}
              onChange={(e) => setMaxNodes(parseInt(e.target.value, 10))}
              className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono"
            >
              <option value="50">50 Nodes</option>
              <option value="100">100 Nodes</option>
              <option value="150">150 Nodes</option>
            </select>
          </div>
        </div>
      </div>

      {/* Canvas Card */}
      <div
        ref={containerRef}
        className="bg-white border border-slate-200 rounded-md overflow-hidden relative w-full"
        style={{ height: `${dimensions.height}px` }}
      >
        {loading && (
          <div className="absolute inset-0 bg-white/70 z-10 flex items-center justify-center text-xs font-mono text-slate-500">
            Rendering directed ego neighborhood...
          </div>
        )}

        {error ? (
          <div className="p-8 text-center text-xs text-red-600 font-mono">
            Error rendering graph: {error}
          </div>
        ) : (
          <ForceGraph2D
            ref={fgRef}
            graphData={graphData}
            width={dimensions.width}
            height={dimensions.height}
            nodeLabel={(n) => `${n.id} (In: ${n.in_degree}, Out: ${n.out_degree}, Vol: $${n.total_volume.toLocaleString()})`}
            nodeColor={(n) => (n.is_target ? '#0f172a' : n.is_flagged ? '#b91c1c' : '#94a3b8')}
            linkColor={(l) => (l.is_flagged ? '#ef4444' : '#cbd5e1')}
            linkDirectionalArrowLength={4}
            linkDirectionalArrowRelPos={1}
            linkWidth={(l) => (l.is_flagged ? 2 : 1)}
            linkDirectionalParticles={1}
            linkDirectionalParticleSpeed={0.005}
            onNodeClick={(n) => {
              window.location.href = `/accounts/${n.id}`;
            }}
          />
        )}

        {/* Legend */}
        <div className="absolute bottom-3 left-3 bg-white/95 border border-slate-200 p-2.5 rounded text-2xs space-y-1 text-slate-600 shadow-sm pointer-events-none font-sans">
          <div className="font-bold text-slate-900 mb-1">Graph Legend</div>
          <div className="flex items-center space-x-2">
            <span className="w-2.5 h-2.5 rounded-full bg-slate-900"></span>
            <span>Target Account</span>
          </div>
          <div className="flex items-center space-x-2">
            <span className="w-2.5 h-2.5 rounded-full bg-red-700"></span>
            <span>Flagged Counterparty</span>
          </div>
          <div className="flex items-center space-x-2">
            <span className="w-2.5 h-2.5 rounded-full bg-slate-400"></span>
            <span>Standard Counterparty</span>
          </div>
          <div className="text-slate-400 mt-1 italic">Click any node to navigate to profile</div>
        </div>
      </div>
    </div>
  );
}
