import React from "react";

export default function AuditReport({
  manuscript,
  selectedIssueIds = [],
  onToggleIssue,
}) {
  if (!manuscript) return null;

  const rounds = manuscript.rounds || [];
  const latest = rounds[rounds.length - 1];
  if (!latest) return null;

  const issues = latest.issues || [];
  const criticalIssues = issues.filter((i) => i.severity === "critical");
  const warningIssues = issues.filter(
    (i) => i.severity !== "critical" && i.severity !== "passed"
  );
  const passedIssues = issues.filter((i) => i.severity === "passed");

  const score = latest.readiness_score ?? 0;
  const scoreColor =
    score >= 80 ? "#166534" : score >= 60 ? "#92400e" : "#991b1b";
  const scoreBg =
    score >= 80 ? "#f0fdf4" : score >= 60 ? "#fffbeb" : "#fef2f2";
  const scoreBorder =
    score >= 80 ? "#bbf7d0" : score >= 60 ? "#fde68a" : "#fecaca";

  const categories = Object.entries(latest.category_scores || {});

  const renderIssueCard = (issue, accentColor, bgColor, borderColor) => {
    const checked = selectedIssueIds.includes(issue.id);
    const isPassed = issue.severity === "passed";

    return (
      <label
        key={issue.id}
        style={{
          display: "flex",
          alignItems: "flex-start",
          gap: "12px",
          padding: "12px 14px",
          marginBottom: "10px",
          backgroundColor: isPassed ? "#f8fafc" : checked ? bgColor : "#ffffff",
          border: `1px solid ${isPassed ? "#e2e8f0" : borderColor}`,
          borderLeft: `4px solid ${accentColor}`,
          borderRadius: "6px",
          cursor: isPassed ? "default" : "pointer",
        }}
      >
        {!isPassed ? (
          <input
            type="checkbox"
            checked={checked}
            onChange={() => onToggleIssue && onToggleIssue(issue.id)}
            style={{
              marginTop: "3px",
              width: "16px",
              height: "16px",
              flexShrink: 0,
              cursor: "pointer",
            }}
          />
        ) : (
          <span
            style={{
              color: "#166534",
              fontWeight: 700,
              fontSize: "14px",
              lineHeight: "20px",
              flexShrink: 0,
            }}
          >
            ✓
          </span>
        )}

        <div style={{ flex: 1, minWidth: 0 }}>
          <div
            style={{
              fontSize: "14px",
              fontWeight: 700,
              color: "#1c1b18",
              lineHeight: 1.4,
              marginBottom: issue.description ? "4px" : 0,
            }}
          >
            {issue.title}
          </div>

          {issue.description && (
            <div
              style={{
                fontSize: "13px",
                color: "#4b5563",
                lineHeight: 1.45,
              }}
            >
              {issue.description}
            </div>
          )}
        </div>
      </label>
    );
  };

  return (
    <section className="card card-accent-top" style={{ padding: "22px" }}>
      {/* Верхний мета-заголовок */}
      <div
        style={{
          fontSize: "11.5px",
          fontWeight: 700,
          letterSpacing: "0.06em",
          textTransform: "uppercase",
          color: "#92400e",
          marginBottom: "6px",
        }}
      >
        Round {latest.round_number} • {latest.filename}
      </div>

      {/* Название статьи */}
      <h2
        style={{
          fontSize: "19px",
          lineHeight: 1.35,
          color: "#14283c",
          marginBottom: "6px",
        }}
      >
        {manuscript.title || "Untitled Manuscript"}
      </h2>

      {/* Автор и почта */}
      <div
        style={{
          fontSize: "13px",
          color: "#57534e",
          paddingBottom: "16px",
          marginBottom: "16px",
          borderBottom: "1px solid #e5e0d5",
        }}
      >
        <span>
          Author(s): <strong>{manuscript.author_name || "Unknown"}</strong>
        </span>
        {manuscript.author_email && (
          <span> • {manuscript.author_email}</span>
        )}
      </div>

      {/* Плашка готовности и разбивка по категориям */}
      <div
        style={{
          backgroundColor: "#faf8f3",
          border: "1px solid #dfd8c8",
          borderRadius: "6px",
          padding: "14px 16px",
          marginBottom: "20px",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "12px",
            marginBottom: categories.length > 0 ? "14px" : 0,
            flexWrap: "wrap",
          }}
        >
          <span
            style={{
              fontSize: "12px",
              fontWeight: 700,
              letterSpacing: "0.05em",
              textTransform: "uppercase",
              color: "#57534e",
            }}
          >
            Editorial Readiness Score
          </span>

          <span
            style={{
              display: "inline-flex",
              alignItems: "baseline",
              gap: "6px",
              padding: "4px 12px",
              borderRadius: "4px",
              backgroundColor: scoreBg,
              border: `1px solid ${scoreBorder}`,
              color: scoreColor,
              fontWeight: 700,
              fontSize: "16px",
            }}
          >
            <span>{score}%</span>
            <span style={{ fontSize: "11px", letterSpacing: "0.04em" }}>
              READINESS
            </span>
          </span>
        </div>

        {categories.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            {categories.map(([catName, catScore]) => (
              <div key={catName}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "13px",
                    marginBottom: "4px",
                    color: "#1c1b18",
                  }}
                >
                  <span style={{ fontWeight: 600 }}>{catName}</span>
                  <span style={{ fontWeight: 700 }}>{catScore}%</span>
                </div>
                <div
                  style={{
                    width: "100%",
                    height: "6px",
                    backgroundColor: "#e5e0d5",
                    borderRadius: "3px",
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${Math.min(100, Math.max(0, catScore))}%`,
                      height: "100%",
                      backgroundColor:
                        catScore >= 80
                          ? "#1f4d3a"
                          : catScore >= 60
                          ? "#b45309"
                          : "#991b1b",
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Критические замечания */}
      {criticalIssues.length > 0 && (
        <div style={{ marginBottom: "20px" }}>
          <h3
            style={{
              fontSize: "15px",
              color: "#991b1b",
              marginBottom: "10px",
            }}
          >
            Critical Compliance Issues ({criticalIssues.length})
          </h3>
          {criticalIssues.map((issue) =>
            renderIssueCard(issue, "#dc2626", "#fef2f2", "#fecaca")
          )}
        </div>
      )}

      {/* Рекомендации по оформлению и стилю */}
      {warningIssues.length > 0 && (
        <div style={{ marginBottom: "20px" }}>
          <h3
            style={{
              fontSize: "15px",
              color: "#92400e",
              marginBottom: "10px",
            }}
          >
            Formatting &amp; Style Recommendations ({warningIssues.length})
          </h3>
          {warningIssues.map((issue) =>
            renderIssueCard(issue, "#d97706", "#fffbeb", "#fde68a")
          )}
        </div>
      )}

      {/* Пройденные проверки */}
      {passedIssues.length > 0 && (
        <div>
          <h3
            style={{
              fontSize: "15px",
              color: "#166534",
              marginBottom: "10px",
            }}
          >
            Passed Checks ({passedIssues.length})
          </h3>
          {passedIssues.map((issue) =>
            renderIssueCard(issue, "#16a34a", "#f0fdf4", "#bbf7d0")
          )}
        </div>
      )}
    </section>
  );
}
