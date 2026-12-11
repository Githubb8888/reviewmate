const API_BASE = import.meta.env.VITE_API_URL || "/api";

function getAuthHeaders() {
  const token = localStorage.getItem("rm_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function loginUser(username, password) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Invalid credentials");
  }
  return res.json();
}

export async function registerUser(username, password) {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Registration failed");
  }
  return res.json();
}

export async function checkHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error("Database offline");
  return res.json();
}

export async function fetchPresets() {
  const res = await fetch(`${API_BASE}/presets`, {
    headers: { ...getAuthHeaders() },
  });
  if (!res.ok) throw new Error("Failed to load journal presets");
  return res.json();
}

export async function fetchCslStyles() {
  const res = await fetch(`${API_BASE}/csl-styles`, {
    headers: { ...getAuthHeaders() },
  });
  if (!res.ok) throw new Error("Failed to load CSL styles");
  return res.json();
}

export async function fetchCslPreview(filename) {
  const res = await fetch(
    `${API_BASE}/csl-preview?filename=${encodeURIComponent(filename)}`,
    { headers: { ...getAuthHeaders() } }
  );
  if (!res.ok) return { example: "" };
  return res.json();
}

export async function auditManuscript(
  file,
  presetId,
  manuscriptId = null,
  cslFile = ""
) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("preset_id", presetId);
  if (manuscriptId) formData.append("manuscript_id", manuscriptId);
  if (cslFile) formData.append("csl_file", cslFile);

  const res = await fetch(`${API_BASE}/audit`, {
    method: "POST",
    headers: { ...getAuthHeaders() },
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Manuscript audit failed");
  }
  return res.json();
}

export async function fetchManuscripts(page = 1, pageSize = 10) {
  const res = await fetch(
    `${API_BASE}/manuscripts?page=${page}&page_size=${pageSize}`,
    { headers: { ...getAuthHeaders() } }
  );
  if (!res.ok) throw new Error("Failed to fetch manuscript registry");
  const total = Number(res.headers.get("X-Total-Count") || 0);
  const items = await res.json();
  return { items, total: total || items.length };
}

export async function saveDecision(manuscriptId, status, reviewerNotes) {
  const res = await fetch(`${API_BASE}/manuscripts/${manuscriptId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ status, reviewer_notes: reviewerNotes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to save editorial decision");
  }
  return res.json();
}

export async function deleteManuscript(manuscriptId) {
  const res = await fetch(`${API_BASE}/manuscripts/${manuscriptId}`, {
    method: "DELETE",
    headers: { ...getAuthHeaders() },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to delete manuscript record");
  }
  return res.json();
}