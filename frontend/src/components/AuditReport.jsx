import React from "react";

const CATEGORY_LABELS = {
  metadata: "Header & Metadata",
  structure: "IMRAD Structure",
  layout: "Tables & Typography",
  citations: "Citations & References",
};

export default function AuditReport({ manuscript, selectedIssueIds, onToggleIssue }) {
  if (!manuscript || !manuscript.rounds?.length) return null;

  const latestRound = manuscript.rounds[manuscript.rounds.length - 1];
  const prevRound =
    manuscript.rounds.length > 1 ? manuscript.rounds[manuscript.rounds.length - 2] : null;

  const score = latestRound.readiness_score;
  const scoreColor = score >= 88 ? "#166534" : score >= 65 ? "#92400e" : "#991b1b";
  const scoreBg = score >= 88 ? "#dcfce7" : score >= 65 ? "#fef3c7" : "#fee2e2";

  const criticals = latestRound.issues.filter((i) => i.severity === "critical");
  const warnings = latestRound.issues.filter((i) => i.severity === "warning");
  const passed = latestRound.issues.filter((i) => i.severity === "passed");

  const renderIssue = (item) => {
    const isActionable = item.severity !== "passed";
    const checked = selectedIssueIds.includes(item.id);

    return (
      <div key={item.id} className={`issue-item issue-${item.severity}`}>
        {isActionable && (
          <input
            type="checkbox"
            checked={checked}
            onChange={() => onToggleIssue(item.id)}
            style={{ marginTop: "4px", width: "16px", height: "16px", cursor: "pointer" }}
            title="Include this item in the editorial feedback letter"
          />
        )}
        <div style={{ flex: 1 }}>
          <div style={{ fontWeight: 700, fontSize: "14.5px" }}>{item.title}</div>
          <div style={{ fontSize: "13px", opacity: 0.92, marginTop: "2px" }}>{item.detail}</div>
        </div>
      </div>
    );
  };

  return (
    <div className="card card-accent-top animate-reveal">
      <div style={{ marginBottom: "14px" }}>
        <span
          style={{
            fontSize: "12px",
            fontWeight: 700,
            textTransform: "uppercase",
            letterSpacing: "0.06em",
            color: "var(--gold)",
            fontFamily: "'JetBrains Mono', monospace",
          }}
        >
          ROUND {latestRound.round_number} • {latestRound.filename}
        </span>
        <h2 style={{ fontSize: "19px", marginTop: "4px", color: "var(--forest)" }}>
          {manuscript.title}
        </h2>
        <p style={{ fontSize: "13.5px", color: "var(--muted)", marginTop: "2px" }}>
          Author(s): <strong>{manuscript.author_name}</strong>{" "}
          {manuscript.author_email ? `• ${manuscript.author_email}` : ""}
        </p>
      </div>

      <div className="score-header">
        <div className="score-circle" style={{ background: scoreBg, color: scoreColor }}>
          <span>{score}%</span>
          <span
            style={{
              fontSize: "9.5px",
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontWeight: 700,
              letterSpacing: "0.08em",
            }}
          >
            READINESS
          </span>
        </div>

        <div className="cat-bars">
          {Object.entries(latestRound.category_scores).map(([key, val]) => (
            <div key={key} className="bar-wrap">
              <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 600 }}>
                <span style={{ color: "var(--forest)" }}>{CATEGORY_LABELS[key] || key}</span>
                <span style={{ fontFamily: "'JetBrains Mono', monospace" }}>{val}%</span>
              </div>
              <div className="bar-track">
                <div className="bar-fill" style={{ width: `${val}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {prevRound && (
        <div
          style={{
            background: "#f1f8f4",
            border: "1px solid #bfe3cd",
            padding: "10px 14px",
            borderRadius: "9px",
            fontSize: "13.5px",
            marginBottom: "16px",
            color: "#166534",
          }}
        >
          Revision Progress: Readiness improved from{" "}
          <strong>
            Round {prevRound.round_number} ({prevRound.readiness_score}%)
          </strong>{" "}
          to{" "}
          <strong>
            Round {latestRound.round_number} ({latestRound.readiness_score}%)
          </strong>{" "}
          ({latestRound.readiness_score - prevRound.readiness_score >= 0 ? "+" : ""}
          {latestRound.readiness_score - prevRound.readiness_score}%)
        </div>
      )}

      {criticals.length > 0 && (
        <div style={{ marginBottom: "16px" }}>
          <h3 style={{ fontSize: "15px", color: "#991b1b", marginBottom: "8px" }}>
            Critical Compliance Issues ({criticals.length})
          </h3>
          {criticals.map(renderIssue)}
        </div>
      )}

      {warnings.length > 0 && (
        <div style={{ marginBottom: "16px" }}>
          <h3 style={{ fontSize: "15px", color: "#92400e", marginBottom: "8px" }}>
            Formatting & Style Recommendations ({warnings.length})
          </h3>
          {warnings.map(renderIssue)}
        </div>
      )}

      {passed.length > 0 && (
        <div>
          <h3 style={{ fontSize: "15px", color: "#166534", marginBottom: "8px" }}>
            Verified Standards ({passed.length})
          </h3>
          {passed.map(renderIssue)}
        </div>
      )}
    </div>
  );
}