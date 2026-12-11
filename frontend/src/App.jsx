import React, { useState, useEffect, useCallback } from "react";
import {
  loginUser,
  registerUser,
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
  const [dbStatus, setDbStatus] = useState("checking");
  const [editor, setEditor] = useState(() => {
    const saved = localStorage.getItem("rm_editor");
    return saved ? JSON.parse(saved) : null;
  });
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({ username: "", password: "" });
  const [authLoading, setAuthLoading] = useState(false);

  const [banner, setBanner] = useState(null);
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
  const [listLoading, setListLoading] = useState(false);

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
      if (items.length > 0) {
        setActiveManuscript((prev) => prev || items[0]);
      }
    } catch (err) {
      notify("error", err.message);
    } finally {
      setListLoading(false);
    }
  }, []);

  useEffect(() => {
    checkHealth()
      .then(() => setDbStatus("online"))
      .catch(() => setDbStatus("offline"));
  }, []);

  useEffect(() => {
    if (!editor) return;
    fetchPresets().then(setPresets).catch(() => {});
    fetchCslStyles().then(setCslStyles).catch(() => {});
    loadRegistry(1);
  }, [editor, loadRegistry]);

  useEffect(() => {
    if (!editor || !selectedStandard.startsWith("csl:")) {
      setCslExample("");
      return;
    }
    const filename = selectedStandard.slice(4);
    fetchCslPreview(filename)
      .then((data) => setCslExample(data.example || ""))
      .catch(() => setCslExample(""));
  }, [editor, selectedStandard]);

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthLoading(true);
    try {
      const data =
        authMode === "register"
          ? await registerUser(authForm.username, authForm.password)
          : await loginUser(authForm.username, authForm.password);

      localStorage.setItem("rm_token", data.access_token);
      const info = { username: data.username, role: "editor" };
      localStorage.setItem("rm_editor", JSON.stringify(info));
      setEditor(info);
      setAuthForm({ username: "", password: "" });
      notify(
        "success",
        authMode === "register"
          ? `Registered as ${data.username}`
          : `Signed in as ${data.username}`
      );
    } catch (err) {
      notify("error", err.message);
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("rm_token");
    localStorage.removeItem("rm_editor");
    setEditor(null);
    setManuscripts([]);
    setActiveManuscript(null);
    notify("success", "Signed out.");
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
        new Promise((resolve) => setTimeout(resolve, 600)),
      ]);
      setRevisionTarget(null);
      await loadRegistry(1);
      selectManuscriptWithDefaults(updatedManuscript);
      notify("success", `Audit finished (${updatedManuscript.decision}).`);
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
      notify("success", "Saved.");
    } catch (err) {
      notify("error", err.message);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Delete this record?")) return;
    try {
      await deleteManuscript(id);
      await loadRegistry(page);
      if (activeManuscript?.id === id) {
        setActiveManuscript(null);
      }
      notify("success", "Deleted.");
    } catch (err) {
      notify("error", err.message);
    }
  };

  const totalPages = Math.max(1, Math.ceil(totalManuscripts / 10));

  return (
    <div>
      <header className="topbar">
        <div>
          <div className="topbar-title">ReviewMate</div>
          <div className="topbar-sub">
            {dbStatus === "online" ? "DB: connected" : dbStatus === "offline" ? "DB: offline" : "DB: checking"}
          </div>
        </div>

        {editor && (
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span style={{ fontSize: "13px", color: "#1f2328" }}>{editor.username}</span>
            <button className="btn" onClick={handleLogout}>
              Logout
            </button>
          </div>
        )}
      </header>

      <main className="container">
        {banner && (
          <div
            style={{
              padding: "9px 12px",
              borderRadius: "6px",
              marginBottom: "14px",
              fontSize: "13px",
              background: banner.type === "error" ? "#fff5f5" : "#f0fdf4",
              color: banner.type === "error" ? "#991b1b" : "#166534",
              border: `1px solid ${banner.type === "error" ? "#fecaca" : "#bbf7d0"}`,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span>{banner.text}</span>
            <button
              onClick={() => setBanner(null)}
              style={{ background: "none", border: "none", cursor: "pointer" }}
            >
              ✕
            </button>
          </div>
        )}

        {!editor ? (
          <div className="card" style={{ maxWidth: "380px", margin: "40px auto" }}>
            <div style={{ display: "flex", gap: "6px", marginBottom: "14px" }}>
              <button
                type="button"
                className={authMode === "login" ? "btn btn-primary" : "btn"}
                onClick={() => setAuthMode("login")}
                style={{ flex: 1 }}
              >
                Login
              </button>
              <button
                type="button"
                className={authMode === "register" ? "btn btn-primary" : "btn"}
                onClick={() => setAuthMode("register")}
                style={{ flex: 1 }}
              >
                Register
              </button>
            </div>

            <form onSubmit={handleAuthSubmit} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <div>
                <label style={{ display: "block", fontSize: "12.5px", marginBottom: "4px" }}>
                  Username
                </label>
                <input
                  type="text"
                  required
                  value={authForm.username}
                  onChange={(e) => setAuthForm({ ...authForm, username: e.target.value })}
                  style={{ width: "100%" }}
                />
              </div>

              <div>
                <label style={{ display: "block", fontSize: "12.5px", marginBottom: "4px" }}>
                  Password
                </label>
                <input
                  type="password"
                  required
                  minLength={4}
                  value={authForm.password}
                  onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
                  style={{ width: "100%" }}
                />
              </div>

              <button type="submit" className="btn btn-primary" disabled={authLoading} style={{ marginTop: "4px" }}>
                {authLoading ? "Please wait..." : authMode === "register" ? "Register" : "Login"}
              </button>
            </form>
          </div>
        ) : (
          <>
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
              <div className="card" style={{ color: "#57606a" }}>Loading...</div>
            ) : manuscripts.length === 0 ? (
              <div className="card" style={{ color: "#57606a" }}>No manuscripts uploaded yet.</div>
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
                  <div style={{ display: "flex", gap: "8px", marginTop: "10px", alignItems: "center" }}>
                    <button className="btn" disabled={page <= 1} onClick={() => loadRegistry(page - 1)}>
                      Prev
                    </button>
                    <span style={{ fontSize: "12.5px" }}>
                      {page} / {totalPages}
                    </span>
                    <button className="btn" disabled={page >= totalPages} onClick={() => loadRegistry(page + 1)}>
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
