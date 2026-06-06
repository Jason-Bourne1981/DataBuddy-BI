"use client";
// Excel upload page — Sprint 2 Task 2.6
//
// Flow:
//   1) user drops .xlsx file
//   2) POST /api/contracts/upload (multipart)  →  Contract{status:DRAFT}
//   3) POST /api/contracts/{id}/parse          →  Contract{status:REVIEW}
//   4) redirect to /review/{id}   (review page is Sprint 3 work)
//
// v0.1: minimal form. Design polish (drag-zone visuals, progress bar)
// is in the prototype at .superpowers/prototype/index.html.

import { useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

type Contract = {
  id: string;
  version: number;
  status: string;
  industry: string;
  payload: { source_file?: string; original_filename?: string; cards?: unknown[] };
};

type Phase = "idle" | "uploading" | "parsing" | "done" | "error";

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [industry, setIndustry] = useState("telecom");
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [contract, setContract] = useState<Contract | null>(null);

  async function onDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0];
    if (f) setFile(f);
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError(null);
    setContract(null);

    // 1) upload
    setPhase("uploading");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("industry", industry);
    const upRes = await fetch(`${API_BASE}/api/contracts/upload`, {
      method: "POST",
      body: fd,
    });
    if (!upRes.ok) {
      setError(`upload failed: ${upRes.status} ${(await upRes.text()).slice(0, 200)}`);
      setPhase("error");
      return;
    }
    const created: Contract = await upRes.json();

    // 2) parse
    setPhase("parsing");
    const parseRes = await fetch(`${API_BASE}/api/contracts/${created.id}/parse`, {
      method: "POST",
    });
    if (!parseRes.ok) {
      setError(`parse failed: ${parseRes.status} ${(await parseRes.text()).slice(0, 200)}`);
      setPhase("error");
      return;
    }
    const parsed: Contract = await parseRes.json();
    setContract(parsed);
    setPhase("done");

    // 3) redirect to review page (Sprint 3 will build it)
    // For now, show the result inline.
    setTimeout(() => {
      window.location.href = `/review/${parsed.id}`;
    }, 1500);
  }

  return (
    <main style={{ maxWidth: 720, margin: "0 auto", padding: 32, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 28, margin: 0 }}>上传 Excel 模板</h1>
      <p style={{ color: "#5C5C5C" }}>
        拖入 .xlsx → 系统解析 → 进入契约审阅
      </p>

      <form onSubmit={onSubmit} style={{ display: "grid", gap: 16, marginTop: 24 }}>
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={onDrop}
          style={{
            border: "2px dashed #1A1A1A",
            padding: 48,
            textAlign: "center",
            background: file ? "#E5F2FC" : "#FAFAF7",
            cursor: "pointer",
          }}
        >
          <input
            type="file"
            accept=".xlsx,.xlsm"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            style={{ display: "none" }}
            id="file-input"
          />
          <label htmlFor="file-input" style={{ cursor: "pointer" }}>
            {file ? (
              <span><b>{file.name}</b> · {(file.size / 1024).toFixed(1)} KB</span>
            ) : (
              <span>拖入文件 / 点击选择 (.xlsx / .xlsm · ≤ 50MB)</span>
            )}
          </label>
        </div>

        <label>
          行业
          <input
            value={industry}
            onChange={(e) => setIndustry(e.target.value)}
            style={{ width: "100%", padding: 8, marginTop: 4 }}
          />
        </label>

        <button
          type="submit"
          disabled={!file || phase === "uploading" || phase === "parsing"}
          style={{ padding: "10px 16px", background: "#0A0A0A", color: "#fff", border: 0, fontSize: 14 }}
        >
          {phase === "uploading" ? "上传中…" :
           phase === "parsing" ? "解析中…" :
           "→ 上传 + 解析"}
        </button>
      </form>

      {error && (
        <pre style={{ marginTop: 16, padding: 12, background: "#FBE9E9", color: "#B91C1C", border: "1px solid #B91C1C", whiteSpace: "pre-wrap" }}>
          ✗ {error}
        </pre>
      )}

      {contract && (
        <section style={{ marginTop: 16, padding: 16, border: "1px solid #1A1A1A" }}>
          <div style={{ fontFamily: "monospace", fontSize: 11, padding: "2px 6px", background: "#E4F2E8", color: "#15803D", display: "inline-block" }}>
            {contract.status}
          </div>
          <p style={{ marginTop: 8, fontSize: 13 }}>
            contract id: <code>{contract.id}</code>
            <br />
            cards extracted: <b>{contract.payload.cards?.length ?? 0}</b>
            <br />
            redirecting to /review/{contract.id}…
          </p>
        </section>
      )}
    </main>
  );
}
