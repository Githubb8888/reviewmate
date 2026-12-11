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

function JournalCrest({ size = 26 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M8 46C15 43 24 44 32 49C40 44 49 43 56 46V18C49 15 40 16 32 21C24 16 15 15 8 18V46Z"
        stroke="#14283C"
        strokeWidth="3.2"
        strokeLinejoin="round"
        fill="#FFFFFF"
      />
      <path
        d="M14 41C19 39.5 25 40.5 30 43.5"
        stroke="#A87C1E"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M50 41C45 39.5 39 40.5 34 43.5"
        stroke="#A87C1E"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M32 9L39 24L35 37H29L25 24L32 9Z"
        fill="#14283C"
        stroke="#A87C1E"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <circle cx="32" cy="24" r="2.2" fill="#F7F4EC" />
      <line x1="32" y1="9" x2="32" y2="21.5" stroke="#F7F4EC" strokeWidth="1.6" />
    </svg>
  );
}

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
          ? `Registered and signed in as editor: ${data.username}`
          : `Signed in as editor: ${data.username}`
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
        new Promise((resolve) => setTimeout(resolve, 900)),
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
      notify("success", "Editorial verdict and notes saved to PostgreSQL.");
    } catch (err) {
      notify("error", err.message);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Remove this manuscript record from your editorial desk?")) return;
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
          <div className="brand-crest">
            <JournalCrest size={28} />
          </div>
          <div>
            <h1>
              Review<span>Mate</span>
            </h1>
            <div className="topbar-sub">
              Academic Journal Editorial Preflight Desk • UPI &amp; SINTA Standards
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
                    ? "#4ade80"
                    : dbStatus === "offline"
                    ? "#f87171"
                    : "#fbbf24",
              }}
            />
            {dbStatus === "online"
              ? "PostgreSQL Registry Online"
              : dbStatus === "offline"
              ? "Database Offline"
              : "Connecting..."}
          </div>

          {editor && (
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span
                style={{
                  fontSize: "12.5px",
                  fontWeight: 600,
                  padding: "5px 10px",
                  borderRadius: "3px",
                  border: "1px solid rgba(255,255,255,0.28)",
                  background: "rgba(255,255,255,0.08)",
                  color: "#f7f4ec",
                }}
              >
                Editor: {editor.username}
              </span>
              <button
                className="btn btn-secondary"
                onClick={handleLogout}
                style={{ padding: "5px 10px", fontSize: "12px" }}
              >
                Logout
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="container">
        {banner && (
          <div
            style={{
              padding: "10px 14px",
              borderRadius: "3px",
              marginBottom: "16px",
              fontSize: "13px",
              fontWeight: 600,
              background: banner.type === "error" ? "#fef2f2" : "#f0fdf4",
              color: banner.type === "error" ? "#991b1b" : "#166534",
              border: `1px solid ${banner.type === "error" ? "#fca5a5" : "#86efac"}`,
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

        {!editor ? (
          <div
            className="card card-accent-top"
            style={{ maxWidth: "430px", margin: "44px auto", padding: "26px" }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
                paddingBottom: "14px",
                marginBottom: "16px",
                borderBottom: "1px solid var(--border)",
              }}
            >
              <JournalCrest size={34} />
              <div>
                <div className="editorial-serif" style={{ fontSize: "16px", color: "var(--navy)" }}>
                  Editorial Board Access
                </div>
                <div style={{ fontSize: "12px", color: "var(--muted)" }}>
                  Manuscript Preflight &amp; Desk Review System
                </div>
              </div>
            </div>

            <div style={{ display: "flex", gap: "8px", marginBottom: "16px" }}>
              <button
                type="button"
                className={authMode === "login" ? "btn btn-primary" : "btn btn-secondary"}
                onClick={() => setAuthMode("login")}
                style={{ flex: 1, padding: "7px" }}
              >
                Sign In
              </button>
              <button
                type="button"
                className={authMode === "register" ? "btn btn-primary" : "btn btn-secondary"}
                onClick={() => setAuthMode("register")}
                style={{ flex: 1, padding: "7px" }}
              >
                Register Editor
              </button>
            </div>

            <h2 style={{ fontSize: "19px", marginBottom: "4px", color: "var(--navy)" }}>
              {authMode === "register" ? "New Editor Registration" : "Editor Sign-In"}
            </h2>
            <p style={{ fontSize: "13px", color: "var(--muted)", marginBottom: "16px" }}>
              {authMode === "register"
                ? "Create an individual editor account. Your uploaded manuscripts remain private to your account."
                : "Sign in with your editor username and password."}
            </p>

            <form onSubmit={handleAuthSubmit} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
              <div>
                <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "4px" }}>
                  Editor Username
                </label>
                <input
                  type="text"
                  required
                  autoComplete="username"
                  placeholder="e.g. dosen_upi"
                  value={authForm.username}
                  onChange={(e) => setAuthForm({ ...authForm, username: e.target.value })}
                  style={{ width: "100%" }}
                />
              </div>

              <div>
                <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "4px" }}>
                  Password
                </label>
                <input
                  type="password"
                  required
                  minLength={4}
                  autoComplete={authMode === "register" ? "new-password" : "current-password"}
                  placeholder="Minimum 4 characters"
                  value={authForm.password}
                  onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
                  style={{ width: "100%" }}
                />
              </div>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={authLoading}
                style={{ width: "100%", padding: "9px", marginTop: "4px" }}
              >
                {authLoading
                  ? authMode === "register"
                    ? "Registering..."
                    : "Signing in..."
                  : authMode === "register"
                  ? "Register & Enter Desk"
                  : "Sign In"}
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
              <div className="card" style={{ textAlign: "center", color: "var(--muted)", padding: "22px" }}>
                Loading your manuscript registry...
              </div>
            ) : manuscripts.length === 0 ? (
              <div className="card" style={{ textAlign: "center", color: "var(--muted)", padding: "24px" }}>
                No manuscripts in your desk yet. Upload a .docx or .pdf manuscript above to start Round 1.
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
          </>
        )}
      </main>
    </div>
  );
}
