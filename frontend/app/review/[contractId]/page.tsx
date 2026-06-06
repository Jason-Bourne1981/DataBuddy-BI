"use client";
// Contract review page — Sprint 3 Task 3.9
//
// /review/[contractId]
//   - fetch contract
//   - render 4 card types (Metric / Dimension / Constraint / Task)
//   - PATCH inline edits
//   - "锁定契约 →" button (POST /lock with computed hash)
//   - status pill (DRAFT/REVIEW/REVISED/LOCKED/EXECUTED)

import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

type Card = {
  id: string;
  name?: string;
  caliber?: string;
  formula?: string;
  unit?: string;
  hierarchy?: string;
  dimension_type?: string;
  value_range?: string;
  filter?: string;
  granularity?: string;
  sample_limit?: number;
  task_type?: string;
  method?: string;
  output_format?: string;
  source_ref?: { sheet_name: string; cell_address: string; extraction_method: string };
};

type Contract = {
  id: string;
  version: number;
  status: "DRAFT" | "REVIEW" | "REVISED" | "LOCKED" | "EXECUTED";
  industry: string;
  payload: { cards: Card[]; source_file?: string; original_filename?: string };
  locked_at?: string | null;
  locked_signature?: string | null;
};

const KIND_TAG: Record<string, string> = {
  MetricCard: "M · 指标",
  DimensionCard: "D · 维度",
  ConstraintCard: "C · 约束",
  TaskCard: "T · 任务",
};

function inferKind(c: Card): string {
  if (c.task_type !== undefined) return "TaskCard";
  if (c.filter !== undefined || c.granularity !== undefined) return "ConstraintCard";
  if (c.dimension_type !== undefined || c.hierarchy !== undefined) return "DimensionCard";
  return "MetricCard";
}

export default function ReviewPage() {
  const params = useParams<{ contractId: string }>();
  const cid = params?.contractId;
  const [contract, setContract] = useState<Contract | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!cid) return;
    (async () => {
      const r = await fetch(`${API_BASE}/api/contracts/${cid}`);
      if (!r.ok) {
        setErr(`load failed: ${r.status} ${await r.text()}`);
        return;
      }
      setContract(await r.json());
    })();
  }, [cid]);

  const counts = useMemo(() => {
    const c = { M: 0, D: 0, C: 0, T: 0 };
    contract?.payload.cards.forEach((card) => {
      c[inferKind(card)[0] as "M" | "D" | "C" | "T"]++;
    });
    return c;
  }, [contract]);

  async function patchCard(cardId: string, patch: Record<string, unknown>) {
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch(`${API_BASE}/api/contracts/${cid}/cards/${cardId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      if (!r.ok) {
        setErr(`patch failed: ${r.status} ${(await r.text()).slice(0, 200)}`);
        return;
      }
      setContract(await r.json());
    } finally {
      setBusy(false);
    }
  }

  async function lock() {
    if (!contract) return;
    setBusy(true);
    setErr(null);
    try {
      // Compute SHA-256 of canonical-JSON cards
      const canonical = JSON.stringify(
        contract.payload.cards,
        Object.keys(contract.payload.cards).sort((a, b) => {
          const ca = contract.payload.cards[Number(a)]?.id ?? "";
          const cb = contract.payload.cards[Number(b)]?.id ?? "";
          return ca.localeCompare(cb);
        }),
        2
      );
      const hash = await crypto.subtle
        .digest("SHA-256", new TextEncoder().encode(canonical))
        .then((buf) =>
          Array.from(new Uint8Array(buf))
            .map((b) => b.toString(16).padStart(2, "0"))
            .join("")
        );
      const r = await fetch(`${API_BASE}/api/contracts/${cid}/lock`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ signature: hash }),
      });
      if (!r.ok) {
        setErr(`lock failed: ${r.status} ${(await r.text()).slice(0, 200)}`);
        return;
      }
      setContract(await r.json());
    } finally {
      setBusy(false);
    }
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

  const canEdit = contract.status === "DRAFT" || contract.status === "REVIEW" || contract.status === "REVISED";
  const canLock = canEdit && contract.payload.cards.length > 0;

  return (
    <main style={{ maxWidth: 1200, margin: "0 auto", padding: 24, fontFamily: "Inter, system-ui, sans-serif", display: "grid", gridTemplateColumns: "1fr 280px", gap: 24 }}>
      <section>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 16 }}>
          <h1 style={{ fontSize: 24, margin: 0 }}>契约审阅</h1>
          <span style={{ fontFamily: "monospace", fontSize: 11, padding: "2px 8px", background: "#E4F2E8", color: "#15803D" }}>
            {contract.status}
          </span>
          <span style={{ fontFamily: "monospace", fontSize: 11, color: "#5C5C5C" }}>
            v{contract.version} · {contract.id.slice(0, 8)}
          </span>
        </div>

        {err && <pre style={{ background: "#FBE9E9", color: "#B91C1C", padding: 12, marginBottom: 12 }}>✗ {err}</pre>}

        {contract.payload.cards.length === 0 ? (
          <p style={{ color: "#5C5C5C" }}>无卡片。先在 Excel 表样中放入"指标/口径/单位/公式"标签。</p>
        ) : (
          <div style={{ display: "grid", gap: 12 }}>
            {contract.payload.cards.map((card) => (
              <CardRow key={card.id} card={card} canEdit={canEdit} busy={busy}
                       onPatch={(p) => patchCard(card.id, p)} />
            ))}
          </div>
        )}
      </section>

      <aside style={{ borderLeft: "1px solid #D9D7CE", paddingLeft: 16 }}>
        <h2 style={{ fontSize: 14, margin: "0 0 12px 0" }}>本契约构成</h2>
        <Rail label="指标卡 (M)" n={counts.M} />
        <Rail label="维度卡 (D)" n={counts.D} />
        <Rail label="约束卡 (C)" n={counts.C} />
        <Rail label="任务卡 (T)" n={counts.T} />

        <div style={{ marginTop: 24, padding: "12px 0", borderTop: "1px solid #0A0A0A", borderBottom: "1px solid #0A0A0A", textAlign: "center" }}>
          <div style={{ fontFamily: "monospace", fontSize: 10, color: "#5C5C5C", letterSpacing: "0.16em", textTransform: "uppercase" }}>content hash</div>
          <div style={{ fontFamily: "monospace", fontSize: 12, marginTop: 4 }}>
            {contract.locked_signature ? contract.locked_signature.slice(0, 16) + "…" : "(锁定时计算)"}
          </div>
        </div>

        {canLock ? (
          <button onClick={lock} disabled={busy} style={{ marginTop: 16, width: "100%", padding: "10px 16px", background: "#0086E1", color: "#fff", border: 0, fontSize: 14 }}>
            {busy ? "锁定中…" : "锁定契约 →"}
          </button>
        ) : (
          <p style={{ marginTop: 16, fontSize: 12, color: "#5C5C5C" }}>
            {contract.status === "LOCKED" || contract.status === "EXECUTED"
              ? "已锁定，不可编辑。"
              : "无卡片可锁定。"}
          </p>
        )}
      </aside>
    </main>
  );
}

function Rail({ label, n }: { label: string; n: number }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderTop: "1px dashed #D9D7CE", fontSize: 13 }}>
      <span style={{ color: "#5C5C5C" }}>{label}</span>
      <span style={{ fontFamily: "monospace", fontWeight: 600 }}>{n}</span>
    </div>
  );
}

function CardRow({ card, canEdit, busy, onPatch }: { card: Card; canEdit: boolean; busy: boolean; onPatch: (p: Record<string, unknown>) => void }) {
  const kind = inferKind(card);
  return (
    <div style={{ border: "1px solid #1A1A1A", padding: 12 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <span style={{ fontFamily: "monospace", fontSize: 10, padding: "2px 6px", background: "#FAFAF7", border: "1px solid #D9D7CE" }}>
          {KIND_TAG[kind]}
        </span>
        <strong style={{ fontSize: 14 }}>{card.name || "(未命名)"}</strong>
        {card.source_ref && (
          <span style={{ marginLeft: "auto", fontFamily: "monospace", fontSize: 10, color: "#5C5C5C" }}>
            {card.source_ref.sheet_name}!{card.source_ref.cell_address} · {card.source_ref.extraction_method}
          </span>
        )}
      </div>
      {canEdit ? (
        <EditableFields kind={kind} card={card} disabled={busy} onSave={onPatch} />
      ) : (
        <ReadOnlyFields kind={kind} card={card} />
      )}
    </div>
  );
}

function EditableFields({ kind, card, disabled, onSave }: { kind: string; card: Card; disabled: boolean; onSave: (p: Record<string, unknown>) => void }) {
  const [name, setName] = useState(card.name ?? "");
  const [caliber, setCaliber] = useState(card.caliber ?? "");
  const [unit, setUnit] = useState(card.unit ?? "");
  const [formula, setFormula] = useState(card.formula ?? "");
  useEffect(() => { setName(card.name ?? ""); setCaliber(card.caliber ?? ""); setUnit(card.unit ?? ""); setFormula(card.formula ?? ""); }, [card]);
  return (
    <div style={{ display: "grid", gap: 8 }}>
      <Field label="业务名" value={name} onChange={setName} />
      <Field label="业务口径" value={caliber} onChange={setCaliber} />
      {kind === "MetricCard" && <Field label="单位" value={unit} onChange={setUnit} />}
      {kind === "MetricCard" && <Field label="公式" value={formula} onChange={setFormula} />}
      <button
        disabled={disabled}
        onClick={() => onSave({ name, caliber, unit, formula })}
        style={{ padding: "6px 12px", background: "#0A0A0A", color: "#fff", border: 0, fontSize: 12, justifySelf: "start" }}
      >
        保存
      </button>
    </div>
  );
}

function ReadOnlyFields({ kind, card }: { kind: string; card: Card }) {
  return (
    <div style={{ display: "grid", gap: 4, fontSize: 12 }}>
      {card.caliber && <div><span style={{ color: "#5C5C5C" }}>口径: </span>{card.caliber}</div>}
      {kind === "MetricCard" && card.unit && <div><span style={{ color: "#5C5C5C" }}>单位: </span>{card.unit}</div>}
      {kind === "MetricCard" && card.formula && <div><span style={{ color: "#5C5C5C" }}>公式: </span><code>{card.formula}</code></div>}
      {kind === "DimensionCard" && card.hierarchy && <div><span style={{ color: "#5C5C5C" }}>层级: </span>{card.hierarchy}</div>}
      {kind === "DimensionCard" && card.dimension_type && <div><span style={{ color: "#5C5C5C" }}>类型: </span>{card.dimension_type}</div>}
      {kind === "ConstraintCard" && card.filter && <div><span style={{ color: "#5C5C5C" }}>过滤: </span><code>{card.filter}</code></div>}
      {kind === "TaskCard" && card.task_type && <div><span style={{ color: "#5C5C5C" }}>类型: </span><code>{card.task_type}</code></div>}
      {kind === "TaskCard" && card.method && <div><span style={{ color: "#5C5C5C" }}>方法: </span><code>{card.method}</code></div>}
    </div>
  );
}

function Field({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label style={{ display: "grid", gap: 4 }}>
      <span style={{ fontFamily: "monospace", fontSize: 10, color: "#5C5C5C", textTransform: "uppercase", letterSpacing: "0.1em" }}>{label}</span>
      <input value={value} onChange={(e) => onChange(e.target.value)} style={{ padding: 6, fontSize: 13, border: "1px solid #1A1A1A" }} />
    </label>
  );
}
