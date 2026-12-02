import React from "react";

export default function HistoryTable({
  manuscripts,
  activeId,
  onSelect,
  onUploadNewRound,
  onDelete,
}) {
  const getStatusStyle = (status) => {
    if (status === "Accept") return { background: "#dcfce7", color: "#166534", border: "1px solid #bbf7d0" };
    if (status === "Minor Revision") return { background: "#fef3c7", color: "#92400e", border: "1px solid #fde68a" };
    return { background: "#fee2e2", color: "#991b1b", border: "1px solid #fecaca" };
  };

  return (
    <div className="card card-accent-top">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "16px",
        }}
      >
        <div>
          <h2 style={{ fontSize: "19px", color: "var(--forest)" }}>
            Editorial Manuscript Registry (Neon Cloud PostgreSQL)
          </h2>
          <p style={{ fontSize: "13.5px", color: "var(--muted)" }}>
            Persistent ledger of audited submissions, readiness indices, and revision rounds (R1, R2...)
          </p>
        </div>
        <span
          style={{
            fontSize: "13px",
            fontWeight: 700,
            color: "var(--forest)",
            background: "#f4efe4",
            padding: "6px 14px",
            borderRadius: "999px",
            border: "1px solid var(--border)",
          }}
        >
          Total Records: {manuscripts.length}
        </span>
      </div>

      {manuscripts.length === 0 ? (
        <p style={{ fontSize: "14px", color: "var(--muted)", padding: "12px 0" }}>
          No manuscripts audited yet. Upload a .docx file above to begin your first preflight review.
        </p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>Manuscript Title</th>
                <th>Author & Contact</th>
                <th>Round</th>
                <th>Readiness</th>
                <th>Editorial Verdict</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {manuscripts.map((m) => {
                const latest = m.rounds?.[m.rounds.length - 1];
                const isSelected = m.id === activeId;

                return (
                  <tr
                    key={m.id}
                    style={{
                      background: isSelected ? "#fbf6eb" : "transparent",
                      cursor: "pointer",
                    }}
                    onClick={() => onSelect(m)}
                  >
                    <td style={{ fontWeight: 600, maxWidth: "360px", color: "var(--forest)" }}>
                      {m.title}
                    </td>
                    <td>
                      <div style={{ fontWeight: 500 }}>{m.author_name}</div>
                      <div style={{ fontSize: "12.5px", color: "var(--muted)" }}>
                        {m.author_email || "No email provided"}
                      </div>
                    </td>
                    <td>
                      <span
                        style={{
                          fontFamily: "'JetBrains Mono', monospace",
                          fontWeight: 700,
                          background: "#f4efe4",
                          padding: "3px 8px",
                          borderRadius: "6px",
                        }}
                      >
                        R{latest?.round_number || 1}
                      </span>
                    </td>
                    <td>
                      <strong style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: "15px" }}>
                        {latest?.readiness_score ?? 0}%
                      </strong>
                    </td>
                    <td>
                      <span className="pill" style={getStatusStyle(m.status)}>
                        {m.status}
                      </span>
                    </td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <div style={{ display: "flex", gap: "8px" }}>
                        <button
                          className="btn btn-secondary"
                          style={{ padding: "6px 11px", fontSize: "12.5px" }}
                          onClick={() => onUploadNewRound(m)}
                        >
                          + Upload R{(latest?.round_number || 1) + 1}
                        </button>
                        <button className="btn btn-danger" onClick={() => onDelete(m.id)}>
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}