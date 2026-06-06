"use client";
// Result page — Sprint 4 Task 4.5
//
// /result/[contractId]
//   - fetch contract
//   - show status (EXECUTED), last execution timestamp, hashes
//   - 2 download buttons: .xlsx / .pdf
//   - lineage JSON viewer (tables_used / columns_used / data_hash / row_count)
//   - "再来一次" → POST /execute (appends another ExecutionRecord)

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

type Contract = {
  id: string;
  status: "DRAFT" | "REVIEW" | "REVISED" | "LOCKED" | "EXECUTED";
  version: number;
  industry: string;
  payload: {
    cards: unknown[];
    executions: Array<{
      exec_id: string;
      by_user: string;
      at: string;
      sql: string;
      row_count: number;
      exec_ms: number;
      data_hash: string;
      download_paths: string[];
    }>;
  };
  locked_at: string | null;
  locked_signature: string | null;
};

export default function ResultPage() {
  const params = useParams<{ contractId: string }>();
  const cid = params?.contractId;
  const [contract, setContract] = useState<Contract | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    if (!cid) return;
    const r = await fetch(`${API_BASE}/api/contracts/${cid}`);
    if (!r.ok) {
      setErr(`load failed: ${r.status}`);
      return;
    }
    setContract(await r.json());
  }

  useEffect(() => { load(); }, [cid]);

  async function execute() {
    if (!cid) return;
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch(`${API_BASE}/api/contracts/${cid}/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ time_window: { start: "2026-05-01", end: "2026-05-31", granularity: "month" } }),
      });
      if (!r.ok) {
        setErr(`execute failed: ${r.status} ${(await r.text()).slice(0, 200)}`);
        return;
      }
      await load();
    } finally {
      setBusy(false);
    }
  }

  function download(fmt: "xlsx" | "pdf") {
    if (!cid) return;
    // open in new tab; backend serves with Content-Disposition: attachment
    window.open(`${API_BASE}/api/contracts/${cid}/download?fmt=${fmt}`, "_blank");
  }

  if (err && !contract) {
    return (
      <main style={{ padding: 32, fontFamily: "Inter, system-ui, sans-serif" }}>
        <pre style={{ background: "#FBE9E9", color: "#B91C1C", padding: 12 }}>✗ {err}</pre>
      </main>
    );
  }
  if (!contract) {
    return <main style={{ padding: 32, fontFamily: "Inter, system-ui, sans-serif" }}>loading…</main>;
  }

  const latest = contract.payload.executions[contract.payload.executions.length - 1];

  return (
    <main style={{ maxWidth: 1100, margin: "0 auto", padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 16 }}>
        <h1 style={{ fontSize: 24, margin: 0 }}>结果与下载</h1>
        <span style={{ fontFamily: "monospace", fontSize: 11, padding: "2px 8px", background: "#E0F2F1", color: "#0E7490" }}>
          {contract.status}
        </span>
        <span style={{ fontFamily: "monospace", fontSize: 11, color: "#5C5C5C" }}>
          v{contract.version} · {contract.id.slice(0, 8)}
        </span>
      </div>

      {err && <pre style={{ background: "#FBE9E9", color: "#B91C1C", padding: 12, marginBottom: 12 }}>✗ {err}</pre>}

      {/* Downloads */}
      <section style={{ display: "grid", gridTemplateColumns: "1fr 1fr", border: "1px solid #0A0A0A", marginBottom: 24 }}>
        <button onClick={() => download("xlsx")} disabled={!latest}
                style={{ padding: 16, background: "transparent", color: "inherit", border: 0, borderRight: "1px solid #0A0A0A", textAlign: "left", fontSize: 14, cursor: latest ? "pointer" : "not-allowed" }}>
          <div style={{ fontFamily: "monospace", fontSize: 9, letterSpacing: "0.16em", color: "#5C5C5C" }}>XLSX</div>
          <div style={{ fontWeight: 600, marginTop: 4 }}>回填原 Excel</div>
          <div style={{ fontFamily: "monospace", fontSize: 11, color: "#5C5C5C", marginTop: 4 }}>
            保留公式 / 合并 / 列宽
          </div>
        </button>
        <button onClick={() => download("pdf")} disabled={!latest}
                style={{ padding: 16, background: "transparent", color: "inherit", border: 0, textAlign: "left", fontSize: 14, cursor: latest ? "pointer" : "not-allowed" }}>
          <div style={{ fontFamily: "monospace", fontSize: 9, letterSpacing: "0.16em", color: "#5C5C5C" }}>PDF</div>
          <div style={{ fontWeight: 600, marginTop: 4 }}>分析报告</div>
          <div style={{ fontFamily: "monospace", fontSize: 11, color: "#5C5C5C", marginTop: 4 }}>
            KPI + 趋势 + Lineage + 摘要
          </div>
        </button>
      </section>

      {/* Lineage */}
      {latest && (
        <section style={{ background: "#FAFAF7", border: "1px solid #D9D7CE", fontFamily: "monospace", fontSize: 12, marginBottom: 24 }}>
          <div style={{ display: "flex", justifyContent: "space-between", padding: 12, borderBottom: "1px solid #D9D7CE", background: "#F4F3EE" }}>
            <span style={{ fontSize: 10, letterSpacing: "0.16em", color: "#5C5C5C", textTransform: "uppercase" }}>Lineage · 最新一次执行</span>
            <span style={{ fontSize: 10, color: "#15803D" }}>data_hash {latest.data_hash.slice(0, 16)}…</span>
          </div>
          <pre style={{ padding: 12, whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
{`exec_id     : ${latest.exec_id}
at          : ${latest.at}
by_user     : ${latest.by_user}
row_count   : ${latest.row_count}
exec_ms     : ${latest.exec_ms}
sql         : ${latest.sql.slice(0, 80)}${latest.sql.length > 80 ? "…" : ""}`}
          </pre>
        </section>
      )}

      <button onClick={execute} disabled={busy}
              style={{ padding: "10px 16px", background: "#0A0A0A", color: "#fff", border: 0, fontSize: 14 }}>
        {busy ? "执行中…" : "再来一次 (追加 ExecutionRecord)"}
      </button>
    </main>
  );
}
