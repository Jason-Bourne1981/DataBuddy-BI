import Link from "next/link";

export default function Home() {
  return (
    <main style={{ maxWidth: 720, margin: "0 auto", padding: 32, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 32, margin: 0 }}>DataBuddy-BI · v0.1</h1>
      <p style={{ color: "#5C5C5C" }}>面向运营商的智能 BI 工具 · Sprint 1 端到端薄切片</p>
      <ul style={{ marginTop: 24, listStyle: "none", padding: 0 }}>
        <li>
          <Link href="/upload" style={{ display: "block", padding: 16, border: "1px solid #1A1A1A", color: "#0A0A0A" }}>
            → 上传 Excel 模板 (Entry 2)
          </Link>
        </li>
        <li style={{ marginTop: 8 }}>
          <Link href="/nlq" style={{ display: "block", padding: 16, border: "1px solid #1A1A1A", color: "#0A0A0A" }}>
            → 自然语言查询 (Entry 1)
          </Link>
        </li>
      </ul>
    </main>
  );
}
