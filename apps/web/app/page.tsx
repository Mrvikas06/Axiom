"use client";

import React, { useEffect, useMemo, useState } from "react";
import { ReactFlow, Background, Controls, MiniMap, Node, Edge } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { ArrowUpRight, Download, Play, Search } from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const PIPELINE_AGENTS = [
  { name: "planner", role: "Splits topic into sub-questions" },
  { name: "researcher", role: "Fetches & cleans web sources" },
  { name: "extractor", role: "Extracts atomic claims & quotes" },
  { name: "scorer", role: "Scores domain credibility 0–100" },
  { name: "verifier", role: "Enforces 2-independent-origin rule" },
  { name: "conflict", role: "Classifies contradiction causes" },
  { name: "critic", role: "Hunts gaps & weak sources" },
  { name: "writer", role: "Synthesizes from verified nodes" },
  { name: "auditor", role: "Strips any unverified quote" },
];

const SAMPLE_TOPICS = [
  { tag: "Health", title: "Does intermittent fasting improve longevity?" },
  { tag: "Nutrition", title: "Do seed oils cause chronic inflammation in humans?" },
  { tag: "Energy", title: "Is nuclear power safer per TWh than solar and wind?" },
  { tag: "Work", title: "Does remote work reduce or increase engineering productivity?" },
  { tag: "Biology", title: "Are microplastics crossing the human blood-brain barrier?" },
  { tag: "AI", title: "Do reasoning models reduce hallucination rates in clinical QA?" },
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

interface SourceItem {
  id: string;
  url: string;
  domain: string;
  title: string;
  source_type: string;
  credibility_score: number;
  origin_group_id: string;
}

interface EvidenceItem {
  id: string;
  quote: string;
  stance: string;
  audit_passed: boolean;
  source?: SourceItem;
}

interface ClaimItem {
  id: string;
  text: string;
  status: string;
  confidence: number;
  evidence_items: EvidenceItem[];
}

export default function AxiomPage() {
  const [tab, setTab] = useState<"home" | "mission" | "evidence" | "claims" | "report" | "settings">("home");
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
  const [claims, setClaims] = useState<ClaimItem[]>([]);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [claimFilter, setClaimFilter] = useState<string>("all");
  const [claimSearch, setClaimSearch] = useState<string>("");
  const [budgetTokens, setBudgetTokens] = useState<number>(120000);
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
        const [gRes, cRes, rRes, eRes, clRes, sRes] = await Promise.all([
          fetch(`${API_URL}/api/runs/${activeRun.id}/graph`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/conflicts`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/report`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/events/history`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/claims`),
          fetch(`${API_URL}/api/runs/${activeRun.id}/sources`),
        ]);
        if (gRes.ok) {
          const g = await gRes.json();
          setNodes(
            g.nodes.map((n: any) => {
              const isSource = n.type === "source";
              const status = n.data.status;
              const bg = isSource
                ? "#f5f5f5"
                : status === "verified"
                ? "#d2ff72"
                : status === "disputed"
                ? "#ffb4a2"
                : "#fdf6e9";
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
                  color: "#000000",
                  border: "1px solid #000000",
                  borderRadius: "8px",
                  padding: "10px 12px",
                  fontSize: "12px",
                  width: 240,
                },
              };
            })
          );
          setEdges(
            g.edges.map((e: any) => ({
              ...e,
              style: { stroke: "#000000", strokeWidth: 1.5 },
            }))
          );
        }
        if (cRes.ok) setConflicts(await cRes.json());
        if (rRes.ok) setSections(await rRes.json());
        if (eRes.ok) setEvents(await eRes.json());
        if (clRes.ok) setClaims(await clRes.json());
        if (sRes.ok) setSources(await sRes.json());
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
        body: JSON.stringify({ topic, depth, budget_tokens: budgetTokens }),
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
    claims.forEach((c) => {
      const st = c.status as keyof typeof counts;
      if (st in counts) counts[st] += 1;
    });
    return [
      { name: "Verified", count: counts.verified, color: "#000000" },
      { name: "Partial", count: counts.partial, color: "#525252" },
      { name: "Disputed", count: counts.disputed, color: "#ff2a85" },
      { name: "Unverified", count: counts.unverified, color: "#a3a3a3" },
    ];
  }, [claims]);

  const filteredClaims = useMemo(() => {
    return claims.filter((c) => {
      const matchesStatus = claimFilter === "all" || c.status === claimFilter;
      const matchesSearch = !claimSearch.trim() || c.text.toLowerCase().includes(claimSearch.toLowerCase());
      return matchesStatus && matchesSearch;
    });
  }, [claims, claimFilter, claimSearch]);

  return (
    <div className="min-h-screen bg-white text-black">
      {/* Sticky Top Nav (56px) */}
      <header className="sticky top-0 z-30 bg-white border-b border-[#e5e5e5]">
        <div className="max-w-[1280px] mx-auto px-6 lg:px-12 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <button onClick={() => setTab("home")} className="text-lg font-bold tracking-tight">
              AXIOM
            </button>
            <nav className="hidden lg:flex items-center gap-1">
              {[
                { id: "home", label: "Overview" },
                { id: "mission", label: "Research" },
                { id: "evidence", label: "Graph" },
                { id: "claims", label: "Claims" },
                { id: "report", label: "Report" },
                { id: "settings", label: "Settings" },
              ].map(({ id, label }) => (
                <button
                  key={id}
                  onClick={() => setTab(id as any)}
                  className={`px-3.5 py-1.5 rounded-[50px] text-sm font-medium transition ${
                    tab === id ? "bg-black text-white" : "bg-white text-black hover:bg-[#f5f5f5]"
                  }`}
                >
                  {label}
                </button>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => setTab("report")} className="btn-secondary hidden sm:inline-flex">
              View Demo
            </button>
            <button onClick={() => setTab("mission")} className="btn-primary">
              Start Research
            </button>
          </div>
        </div>
      </header>

      {/* Marquee Strip (36px) */}
      <div className="bg-black text-white h-9 flex items-center overflow-hidden">
        <div className="max-w-[1280px] mx-auto px-6 lg:px-12 w-full flex items-center justify-between text-xs font-mono uppercase tracking-[0.08em]">
          <span>9-Agent Verification</span>
          <span className="hidden sm:inline">2-Origin Rule Enforced</span>
          <span>No Evidence, No Sentence</span>
        </div>
      </div>

      {/* LANDING PAGE */}
      {tab === "home" && (
        <main className="max-w-[1280px] mx-auto px-6 lg:px-12 py-16 space-y-24">
          <section className="space-y-8 max-w-5xl pt-6">
            <p className="eyebrow text-[11px] tracking-[0.12em]">Claim-Centric Multi-Agent Research</p>
            <h1 className="text-5xl sm:text-[92px] font-light leading-[0.98] tracking-[-0.03em]">
              Research that proves every sentence.
            </h1>
            <p className="text-xl sm:text-[22px] font-light leading-[1.4] max-w-2xl">
              Most AI tools search and summarize. AXIOM builds a shared Evidence Graph—verifying claims across independent sources, surfacing conflicts, and auditing every quote.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <button onClick={() => setTab("mission")} className="btn-primary text-base px-7 py-3.5">
                Start investigating
              </button>
              <button onClick={() => setTab("claims")} className="btn-secondary text-base px-7 py-3.5">
                Browse claim ledger
              </button>
            </div>
          </section>

          {/* 4-Card Core Capabilities Grid */}
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { tag: "01 / PLAN", title: "Sub-Question Split", desc: "Breaks complex topics into 4–6 falsifiable research angles." },
              { tag: "02 / VERIFY", title: "2-Origin Rule", desc: "Requires >=2 independent sources before marking a claim Verified." },
              { tag: "03 / COMPARE", title: "Conflict Classifier", desc: "Labels why studies disagree: methodology, data, date, or definition." },
              { tag: "04 / AUDIT", title: "Quote Verification", desc: "Re-checks every cited quote against source text and strips failures." },
            ].map((card) => (
              <div key={card.tag} className="border border-[#e5e5e5] rounded-[24px] p-6 space-y-3 bg-white">
                <p className="eyebrow">{card.tag}</p>
                <h3 className="text-xl font-semibold tracking-tight">{card.title}</h3>
                <p className="text-sm leading-relaxed">{card.desc}</p>
              </div>
            ))}
          </section>

          {/* Lime Color-Block Section */}
          <section className="block-lime space-y-8">
            <div className="space-y-4 max-w-3xl">
              <p className="eyebrow">Multi-Agent Pipeline</p>
              <h2 className="text-3xl sm:text-[48px] font-light leading-[1.1] tracking-[-0.02em]">
                Nine specialized agents. One shared source of truth.
              </h2>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              {PIPELINE_AGENTS.map((a, idx) => (
                <div key={a.name} className="bg-white rounded-[16px] p-5 border border-black/10 space-y-1.5">
                  <p className="eyebrow">0{idx + 1} / {a.name}</p>
                  <p className="text-sm font-medium">{a.role}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Navy Color-Block Section */}
          <section className="block-navy space-y-8">
            <div className="space-y-4 max-w-3xl">
              <p className="eyebrow">Explicit Conflict Detection</p>
              <h2 className="text-3xl sm:text-[48px] font-light leading-[1.1] tracking-[-0.02em]">
                Contradictions surfaced side-by-side, never smoothed over.
              </h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[
                { cause: "Methodology", desc: "Randomized controlled trials vs. self-reported observational cohorts." },
                { cause: "Data & Cohort", desc: "Animal model lifespan extension vs. human metabolic biomarker parity." },
                { cause: "Definition", desc: "Mouse autophagy timelines (16–24h) vs. human fasting kinetics." },
              ].map((item) => (
                <div key={item.cause} className="bg-white/10 rounded-[16px] p-6 space-y-2">
                  <p className="eyebrow">{item.cause}</p>
                  <p className="text-sm leading-relaxed">{item.desc}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Coral Color-Block Section */}
          <section className="bg-[#ffb4a2] text-black rounded-[24px] p-8 sm:p-12 space-y-6">
            <p className="eyebrow">Citation Auditor</p>
            <h2 className="text-3xl sm:text-[48px] font-light leading-[1.1] tracking-[-0.02em] max-w-3xl">
              No evidence, no sentence.
            </h2>
            <p className="text-lg font-light max-w-2xl leading-[1.45]">
              Every sentence in the final report maps to a verified Claim ID and Evidence ID. Unsupported or hallucinated claims are stripped automatically before export.
            </p>
          </section>

          {/* 6-Card Topic Explore Grid */}
          <section className="space-y-8">
            <div className="space-y-2">
              <p className="eyebrow">Explore</p>
              <h2 className="text-3xl font-light tracking-tight">Try a controversial topic</h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {SAMPLE_TOPICS.map((sample) => (
                <button
                  key={sample.title}
                  onClick={() => {
                    setTopic(sample.title);
                    setTab("mission");
                  }}
                  className="bg-[#f5f5f5] hover:bg-[#ebebeb] text-left p-6 rounded-[8px] space-y-3 transition"
                >
                  <p className="eyebrow">{sample.tag}</p>
                  <p className="text-lg font-medium leading-snug">{sample.title}</p>
                </button>
              ))}
            </div>
          </section>

          <footer className="border-t border-[#e5e5e5] pt-16 pb-8 flex flex-wrap items-center justify-between gap-6">
            <span className="text-2xl font-bold tracking-tight">AXIOM</span>
            <div className="flex flex-wrap gap-6 font-mono text-xs uppercase">
              <button onClick={() => setTab("mission")}>Research</button>
              <button onClick={() => setTab("evidence")}>Graph</button>
              <button onClick={() => setTab("claims")}>Claims</button>
              <button onClick={() => setTab("report")}>Report</button>
              <button onClick={() => setTab("settings")}>Settings</button>
            </div>
          </footer>
        </main>
      )}

      {/* WORKSPACE TABS */}
      {tab !== "home" && (
        <main className="max-w-[1280px] mx-auto px-6 lg:px-12 py-16 space-y-24">
          {tab === "mission" && (
            <>
              <section className="space-y-8 max-w-4xl">
                <p className="eyebrow">New Investigation</p>
                <h1 className="text-5xl sm:text-[64px] font-light leading-[1.05] tracking-[-0.02em]">
                  Launch a multi-agent research run.
                </h1>

                <div className="flex flex-col sm:flex-row gap-3 pt-2">
                  <input
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    className="flex-1 bg-white border border-[#e5e5e5] rounded-[8px] px-4 py-3 text-base focus:outline-none focus:border-black"
                    placeholder="Enter a topic to investigate..."
                  />
                  <div className="flex items-center gap-2">
                    {(["quick", "standard", "deep"] as const).map((d) => (
                      <button
                        key={d}
                        onClick={() => setDepth(d)}
                        className={`px-4 py-3 rounded-[50px] text-xs font-mono uppercase transition ${
                          depth === d ? "bg-black text-white" : "bg-[#f5f5f5] text-black"
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                    <button onClick={startRun} disabled={isLaunching} className="btn-primary py-3 px-6">
                      <Play className="w-3.5 h-3.5 fill-current" /> {isLaunching ? "Running" : "Run"}
                    </button>
                  </div>
                </div>
              </section>

              <section className="block-lime space-y-8">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="eyebrow">Pipeline</p>
                    <h2 className="text-2xl font-medium tracking-tight mt-1">
                      Live agent execution &amp; event ledger
                    </h2>
                  </div>
                  <span className="px-3 py-1 rounded-[50px] bg-black text-white font-mono text-xs uppercase">
                    {activeRun?.status || "IDLE"}
                  </span>
                </div>

                <div className="grid grid-cols-3 sm:grid-cols-9 gap-2">
                  {PIPELINE_AGENTS.map((agent) => {
                    const active = activeAgents.has(agent.name) || activeRun?.status === "done";
                    return (
                      <div
                        key={agent.name}
                        className={`px-2 py-2.5 rounded-[8px] text-center font-mono text-[11px] uppercase border ${
                          active ? "bg-black text-white border-black" : "bg-white/60 text-black border-black/20"
                        }`}
                      >
                        {agent.name}
                      </div>
                    );
                  })}
                </div>

                <div className="bg-white rounded-[16px] p-5 border border-black/10 space-y-2 max-h-72 overflow-y-auto font-mono text-xs">
                  {events.length === 0 ? (
                    <p className="py-6 text-center">Select a run or launch an investigation to stream events.</p>
                  ) : (
                    events.map((ev, i) => (
                      <div key={i} className="flex items-center justify-between gap-4 py-2 border-b border-[#efefef] last:border-0">
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="px-2 py-0.5 rounded bg-black text-white uppercase shrink-0">
                            {ev.agent_name}
                          </span>
                          <span className="truncate">{ev.event_type}</span>
                        </div>
                        <span className="truncate max-w-xs">{JSON.stringify(ev.payload)}</span>
                      </div>
                    ))
                  )}
                </div>
              </section>

              <section className="block-cream space-y-6">
                <div>
                  <p className="eyebrow">Archive</p>
                  <h2 className="text-2xl font-medium tracking-tight mt-1">Recent investigations</h2>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {runs.map((r) => {
                    const selected = activeRun?.id === r.id;
                    const trustPct = r.trust_score !== null ? Math.round(r.trust_score * 100) : null;
                    return (
                      <button
                        key={r.id}
                        onClick={() => setActiveRun(r)}
                        className={`text-left p-6 rounded-[16px] border transition ${
                          selected ? "bg-black text-white border-black" : "bg-white text-black border-[#e5e5e5]"
                        }`}
                      >
                        <div className="text-base font-medium line-clamp-2">{r.topic}</div>
                        <div className="flex items-center justify-between font-mono text-xs uppercase mt-4">
                          <span>{r.status}</span>
                          <span>Trust: {trustPct !== null ? `${trustPct}%` : "—"}</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </section>
            </>
          )}

          {tab === "evidence" && (
            <section className="block-lilac space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="eyebrow">Evidence Graph</p>
                  <h2 className="text-3xl font-light tracking-tight mt-1">{activeRun?.topic}</h2>
                </div>
                <div className="flex gap-3 font-mono text-xs uppercase">
                  <span className="px-3 py-1 rounded-[50px] bg-[#d2ff72] border border-black">Verified</span>
                  <span className="px-3 py-1 rounded-[50px] bg-[#fdf6e9] border border-black">Partial</span>
                  <span className="px-3 py-1 rounded-[50px] bg-[#ffb4a2] border border-black">Disputed</span>
                  <span className="px-3 py-1 rounded-[50px] bg-[#f5f5f5] border border-black">Source</span>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 h-[600px] w-full bg-white rounded-[16px] border border-black overflow-hidden relative">
                  {nodes.length === 0 ? (
                    <div className="h-full flex flex-col items-center justify-center p-8 text-center space-y-3">
                      <p className="eyebrow">No Graph Data</p>
                      <p className="text-sm max-w-sm">
                        Select a completed run in the Research tab or launch a new investigation to populate the Evidence Graph.
                      </p>
                    </div>
                  ) : (
                    <ReactFlow nodes={nodes} edges={edges} onNodeClick={(_, node) => setSelectedNode(node)} fitView>
                      <Background color="#e5e5e5" gap={20} />
                      <Controls />
                      <MiniMap nodeColor="#000000" maskColor="rgba(255,255,255,0.7)" />
                    </ReactFlow>
                  )}
                </div>

                <div className="h-[600px] bg-white rounded-[16px] border border-black p-6 overflow-y-auto space-y-4">
                  <p className="eyebrow">Node Inspector</p>
                  {selectedNode ? (
                    <div className="space-y-4">
                      <p className="text-base font-medium">
                        {String(selectedNode.data.text || selectedNode.data.title || selectedNode.data.label)}
                      </p>
                      {selectedNode.data.url && (
                        <a
                          href={String(selectedNode.data.url)}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-mono text-xs underline"
                        >
                          {String(selectedNode.data.domain)} <ArrowUpRight className="w-3.5 h-3.5" />
                        </a>
                      )}
                      <pre className="text-xs font-mono bg-[#f5f5f5] p-4 rounded-[8px] whitespace-pre-wrap">
                        {JSON.stringify(selectedNode.data, null, 2)}
                      </pre>
                    </div>
                  ) : (
                    <p className="text-sm">Click any claim or source node to inspect quotes and credibility.</p>
                  )}
                </div>
              </div>
            </section>
          )}

          {tab === "claims" && (
            <section className="space-y-8">
              <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#e5e5e5] pb-6">
                <div>
                  <p className="eyebrow">Evidence Ledger</p>
                  <h1 className="text-4xl font-light tracking-tight mt-1">
                    Claims &amp; Supporting Quotes ({filteredClaims.length})
                  </h1>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <div className="relative">
                    <Search className="w-4 h-4 absolute left-3 top-3" />
                    <input
                      value={claimSearch}
                      onChange={(e) => setClaimSearch(e.target.value)}
                      placeholder="Search claims..."
                      className="pl-9 pr-4 py-2 border border-[#e5e5e5] rounded-[8px] text-sm focus:outline-none focus:border-black"
                    />
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {["all", "verified", "partial", "disputed", "unverified"].map((st) => (
                      <button
                        key={st}
                        onClick={() => setClaimFilter(st)}
                        className={`px-3.5 py-2 rounded-[50px] font-mono text-xs uppercase transition ${
                          claimFilter === st ? "bg-black text-white" : "bg-[#f5f5f5] text-black"
                        }`}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {filteredClaims.map((c) => (
                  <div key={c.id} className="border border-[#e5e5e5] rounded-[16px] p-6 space-y-3 bg-white">
                    <div className="flex items-center justify-between font-mono text-xs uppercase">
                      <span
                        className={`px-2.5 py-0.5 rounded-[50px] ${
                          c.status === "verified"
                            ? "bg-[#d2ff72]"
                            : c.status === "disputed"
                            ? "bg-[#ffb4a2]"
                            : "bg-[#fdf6e9]"
                        }`}
                      >
                        {c.status}
                      </span>
                      <span>Confidence {Math.round(c.confidence * 100)}%</span>
                    </div>
                    <p className="text-base font-medium leading-snug">{c.text}</p>
                    {c.evidence_items?.map((ev) => (
                      <div key={ev.id} className="bg-[#f5f5f5] rounded-[8px] p-3 text-xs space-y-1">
                        <p className="italic">&ldquo;{ev.quote}&rdquo;</p>
                        {ev.source && (
                          <div className="flex items-center justify-between font-mono text-[11px]">
                            <span>{ev.source.domain} ({ev.source.credibility_score}/100)</span>
                            <a href={ev.source.url} target="_blank" rel="noreferrer" className="underline">
                              Source
                            </a>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </section>
          )}

          {tab === "report" && (
            <div className="space-y-16">
              <section className="flex flex-wrap items-end justify-between gap-6 border-b border-[#e5e5e5] pb-8">
                <div className="space-y-2 max-w-3xl">
                  <p className="eyebrow">Final Report</p>
                  <h1 className="text-4xl sm:text-5xl font-light tracking-tight">{activeRun?.topic}</h1>
                </div>
                {activeRun && (
                  <div className="flex flex-wrap items-center gap-2">
                    {activeRun.trust_score !== null && (
                      <span className="px-4 py-2 rounded-[50px] bg-[#d2ff72] font-mono text-xs uppercase font-medium">
                        Trust {Math.round(activeRun.trust_score * 100)}%
                      </span>
                    )}
                    {["md", "json", "pdf"].map((fmt) => (
                      <a
                        key={fmt}
                        href={`${API_URL}/api/runs/${activeRun.id}/export/${fmt}`}
                        target="_blank"
                        rel="noreferrer"
                        className="btn-secondary text-xs py-2 px-4"
                      >
                        <Download className="w-3.5 h-3.5" /> {fmt.toUpperCase()}
                      </a>
                    ))}
                  </div>
                )}
              </section>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
                <div className="lg:col-span-2 space-y-10">
                  {sections.map((sec) => (
                    <article key={sec.id} className="space-y-3 border-b border-[#efefef] pb-8">
                      <div className="flex items-center justify-between">
                        <h2 className="text-2xl font-medium tracking-tight">{sec.title || sec.section_type}</h2>
                        <span className="font-mono text-xs uppercase">
                          Confidence {Math.round(sec.section_confidence * 100)}%
                        </span>
                      </div>
                      <p className="text-lg font-light leading-relaxed">{sec.content_md}</p>
                    </article>
                  ))}
                </div>

                <div className="space-y-6">
                  <div className="border border-[#e5e5e5] rounded-[24px] p-6 space-y-4">
                    <p className="eyebrow">Claim Breakdown</p>
                    <div className="h-44">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={claimStats}>
                          <XAxis dataKey="name" stroke="#000000" fontSize={11} />
                          <YAxis stroke="#000000" fontSize={11} allowDecimals={false} />
                          <Tooltip />
                          <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                            {claimStats.map((entry, idx) => (
                              <Cell key={idx} fill={entry.color} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>

              <section className="block-cream space-y-6">
                <div>
                  <p className="eyebrow">Sources</p>
                  <h2 className="text-2xl font-medium tracking-tight mt-1">
                    Source Reliability Appendix ({sources.length})
                  </h2>
                </div>
                <div className="bg-white rounded-[16px] border border-[#e5e5e5] overflow-hidden">
                  <div className="grid grid-cols-12 gap-2 px-4 py-3 border-b border-[#e5e5e5] font-mono text-xs uppercase">
                    <span className="col-span-5">Source</span>
                    <span className="col-span-3">Domain</span>
                    <span className="col-span-2">Type</span>
                    <span className="col-span-2 text-right">Score</span>
                  </div>
                  {sources.map((s) => (
                    <div key={s.id} className="grid grid-cols-12 gap-2 px-4 py-3 border-b border-[#efefef] last:border-0 text-sm items-center">
                      <a href={s.url} target="_blank" rel="noreferrer" className="col-span-5 font-medium underline truncate">
                        {s.title}
                      </a>
                      <span className="col-span-3 font-mono text-xs truncate">{s.domain}</span>
                      <span className="col-span-2 font-mono text-xs uppercase">{s.source_type}</span>
                      <span className="col-span-2 font-mono text-xs text-right font-semibold">{s.credibility_score}/100</span>
                    </div>
                  ))}
                </div>
              </section>

              <section className="block-navy space-y-6">
                <div>
                  <p className="eyebrow">Disputed Claims</p>
                  <h2 className="text-3xl font-light tracking-tight mt-1">Detected Conflicts</h2>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {conflicts.map((cf) => (
                    <div key={cf.id} className="bg-white/10 rounded-[16px] p-6 space-y-3">
                      <div className="flex justify-between font-mono text-xs uppercase">
                        <span>{cf.cause}</span>
                        <span>{cf.severity}</span>
                      </div>
                      <p className="text-sm leading-relaxed">{cf.explanation}</p>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          )}

          {tab === "settings" && (
            <section className="space-y-12 max-w-3xl">
              <div className="space-y-2 border-b border-[#e5e5e5] pb-6">
                <p className="eyebrow">Configuration</p>
                <h1 className="text-4xl font-light tracking-tight">Research &amp; Budget Settings</h1>
              </div>

              <div className="border border-[#e5e5e5] rounded-[24px] p-8 space-y-6">
                <div className="space-y-2">
                  <label className="eyebrow block">Token Budget per Run</label>
                  <input
                    type="number"
                    value={budgetTokens}
                    onChange={(e) => setBudgetTokens(Number(e.target.value))}
                    className="w-full border border-[#e5e5e5] rounded-[8px] px-4 py-3 text-base"
                  />
                </div>
                <div className="space-y-2">
                  <label className="eyebrow block">Default Search Depth</label>
                  <div className="flex gap-2">
                    {(["quick", "standard", "deep"] as const).map((d) => (
                      <button
                        key={d}
                        onClick={() => setDepth(d)}
                        className={`px-5 py-2.5 rounded-[50px] font-mono text-xs uppercase ${
                          depth === d ? "bg-black text-white" : "bg-[#f5f5f5] text-black"
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </section>
          )}
        </main>
      )}
    </div>
  );
}
