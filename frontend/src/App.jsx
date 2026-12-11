import React, { useState, useEffect, useCallback } from "react";
import {
  loginUser,
  checkHealth,
  fetchPresets,
  fetchCslStyles,
  fetchCslPreview,
  auditManuscript,
  fetchManuscripts,
  saveDecision,
  deleteManuscript,
} from "./services/api";
import UploadDropzone from "./components/UploadDropzone";
import AuditReport from "./components/AuditReport";
import EmailComposer from "./components/EmailComposer";
import HistoryTable from "./components/HistoryTable";

export default function App() {
  const [dbStatus, setDbStatus] = useState("checking"); // "checking" | "online" | "offline"
  const [auth, setAuth] = useState(() => {
    const saved = localStorage.getItem("rm_auth");
    return saved ? JSON.parse(saved) : null;
  });
  const [loginForm, setLoginForm] = useState({ username: "editor", password: "" });
  const [showLoginModal, setShowLoginModal] = useState(false);

  const [banner, setBanner] = useState(null); // { type: "success" | "error", text: string }
  const [presets, setPresets] = useState([
    {
      id: "apa_sinta",
      name: "APA 7th Edition / SINTA 1–2 General",
      publisher: "Accredited National & International Journals",
      citation_label: "APA 7th (Author, Year)",
      abstract_min: 150,
      abstract_max: 250,
    },
  ]);
  const [cslStyles, setCslStyles] = useState([]);
  const [selectedStandard, setSelectedStandard] = useState("preset:jurnal_pencerahan");
  const [cslExample, setCslExample] = useState("");

  const [manuscripts, setManuscripts] = useState([]);
  const [page, setPage] = useState(1);
  const [totalManuscripts, setTotalManuscripts] = useState(0);
  const [listLoading, setListLoading] = useState(true);

  const [activeManuscript, setActiveManuscript] = useState(null);
  const [selectedIssueIds, setSelectedIssueIds] = useState([]);
  const [revisionTarget, setRevisionTarget] = useState(null);
  const [loading, setLoading] = useState(false);

  const notify = (type, text) => {
    setBanner({ type, text });
    setTimeout(() => setBanner(null), 5000);
  };

  const selectManuscriptWithDefaults = (m) => {
    setActiveManuscript(m);
    const latest = m?.rounds?.[m.rounds.length - 1];
    if (latest) {
      const actionable = latest.issues
        .filter((i) => i.severity !== "passed")
        .map((i) => i.id);
      setSelectedIssueIds(actionable);
    } else {
      setSelectedIssueIds([]);
    }
  };

  const loadRegistry = useCallback(async (targetPage = 1) => {
    setListLoading(true);
    try {
      const { items, total } = await fetchManuscripts(targetPage, 10);
      setManuscripts(items);
      setTotalManuscripts(total);
      setPage(targetPage);
      if (items.length > 0 && !activeManuscript) {
        selectManuscriptWithDefaults(items[0]);
      }
    } catch (err) {
      notify("error", err.message);
    } finally {
      setListLoading(false);
    }
  }, [activeManuscript]);

  useEffect(() => {
    checkHealth()
      .then(() => setDbStatus("online"))
      .catch(() => setDbStatus("offline"));

    fetchPresets().then(setPresets).catch(() => {});
    fetchCslStyles().then(setCslStyles).catch(() => {});
    loadRegistry(1);
  }, []);

  useEffect(() => {
    if (!selectedStandard.startsWith("csl:")) {
      setCslExample("");
      return;
    }
    const filename = selectedStandard.slice(4);
    fetchCslPreview(filename)
      .then((data) => setCslExample(data.example || ""))
      .catch(() => setCslExample(""));
  }, [selectedStandard]);

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    try {
      const data = await loginUser(loginForm.username, loginForm.password);
      localStorage.setItem("rm_token", data.access_token);
      localStorage.setItem("rm_auth", JSON.stringify({ username: data.username, role: data.role }));
      setAuth({ username: data.username, role: data.role });
      setShowLoginModal(false);
      setLoginForm({ username: "editor", password: "" });
      notify("success", `Signed in as ${data.username} (${data.role.toUpperCase()})`);
    } catch (err) {
      notify("error", err.message);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("rm_token");
    localStorage.removeItem("rm_auth");
    setAuth(null);
    notify("success", "Signed out from RBAC session.");
  };

  const handleUpload = async (file) => {
    setLoading(true);
    const isCsl = selectedStandard.startsWith("csl:");
    const presetId = isCsl ? "apa_sinta" : selectedStandard.slice(7);
    const cslFile = isCsl ? selectedStandard.slice(4) : "";

    try {
      const [updatedManuscript] = await Promise.all([
        auditManuscript(
          file,
          presetId,
          revisionTarget ? revisionTarget.id : null,
          cslFile
        ),
        new Promise((resolve) => setTimeout(resolve, 1200)),
      ]);
      setRevisionTarget(null);
      await loadRegistry(1);
      selectManuscriptWithDefaults(updatedManuscript);
      notify("success", `Preflight audit completed (${updatedManuscript.decision}).`);
    } catch (err) {
      notify("error", err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleToggleIssue = (id) => {
    setSelectedIssueIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSaveDecision = async (id, status, notes) => {
    try {
      const updated = await saveDecision(id, status, notes);
      await loadRegistry(page);
      setActiveManuscript(updated);
      notify("success", "Editorial verdict and notes saved to Neon Cloud PostgreSQL.");
    } catch (err) {
      notify("error", err.message);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Remove this manuscript record from the editorial registry?")) return;
    try {
      await deleteManuscript(id);
      await loadRegistry(page);
      if (activeManuscript?.id === id) {
        setActiveManuscript(null);
      }
      notify("success", "Manuscript record removed.");
    } catch (err) {
      notify("error", err.message);
    }
  };

  const totalPages = Math.max(1, Math.ceil(totalManuscripts / 10));

  return (
    <div>
      <header className="topbar">
        <div className="brand-wrap">
          <div className="brand-crest">R</div>
          <div>
            <h1>
              Review<span>Mate</span>
            </h1>
            <div className="topbar-sub">
              Editorial Manuscript Preflight & Academic Compliance Suite
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
          <div
            className="badge-cloud"
            style={{
              borderColor: dbStatus === "offline" ? "#fca5a5" : undefined,
              color: dbStatus === "offline" ? "#fecaca" : undefined,
            }}
          >
            <span
              className="live-dot"
              style={{
                background:
                  dbStatus === "online"
                    ? "#22c55e"
                    : dbStatus === "offline"
                    ? "#ef4444"
                    : "#f59e0b",
              }}
            />
            {dbStatus === "online"
              ? "Neon Cloud PostgreSQL Connected"
              : dbStatus === "offline"
              ? "Database Offline"
              : "Checking Database..."}
          </div>

          {auth ? (
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span
                style={{
                  fontSize: "12.5px",
                  fontWeight: 700,
                  padding: "6px 10px",
                  borderRadius: "8px",
                  background: "rgba(255,255,255,0.12)",
                  color: "#f8e3b4",
                }}
              >
                {auth.username} • {auth.role.toUpperCase()}
              </span>
              <button className="btn btn-secondary" onClick={handleLogout} style={{ padding: "6px 10px", fontSize: "12px" }}>
                Logout
              </button>
            </div>
          ) : (
            <button
              className="btn btn-secondary"
              onClick={() => setShowLoginModal((prev) => !prev)}
              style={{ padding: "6px 12px", fontSize: "12.5px" }}
            >
              RBAC Login (Editor / Author)
            </button>
          )}
        </div>
      </header>

      <main className="container">
        {banner && (
          <div
            style={{
              padding: "12px 16px",
              borderRadius: "9px",
              marginBottom: "16px",
              fontSize: "13.5px",
              fontWeight: 600,
              background: banner.type === "error" ? "#fef2f2" : "#ecfdf5",
              color: banner.type === "error" ? "#991b1b" : "#065f46",
              border: `1px solid ${banner.type === "error" ? "#fecaca" : "#a7f3d0"}`,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span>{banner.text}</span>
            <button
              onClick={() => setBanner(null)}
              style={{ background: "none", border: "none", cursor: "pointer", fontWeight: 700 }}
            >
              ✕
            </button>
          </div>
        )}

        {showLoginModal && (
          <form
            onSubmit={handleLoginSubmit}
            className="card"
            style={{
              marginBottom: "16px",
              display: "flex",
              gap: "10px",
              alignItems: "center",
              flexWrap: "wrap",
              background: "#faf8f3",
            }}
          >
            <strong style={{ fontSize: "13.5px", color: "var(--forest)" }}>Role Sign-In:</strong>
            <select
              value={loginForm.username}
              onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
              style={{ padding: "7px 10px", borderRadius: "6px", border: "1px solid #ccc" }}
            >
              <option value="editor">editor (Full Editorial Access)</option>
              <option value="author">author (Read-Only Verdict / Upload)</option>
            </select>
            <input
              type="password"
              required
              placeholder="Password (editor123 / author123)"
              value={loginForm.password}
              onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
              style={{ padding: "7px 10px", borderRadius: "6px", border: "1px solid #ccc", minWidth: "220px" }}
            />
            <button type="submit" className="btn btn-primary" style={{ padding: "7px 14px" }}>
              Sign In
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => setShowLoginModal(false)} style={{ padding: "7px 12px" }}>
              Cancel
            </button>
          </form>
        )}

        <UploadDropzone
          presets={presets}
          cslStyles={cslStyles}
          selectedStandard={selectedStandard}
          onStandardChange={setSelectedStandard}
          cslExample={cslExample}
          onUpload={handleUpload}
          loading={loading}
          revisionTarget={revisionTarget}
          onClearRevisionTarget={() => setRevisionTarget(null)}
        />

        {activeManuscript && (
          <div className="split-grid">
            <AuditReport
              manuscript={activeManuscript}
              selectedIssueIds={selectedIssueIds}
              onToggleIssue={handleToggleIssue}
            />
            <EmailComposer
              manuscript={activeManuscript}
              selectedIssueIds={selectedIssueIds}
              onSaveDecision={handleSaveDecision}
            />
          </div>
        )}

        {listLoading ? (
          <div className="card" style={{ textAlign: "center", color: "var(--muted)", padding: "24px" }}>
            Loading manuscript registry...
          </div>
        ) : manuscripts.length === 0 ? (
          <div className="card" style={{ textAlign: "center", color: "var(--muted)", padding: "28px" }}>
            No manuscripts audited yet. Upload a .docx or .pdf file above to start Round 1.
          </div>
        ) : (
          <>
            <HistoryTable
              manuscripts={manuscripts}
              activeId={activeManuscript?.id}
              onSelect={selectManuscriptWithDefaults}
              onUploadNewRound={(m) => {
                setRevisionTarget(m);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              onDelete={handleDelete}
            />
            {totalPages > 1 && (
              <div style={{ display: "flex", justifyContent: "center", gap: "10px", marginTop: "12px", alignItems: "center" }}>
                <button
                  className="btn btn-secondary"
                  disabled={page <= 1}
                  onClick={() => loadRegistry(page - 1)}
                >
                  Previous
                </button>
                <span style={{ fontSize: "13px", fontWeight: 600 }}>
                  Page {page} of {totalPages} ({totalManuscripts} records)
                </span>
                <button
                  className="btn btn-secondary"
                  disabled={page >= totalPages}
                  onClick={() => loadRegistry(page + 1)}
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}