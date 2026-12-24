const API_BASE = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "";

function apiUrl(path) {
  return `${API_BASE}${path}`;
}

async function fetchJson(path, options = {}) {
  const response = await fetch(apiUrl(path), {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed with status ${response.status}`);
  }
  return response.json();
}

async function fetchJsonWithFallback(path, requestCandidates) {
  let lastError = null;
  for (const candidate of requestCandidates) {
    try {
      return await fetchJson(path, candidate);
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError || new Error("All request attempts failed.");
}

function recommendationType(text = "") {
  const normalized = String(text).toLowerCase();
  if (normalized.includes("high")) return "high";
  if (normalized.includes("moderate")) return "moderate";
  return "recovery";
}

function recommendationClass(text = "") {
  const t = recommendationType(text);
  if (t === "high") return "recommendation-high";
  if (t === "moderate") return "recommendation-moderate";
  return "recommendation-recovery";
}

function recommendationPillClass(text = "") {
  const t = recommendationType(text);
  if (t === "high") return "pill-high";
  if (t === "moderate") return "pill-moderate";
  return "pill-recovery";
}
