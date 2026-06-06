"use client";
// Natural-language query page — Sprint 1 Task 1.10
// v0.1: minimal form + result. Full design in the prototype at
// .superpowers/prototype/nlq.html (industrial editorial style).

import { useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

interface NLQResponse {
  sql: string;
  metric: string;
  intent: string;
  lineage: {
    tables_used: string[];
    columns_used: Record<string, string[]>;
    aggregation: string;
  };
}

export default function NLQPage() {
  const [question, setQuestion] = useState("MAU");
  const [start, setStart] = useState("2026-05-01");
  const [end, setEnd] = useState("2026-05-31");
  const [result, setResult] = useState<NLQResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const r = await fetch(`${API_BASE}/api/nlq`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          time_window: { start, end, granularity: "month" },
        }),
      });
      if (!r.ok) {
        const detail = await r.json().catch(() => ({ detail: r.statusText }));
        throw new Error(detail.detail ?? r.statusText);
      }
      setResult(await r.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main style={{ maxWidth: 960, margin: "0 auto", padding: 32, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 28, margin: 0 }}>自然语言查询</h1>
      <p style={{ color: "#5C5C5C" }}>输入业务问句 → 看 SQL 预览 → 决定要不要执行。v0.1 仅支持已注册指标名(MAU / ARPU / 携号转网数 / DoU ...)。</p>

      <form onSubmit={submit} style={{ display: "grid", gap: 12, marginTop: 24, padding: 16, border: "1px solid #1A1A1A" }}>
        <label>
          指标名
          <input value={question} onChange={(e) => setQuestion(e.target.value)} style={{ width: "100%", padding: 8, fontSize: 16, marginTop: 4 }} />
        </label>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <label>起始 <input type="date" value={start} onChange={(e) => setStart(e.target.value)} style={{ width: "100%", padding: 8 }} /></label>
          <label>结束 <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} style={{ width: "100%", padding: 8 }} /></label>
        </div>
        <button type="submit" disabled={loading} style={{ padding: "10px 16px", background: "#0A0A0A", color: "#fff", border: 0, fontSize: 14 }}>
          {loading ? "生成中…" : "→ 生成 SQL"}
        </button>
      </form>

      {error && (
        <pre style={{ marginTop: 16, padding: 12, background: "#FBE9E9", color: "#B91C1C", border: "1px solid #B91C1C", whiteSpace: "pre-wrap" }}>
          ✗ {error}
        </pre>
      )}

      {result && (
        <section style={{ marginTop: 16, padding: 16, border: "1px solid #1A1A1A" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <span style={{ fontFamily: "monospace", fontSize: 11, padding: "2px 6px", background: "#E5F2FC", color: "#0086E1" }}>METRIC</span>
            <strong>{result.metric}</strong>
            <span style={{ marginLeft: "auto", fontFamily: "monospace", fontSize: 11, color: "#5C5C5C" }}>intent: {result.intent}</span>
          </div>
          <pre style={{ background: "#0A0A0A", color: "#fff", padding: 12, fontFamily: "IBM Plex Mono, monospace", fontSize: 13, overflow: "auto" }}>
            {result.sql}
          </pre>
          <details style={{ marginTop: 8 }}>
            <summary style={{ cursor: "pointer", fontFamily: "monospace", fontSize: 12 }}>Lineage</summary>
            <pre style={{ fontFamily: "IBM Plex Mono, monospace", fontSize: 11, marginTop: 8 }}>
              tables: {result.lineage.tables_used.join(", ")}
              {"\n"}aggregation: {result.lineage.aggregation}
            </pre>
          </details>
        </section>
      )}
    </main>
  );
}
