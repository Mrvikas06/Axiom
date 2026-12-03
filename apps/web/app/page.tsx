"use client";

import React, { useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ReactFlow, Background, Controls, MiniMap, Node, Edge } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
  Network,
  Play,
  ShieldCheck,
  Clock,
  ExternalLink,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const PIPELINE_AGENTS = [
  "planner",
  "researcher",
  "extractor",
  "scorer",
  "verifier",
  "conflict",
  "critic",
  "writer",
  "auditor",
];

const SAMPLE_TOPICS = [
  "Does intermittent fasting improve longevity?",
  "Do seed oils cause chronic inflammation in humans?",
  "Is nuclear power safer per TWh than solar and wind?",
];

interface Run {
  id: string;
  topic: string;
  depth: string;
  status: string;
  trust_score: number | null;
  tokens_used: number;
}

interface Conflict {
  id: string;
  cause: string;
  explanation: string;
  severity: string;
}

interface ReportSection {
  id: string;
  section_type: string;
  title: string;
  content_md: string;
  section_confidence: number;
}

export default function VeritasPage() {
  const [tab, setTab] = useState<"mission" | "evidence" | "report">("mission");
  const [runs, setRuns] = useState<Run[]>([]);
  const [activeRun, setActiveRun] = useState<Run | null>(null);
  const [topic, setTopic] = useState("Does intermittent fasting improve longevity?");
  const [depth, setDepth] = useState<"quick" | "standard" | "deep">("standard");
  const [events, setEvents] = useState<Array<{ agent_name: string; event_type: string; payload: any }>>([]);
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [sections, setSections] = useState<ReportSection[]>([]);
  const [isLaunching, setIsLaunching] = useState(false);

  const loadRuns = async () => {
    try {
      const res = await fetch(`${API_URL}/api/runs`);
      if (res.ok) {
        const data: Run[] = await res.json();
        setRuns(data);
        if (!activeRun && data.length > 0) setActiveRun(data[0]);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadRuns();
  }, []);

  useEffect(() => {
    if (!activeRun) return;
    const fetchDetails = async () => {
      try {
        const [gRes, cRes, rRes, eRes] = await Promise.all([
          fetch(`${API_URL}/api/runs/${activeRun.id}/graph`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/conflicts`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/report`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/events/history`),
        ]);
        if (gRes.ok) {
          const g = await gRes.json();
          setNodes(
            g.nodes.map((n: any) => {
              const isSource = n.type === "source";
              const status = n.data.status;
              const border = isSource
                ? "1px solid rgba(56, 189, 248, 0.5)"
                : status === "verified"
                ? "1px solid rgba(16, 185, 129, 0.7)"
                : status === "disputed"
                ? "1px solid rgba(244, 63, 94, 0.7)"
                : "1px solid rgba(245, 158, 11, 0.7)";
              const bg = isSource
                ? "rgba(15, 23, 42, 0.9)"
                : status === "verified"
                ? "rgba(6, 78, 59, 0.85)"
                : status === "disputed"
                ? "rgba(136, 19, 55, 0.85)"
                : "rgba(120, 53, 15, 0.85)";
              return {
                id: n.id,
                position: n.position,
                data: {
                  label: isSource
                    ? `${n.data.domain} (${n.data.credibility_score}/100)`
                    : n.data.text.slice(0, 72) + (n.data.text.length > 72 ? "..." : ""),
                  ...n.data,
                  nodeType: n.type,
                },
                style: {
                  background: bg,
                  color: "#f8fafc",
                  border,
                  borderRadius: "12px",
                  padding: "10px 12px",
                  fontSize: "12px",
                  width: 240,
                  boxShadow: "0 10px 25px -5px rgba(0, 0, 0, 0.5)",
                },
              };
            })
          );
          setEdges(
            g.edges.map((e: any) => ({
              ...e,
              animated: true,
              style: { stroke: e.label === "refutes" ? "#f43f5e" : "#14b8a6", strokeWidth: 1.5 },
            }))
          );
        }
        if (cRes.ok) setConflicts(await cRes.json());
        if (rRes.ok) setSections(await rRes.json());
        if (eRes.ok) setEvents(await eRes.json());
      } catch {
        // ignore
      }
    };
    fetchDetails();
  }, [activeRun]);

  const startRun = async () => {
    if (!topic.trim() || isLaunching) return;
    setIsLaunching(true);
    try {
      const res = await fetch(`${API_URL}/api/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, depth }),
      });
      if (res.ok) {
        const created: Run = await res.json();
        setActiveRun(created);
        setRuns((prev) => [created, ...prev]);
        setEvents([]);
        const es = new EventSource(`${API_URL}/api/runs/${created.id}/events`);
        es.onmessage = (ev) => {
          const parsed = JSON.parse(ev.data);
          setEvents((prev) => [...prev, parsed]);
        };
        es.addEventListener("run_completed", () => {
          es.close();
          loadRuns();
          setActiveRun((prev) => (prev ? { ...prev, status: "done" } : prev));
        });
      }
    } finally {
      setIsLaunching(false);
    }
  };

  const activeAgents = useMemo(() => new Set(events.map((e) => e.agent_name)), [events]);

  const claimStats = useMemo(() => {
    const counts = { verified: 0, partial: 0, disputed: 0, unverified: 0 };
    nodes
      .filter((n) => n.data?.nodeType === "claim")
      .forEach((n) => {
        const st = n.data.status as keyof typeof counts;
        if (st in counts) counts[st] += 1;
      });
    return [
      { name: "Verified", count: counts.verified, color: "#10b981" },
      { name: "Partial", count: counts.partial, color: "#f59e0b" },
      { name: "Disputed", count: counts.disputed, color: "#f43f5e" },
      { name: "Unverified", count: counts.unverified, color: "#64748b" },
    ];
  }, [nodes]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      {/* Top Bar */}
      <header className="border-b border-zinc-800 pb-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="w-5 h-5 text-teal-400" />
          <span className="text-base font-semibold tracking-tight text-white">AXIOM</span>
        </div>

        <nav className="flex items-center gap-1 bg-zinc-900 p-1 rounded-lg border border-zinc-800">
          {[
            { id: "mission", label: "Research", icon: Activity },
            { id: "evidence", label: "Graph", icon: Network },
            { id: "report", label: "Report", icon: FileText },
          ].map(({ id, label, icon: Icon }) => {
            const isActive = tab === id;
            return (
              <button
                key={id}
                onClick={() => setTab(id as any)}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-md text-xs font-medium transition-colors ${
                  isActive ? "bg-zinc-800 text-white" : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{label}</span>
              </button>
            );
          })}
        </nav>
      </header>

      <AnimatePresence mode="wait">
        {tab === "mission" && (
          <motion.div
            key="mission"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="grid grid-cols-1 lg:grid-cols-3 gap-6"
          >
            <div className="lg:col-span-2 space-y-6">
              {/* Launcher */}
              <div className="glass-panel p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-mono uppercase tracking-widest text-teal-400">
                    New Investigation
                  </h2>
                  <div className="flex gap-1.5 bg-slate-950/80 p-1 rounded-lg border border-white/[0.06]">
                    {(["quick", "standard", "deep"] as const).map((d) => (
                      <button
                        key={d}
                        onClick={() => setDepth(d)}
                        className={`px-2.5 py-1 rounded text-xs font-mono capitalize transition ${
                          depth === d ? "bg-teal-500 text-slate-950 font-semibold" : "text-slate-400 hover:text-slate-200"
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row gap-3">
                  <input
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    className="flex-1 bg-slate-950/90 border border-white/[0.1] rounded-xl px-4 py-3 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-teal-400 focus:ring-1 focus:ring-teal-400/30 transition"
                    placeholder="Enter a complex or controversial topic..."
                  />
                  <button
                    onClick={startRun}
                    disabled={isLaunching}
                    className="flex items-center justify-center gap-2 bg-teal-400 hover:bg-teal-300 disabled:opacity-50 text-slate-950 font-semibold px-6 py-3 rounded-xl text-sm shadow-lg shadow-teal-500/20 transition"
                  >
                    <Play className="w-4 h-4 fill-current" /> {isLaunching ? "Running..." : "Run"}
                  </button>
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  {SAMPLE_TOPICS.map((sample) => (
                    <button
                      key={sample}
                      onClick={() => setTopic(sample)}
                      className="text-xs text-slate-400 hover:text-teal-300 bg-slate-950/60 hover:bg-teal-500/10 border border-white/[0.06] rounded-full px-3 py-1 transition"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>

              {/* 9-Agent Pipeline Stepper */}
              <div className="glass-panel p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-mono uppercase tracking-wider text-slate-400">9-Agent Pipeline</h3>
                  <span className="text-xs font-mono text-teal-400">{activeRun?.status?.toUpperCase() || "IDLE"}</span>
                </div>
                <div className="grid grid-cols-3 sm:grid-cols-9 gap-2">
                  {PIPELINE_AGENTS.map((agent) => {
                    const active = activeAgents.has(agent) || activeRun?.status === "done";
                    return (
                      <div
                        key={agent}
                        className={`px-2 py-2 rounded-lg border text-center font-mono text-[10px] uppercase tracking-wider transition ${
                          active
                            ? "bg-teal-500/15 border-teal-500/40 text-teal-300"
                            : "bg-slate-950/50 border-white/[0.05] text-slate-500"
                        }`}
                      >
                        {agent}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Live Agent Timeline */}
              <div className="glass-panel p-5 space-y-3">
                <h3 className="text-sm font-semibold text-slate-200">Live Agent Event Stream</h3>
                <div className="space-y-2 max-h-72 overflow-y-auto font-mono text-xs pr-1">
                  {events.length === 0 ? (
                    <p className="text-slate-500 py-6 text-center">
                      Select a run or launch a new investigation to stream agent events.
                    </p>
                  ) : (
                    events.map((ev, i) => (
                      <div
                        key={i}
                        className="flex items-center justify-between gap-3 bg-slate-950/70 px-3 py-2.5 rounded-lg border border-white/[0.05]"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <span className="px-2 py-0.5 rounded bg-teal-500/15 text-teal-300 font-semibold shrink-0">
                            {ev.agent_name}
                          </span>
                          <span className="text-slate-300 truncate">{ev.event_type}</span>
                        </div>
                        <span className="text-slate-500 truncate max-w-xs">{JSON.stringify(ev.payload)}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>

            {/* Run History */}
            <div className="glass-panel p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-teal-400" /> Run History
                </h3>
                <span className="text-xs font-mono text-slate-500">{runs.length} runs</span>
              </div>
              <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
                {runs.map((r) => {
                  const selected = activeRun?.id === r.id;
                  const trustPct = r.trust_score !== null ? Math.round(r.trust_score * 100) : null;
                  return (
                    <button
                      key={r.id}
                      onClick={() => setActiveRun(r)}
                      className={`w-full text-left p-3.5 rounded-xl border transition ${
                        selected
                          ? "border-teal-400/50 bg-teal-500/10 shadow-lg shadow-teal-500/5"
                          : "border-white/[0.06] bg-slate-950/50 hover:border-white/[0.15]"
                      }`}
                    >
                      <div className="text-sm font-medium text-slate-100 line-clamp-2">{r.topic}</div>
                      <div className="flex items-center justify-between text-xs font-mono mt-2.5">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] uppercase ${
                            r.status === "done"
                              ? "bg-emerald-500/15 text-emerald-300"
                              : "bg-amber-500/15 text-amber-300"
                          }`}
                        >
                          {r.status}
                        </span>
                        <span className="text-slate-400">
                          Trust: <strong className="text-teal-300">{trustPct !== null ? `${trustPct}%` : "—"}</strong>
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </motion.div>
        )}

        {tab === "evidence" && (
          <motion.div
            key="evidence"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="grid grid-cols-1 lg:grid-cols-3 gap-6 h-[640px]"
          >
            <div className="lg:col-span-2 glass-panel overflow-hidden relative">
              <div className="absolute top-3 left-3 z-10 flex gap-2 bg-slate-950/80 backdrop-blur px-3 py-1.5 rounded-lg border border-white/[0.08] text-[11px] font-mono">
                <span className="flex items-center gap-1.5 text-emerald-400">● Verified</span>
                <span className="flex items-center gap-1.5 text-amber-400">● Partial</span>
                <span className="flex items-center gap-1.5 text-rose-400">● Disputed</span>
                <span className="flex items-center gap-1.5 text-sky-400">● Source</span>
              </div>
              <ReactFlow
                nodes={nodes}
                edges={edges}
                onNodeClick={(_, node) => setSelectedNode(node)}
                fitView
              >
                <Background color="#1e293b" gap={20} />
                <Controls />
                <MiniMap style={{ background: "#0f172a" }} nodeColor="#14b8a6" />
              </ReactFlow>
            </div>

            <div className="glass-panel p-5 space-y-4 overflow-y-auto">
              <h3 className="text-xs font-mono uppercase tracking-widest text-teal-400">Node Inspector</h3>
              {selectedNode ? (
                <div className="space-y-4">
                  <div className="glass-card p-4 space-y-2">
                    <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-teal-500/15 text-teal-300">
                      {String(selectedNode.data.nodeType)}
                    </span>
                    <p className="text-sm font-medium text-white">
                      {String(selectedNode.data.text || selectedNode.data.title || selectedNode.data.label)}
                    </p>
                    {selectedNode.data.url && (
                      <a
                        href={String(selectedNode.data.url)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs text-teal-400 hover:underline font-mono"
                      >
                        {String(selectedNode.data.domain)} <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                  <pre className="text-xs font-mono text-slate-300 bg-slate-950/80 p-3.5 rounded-xl border border-white/[0.06] whitespace-pre-wrap">
                    {JSON.stringify(selectedNode.data, null, 2)}
                  </pre>
                </div>
              ) : (
                <p className="text-sm text-slate-500 py-10 text-center">
                  Click any claim or source node on the graph to inspect quotes, origin groups, and credibility scores.
                </p>
              )}
            </div>
          </motion.div>
        )}

        {tab === "report" && (
          <motion.div
            key="report"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="space-y-6"
          >
            <div className="glass-panel p-5 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <CheckCircle2 className="w-6 h-6 text-teal-400" />
                <div>
                  <h2 className="font-semibold text-white">{activeRun?.topic || "No run selected"}</h2>
                  <p className="text-xs font-mono text-slate-400">
                    Every sentence traced to verified Evidence Graph nodes
                  </p>
                </div>
                {activeRun?.trust_score !== null && activeRun?.trust_score !== undefined && (
                  <span className="ml-2 px-3 py-1 rounded-full text-xs font-mono bg-teal-500/20 text-teal-300 border border-teal-500/30">
                    Trust Score: {Math.round(activeRun.trust_score * 100)}%
                  </span>
                )}
              </div>
              {activeRun && (
                <div className="flex gap-2">
                  {["md", "json", "pdf"].map((fmt) => (
                    <a
                      key={fmt}
                      href={`${API_URL}/api/runs/${activeRun.id}/export/${fmt}`}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-white/[0.08] text-xs font-mono text-slate-200 transition"
                    >
                      <Download className="w-3.5 h-3.5 text-teal-400" /> {fmt.toUpperCase()}
                    </a>
                  ))}
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 space-y-4">
                {sections.map((sec) => (
                  <div key={sec.id} className="glass-panel p-6 space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-lg font-semibold text-white">{sec.title || sec.section_type}</h3>
                      <span className="px-2.5 py-1 rounded-lg bg-teal-500/10 border border-teal-500/20 text-xs font-mono text-teal-300">
                        Confidence: {Math.round(sec.section_confidence * 100)}%
                      </span>
                    </div>
                    <p className="text-sm text-slate-300 leading-relaxed">{sec.content_md}</p>
                  </div>
                ))}
              </div>

              <div className="space-y-4">
                <div className="glass-panel p-5 space-y-3">
                  <h3 className="text-xs font-mono uppercase tracking-wider text-slate-400">Claim Verification Breakdown</h3>
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={claimStats}>
                        <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                        <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0f172a",
                            border: "1px solid rgba(255,255,255,0.1)",
                            borderRadius: "8px",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                          {claimStats.map((entry, idx) => (
                            <Cell key={idx} fill={entry.color} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <h3 className="text-xs font-mono uppercase tracking-wider text-amber-400 flex items-center gap-2 pt-2">
                  <AlertTriangle className="w-4 h-4" /> Conflicts & Disputed Claims
                </h3>
                {conflicts.map((cf) => (
                  <div key={cf.id} className="glass-panel p-4 border-amber-500/30 space-y-2">
                    <div className="flex justify-between text-xs font-mono">
                      <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 uppercase">{cf.cause}</span>
                      <span className="text-slate-400">severity: {cf.severity}</span>
                    </div>
                    <p className="text-sm text-slate-300 leading-relaxed">{cf.explanation}</p>
                  </div>
                ))}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
