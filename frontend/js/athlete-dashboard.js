/* ================================================================
   athlete-dashboard.js
   Endpoints: /api/athlete/<id>/analysis, /api/athlete/<id>/weekly,
              /api/chat  (POST {query, athlete_id})
   Features: gauges, biometric form, analysis panel, chatbot
   ================================================================ */

const API = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "http://localhost:5001";

// Determine athlete_id from session (athletes 1, 2, 3 map to users)
function getAthleteId() {
  const raw = localStorage.getItem("athleteiq_user");
  if (!raw) return 1;
  const user = JSON.parse(raw);
  // Use stored athlete_id, or default to 1
  return user.athlete_id || user.id || 1;
}

function guardRole() {
  const raw = localStorage.getItem("athleteiq_user");
  if (!raw) { window.location.href = "./login.html"; return false; }
  return true;
}

// ── Color helpers ─────────────────────────────────────────────────
function fatigueColor(v) { return v >= 10 ? "#ef4444" : v >= 6 ? "#f59e0b" : "#10b981"; }
function readinessColor(v) { return v >= 75 ? "#10b981" : v >= 50 ? "#f59e0b" : "#ef4444"; }
function riskColor(v) { return v >= 60 ? "#ef4444" : v >= 35 ? "#f59e0b" : "#10b981"; }

// ── Build gauge HTML (SVG ring) ────────────────────
function gauge(value, max, label, color) {
  const pct = Math.min(100, Math.round((value / max) * 100));
  return `
    <div class="metric" style="padding: 20px;">
      <div style="position:relative;width:80px;height:80px;margin:0 auto;">
        <svg width="80" height="80" viewBox="0 0 80 80">
          <circle cx="40" cy="40" r="34" fill="none" stroke="rgba(255,255,255,0.05)" stroke-width="8"/>
          <circle cx="40" cy="40" r="34" fill="none" stroke="${color}" stroke-width="8"
            stroke-dasharray="${2 * Math.PI * 34}" stroke-dashoffset="${2 * Math.PI * 34 * (1 - pct / 100)}"
            stroke-linecap="round" transform="rotate(-90 40 40)"
            style="transition:stroke-dashoffset 1s cubic-bezier(0.4, 0, 0.2, 1);"/>
        </svg>
        <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-size:1.1rem;font-weight:800;color:var(--text);">${value}</div>
      </div>
      <div class="label" style="margin-top:12px;font-size:0.85rem;">${label}</div>
    </div>`;
}

// ── Load athlete analysis from API ────────────────────────────────
async function loadAnalysis(athleteId, overrideMetrics) {
  const loadingCard = document.getElementById("loading-card");
  loadingCard.classList.remove("hidden");
  loadingCard.innerHTML = `
    <div class="loading-pulse">
      <i class="fa-solid fa-spinner fa-spin"></i>
      <span>Loading your analysis…</span>
    </div>`;

  // Hide results sections while loading
  ["status-card", "analysis-card", "weekly-card", "chatbot-card"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  });

  try {
    let url = `${API}/api/athlete/${athleteId}/analysis`;
    let fetchOpts = { method: "GET" };

    if (overrideMetrics) {
      url = `${API}/api/athlete/${athleteId}/analysis`;
      fetchOpts = {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(overrideMetrics)
      };
    }

    const [aRes, wRes] = await Promise.all([
      fetch(url, fetchOpts),
      fetch(`${API}/api/athlete/${athleteId}/weekly`)
    ]);

    const analysis = aRes.ok ? await aRes.json() : await (await fetch(`${API}/api/athlete/${athleteId}/analysis`)).json();
    const weekly = wRes.ok ? await wRes.json() : { dates: [], fatigue_scores: [], readiness_scores: [], daily_steps: [] };

    loadingCard.classList.add("hidden");
    renderStatus(analysis, athleteId);
    renderAnalysis(analysis);
    renderWeekly(weekly);
    document.getElementById("chatbot-card").classList.remove("hidden");

  } catch (err) {
    loadingCard.innerHTML = `
      <div style="color:var(--danger);padding:24px;text-align:center;">
        <i class="fa-solid fa-triangle-exclamation" style="font-size:2rem;margin-bottom:12px;"></i>
        <div><strong>Backend unreachable</strong></div>
        <div class="muted" style="font-size:0.85rem;margin-top:4px;">${err.message}</div>
      </div>`;
  }
}

// ── Panel 1: Present Status (gauges) ─────────────────────────────
function renderStatus(a, athleteId) {
  const m = a.metrics;
  const card = document.getElementById("status-card");
  card.classList.remove("hidden");
  card.innerHTML = `
    <div style="display:flex;align-items:center;gap:16px;margin-bottom:24px;">
      <div style="width:48px;height:48px;background:rgba(99,102,241,0.1);border-radius:12px;display:flex;align-items:center;justify-content:center;color:var(--primary);">
        <i class="fa-solid fa-user-ninja" style="font-size:1.5rem;"></i>
      </div>
      <div>
        <h2 style="margin:0;font-size:1.5rem;">${a.name}</h2>
        <span class="muted" style="font-size:0.95rem;">Last updated: ${a.date}</span>
      </div>
    </div>
    <div class="metrics-grid">
      ${gauge(m.fatigue_score, 14, "Fatigue Score", fatigueColor(m.fatigue_score))}
      ${gauge(m.readiness_score, 100, "Readiness %", readinessColor(m.readiness_score))}
      ${gauge(m.injury_risk_pct, 100, "Injury Risk %", riskColor(m.injury_risk_pct))}
      <div class="metric" style="padding: 20px; display:flex;flex-direction:column;justify-content:center;align-items:center;">
        <i class="fa-solid fa-moon" style="font-size:1.8rem;color:var(--primary);margin-bottom:8px;"></i>
        <div style="font-size:1.5rem;font-weight:800;">${m.sleep_hours}h</div>
        <div class="label" style="font-size:0.85rem;margin-top:4px;">Sleep Recovery</div>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(120px, 1fr));gap:12px;margin-top:20px;">
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">STRESS</div>
        <div style="font-weight:800;font-size:1.1rem;color:var(--warning);">${m.stress_level}/10</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">HYDRATION</div>
        <div style="font-weight:800;font-size:1.1rem;color:var(--primary);">${m.hydration_level}L</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">STEPS</div>
        <div style="font-weight:800;font-size:1.1rem;">${Number(m.daily_steps).toLocaleString()}</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">CALORIES</div>
        <div style="font-weight:800;font-size:1.1rem;color:var(--success);">${m.calories_burned}</div>
      </div>
    </div>`;
}

// ── Panel 2: Analysis & Recommendation ───────────────────────────
function renderAnalysis(a) {
  const card = document.getElementById("analysis-card");
  card.classList.remove("hidden");
  const rec = a.final_recommendation || "Recovery";
  const recCl = recommendationClass(rec);
  const ag = a.agents || {};

  card.innerHTML = `
    <h3 style="margin-top:0;">
      <i class="fa-solid fa-robot" style="color:var(--primary);margin-right:8px;"></i>
      AI Analysis & Recommendation
    </h3>
    <div class="recommendation-card" style="background:rgba(99,102,241,0.05);border-radius:12px;padding:24px;margin-bottom:20px;border:1px solid var(--border);">
      <div style="font-size:0.85rem;color:var(--muted);font-weight:600;text-transform:uppercase;letter-spacing:1px;">Today's Training Plan</div>
      <div class="recommendation-large ${recCl}" style="margin:8px 0;">${rec}</div>
      <div class="muted" style="font-size:1.05rem;line-height:1.6;">${ag.goal?.reasoning || ""}</div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(200px, 1fr));gap:12px;margin-bottom:20px;">
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:16px;border:1px solid var(--border);">
        <div style="font-weight:700;color:var(--primary);font-size:0.95rem;text-transform:uppercase;margin-bottom:8px;">
          <i class="fa-solid fa-bolt"></i> Reflex Check
        </div>
        <div style="font-size:1.05rem;font-weight:600;">${ag.reflex?.base_decision || "-"}</div>
        ${ag.reflex?.safety_warnings?.length
      ? `<div style="color:var(--warning);font-size:0.85rem;margin-top:8px;"><i class="fa-solid fa-triangle-exclamation"></i> ${ag.reflex.safety_warnings[0]}</div>`
      : `<div style="color:var(--success);font-size:0.85rem;margin-top:8px;"><i class="fa-solid fa-circle-check"></i> Safe baseline</div>`}
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:16px;border:1px solid var(--border);">
        <div style="font-weight:700;color:#8b5cf6;font-size:0.95rem;text-transform:uppercase;margin-bottom:8px;">
          <i class="fa-solid fa-chart-line"></i> Utility Score
        </div>
        <div style="font-size:1.2rem;font-weight:800;">EU: ${(ag.utility?.expected_utility || 0).toFixed(1)}</div>
        <div style="font-size:0.85rem;color:var(--muted);margin-top:4px;">${ag.utility?.recommended_intensity || "-"} Intensity</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:16px;border:1px solid var(--border);">
        <div style="font-weight:700;color:var(--success);font-size:0.95rem;text-transform:uppercase;margin-bottom:8px;">
          <i class="fa-solid fa-trophy"></i> Reward Forecast
        </div>
        <div style="font-size:1.5rem;font-weight:800;color:var(--success);">${(ag.reward?.score || 0).toFixed(1)}</div>
        <div style="font-size:0.85rem;color:var(--muted);margin-top:4px;">${(ag.reward?.explanation || "").substring(0, 60)}…</div>
      </div>
    </div>
    <div style="background:rgba(0,0,0,0.2);border-radius:12px;padding:16px;border:1px solid var(--border);">
      <div style="font-weight:700;margin-bottom:12px;font-size:0.95rem;color:var(--muted);text-transform:uppercase;">
        <i class="fa-solid fa-utensils"></i> Nutrition Guidance
      </div>
      <div style="display:grid;gap:8px;">
        ${(a.nutrition_tips || []).map(t => `
          <div style="font-size:1rem;display:flex;gap:10px;align-items:flex-start;">
            <i class="fa-solid fa-check" style="color:var(--success);margin-top:4px;font-size:0.85rem;"></i>
            <span>${t}</span>
          </div>`).join("")}
      </div>
    </div>`;
}

// ── Panel 3: Weekly Trend ─────────────────────────────────────────
function renderWeekly(w) {
  const card = document.getElementById("weekly-card");
  card.classList.remove("hidden");
  const dates = w.dates || [];
  const fat = w.fatigue_scores || [];
  const read = w.readiness_scores || [];
  const steps = w.daily_steps || [];
  const maxS = Math.max(...steps, 1);

  card.innerHTML = `
    <h3 style="margin-top:0;">
      <i class="fa-solid fa-calendar-week" style="color:var(--primary);margin-right:8px;"></i>
      7-Day Activity & Trends
    </h3>
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(250px, 1fr));gap:24px;margin-bottom:24px;">
      <div>
        <div style="font-size:0.95rem;font-weight:700;margin-bottom:12px;color:var(--muted);text-transform:uppercase;">Fatigue Trend</div>
        <div style="display:flex;align-items:flex-end;gap:6px;height:100px;background:rgba(255,255,255,0.02);padding:10px;border-radius:12px;">
          ${fat.map((f, i) => `
            <div style="flex:1;display:flex;flex-direction:column;align-items:center;height:100%;">
              <div style="flex:1;display:flex;align-items:flex-end;width:100%;">
                <div style="width:100%;height:${Math.max(5, (f / 14) * 100)}%;background:${fatigueColor(f)};border-radius:4px;transition:all 0.5s;"></div>
              </div>
              <div style="font-size:0.75rem;color:var(--muted);margin-top:6px;">${(dates[i] || "").slice(5)}</div>
            </div>`).join("")}
        </div>
      </div>
      <div>
        <div style="font-size:0.95rem;font-weight:700;margin-bottom:12px;color:var(--muted);text-transform:uppercase;">Readiness Trend</div>
        <div style="display:flex;align-items:flex-end;gap:6px;height:100px;background:rgba(255,255,255,0.02);padding:10px;border-radius:12px;">
          ${read.map((r, i) => `
            <div style="flex:1;display:flex;flex-direction:column;align-items:center;height:100%;">
              <div style="flex:1;display:flex;align-items:flex-end;width:100%;">
                <div style="width:100%;height:${Math.max(5, (r / 100) * 100)}%;background:${readinessColor(r)};border-radius:4px;transition:all 0.5s;"></div>
              </div>
              <div style="font-size:0.75rem;color:var(--muted);margin-top:6px;">${(dates[i] || "").slice(5)}</div>
            </div>`).join("")}
        </div>
      </div>
    </div>
    <div style="margin-bottom:24px;">
      <div style="font-size:0.95rem;font-weight:700;margin-bottom:12px;color:var(--muted);text-transform:uppercase;">Step Count History</div>
      <div style="display:flex;align-items:flex-end;gap:6px;height:80px;background:rgba(255,255,255,0.02);padding:10px;border-radius:12px;">
        ${steps.map((s, i) => `
          <div style="flex:1;display:flex;flex-direction:column;align-items:center;height:100%;">
            <div style="flex:1;display:flex;align-items:flex-end;width:100%;">
              <div style="width:100%;height:${Math.max(5, (s / maxS) * 100)}%;background:var(--primary);border-radius:4px;opacity:0.8;"></div>
            </div>
            <div style="font-size:0.75rem;color:var(--muted);margin-top:6px;">${(s / 1000).toFixed(1)}k</div>
          </div>`).join("")}
      </div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(140px, 1fr));gap:12px;">
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">AVG FATIGUE</div>
        <div style="font-weight:800;font-size:1.3rem;color:${fatigueColor(w.summary?.avg_fatigue || 0)};">${w.summary?.avg_fatigue}</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">AVG READINESS</div>
        <div style="font-weight:800;font-size:1.3rem;color:${readinessColor(w.summary?.avg_readiness || 0)};">${w.summary?.avg_readiness}%</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">TOTAL CAL</div>
        <div style="font-weight:800;font-size:1.3rem;color:var(--success);">${w.summary?.total_calories}</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border-radius:12px;padding:12px;text-align:center;border:1px solid var(--border);">
        <div class="muted" style="font-size:0.85rem;font-weight:600;margin-bottom:4px;">TOTAL STEPS</div>
        <div style="font-weight:800;font-size:1.3rem;">${Number(w.summary?.total_steps || 0).toLocaleString()}</div>
      </div>
    </div>`;
}

// ── Panel 4: Chatbot ──────────────────────────────────────────────
let chatAthleteId = 1;
const chatFeed = document.getElementById("chat-feed");
const chatInput = document.getElementById("chat-input");
const chatSend = document.getElementById("chat-send");
const chatClear = document.getElementById("chat-clear");
const chatHistory = [];
const MAX_CHAT_HISTORY_MESSAGES = 10;
const MAX_CHAT_HISTORY_MESSAGE_CHARS = 4000;
const MAX_CHAT_HISTORY_TOTAL_CHARS = 16000;
let chatBusy = false;
let chatConversationVersion = 0;

function rememberChatMessage(role, content) {
  if (role !== "user" && role !== "assistant") return;
  chatHistory.push({ role, content: String(content).slice(-MAX_CHAT_HISTORY_MESSAGE_CHARS) });
  while (chatHistory.length > MAX_CHAT_HISTORY_MESSAGES) chatHistory.shift();
  let totalChars = chatHistory.reduce((total, message) => total + message.content.length, 0);
  while (totalChars > MAX_CHAT_HISTORY_TOTAL_CHARS && chatHistory.length) {
    totalChars -= chatHistory.shift().content.length;
  }
}

function clearChatConversation(message = "Conversation cleared. Ask a new question about your data.") {
  chatHistory.length = 0;
  chatConversationVersion += 1;
  chatFeed.innerHTML = "";
  addMsg("bot", message);
}

function addMsg(role, text) {
  const div = document.createElement("div");
  div.className = `chat-msg ${role === "user" ? "chat-user" : "chat-bot"}`;
  div.textContent = text;
  div.style.whiteSpace = "pre-wrap";
  chatFeed.appendChild(div);
  chatFeed.scrollTop = chatFeed.scrollHeight;
  return div;
}

async function sendChat() {
  const q = chatInput.value.trim();
  if (!q || chatBusy) return;
  chatBusy = true;
  chatSend.disabled = true;
  chatClear.disabled = true;
  const requestVersion = chatConversationVersion;
  const requestAthleteId = chatAthleteId;
  const history = chatHistory.map(message => ({ ...message }));
  addMsg("user", q);
  chatInput.value = "";
  const typing = addMsg("bot", "Thinking…");
  try {
    const res = await fetch(`${API}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: q, athlete_id: requestAthleteId, history })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    const responseText = data.response || "I'm sorry, I couldn't generate a response.";
    typing.textContent = responseText;
    if (requestVersion === chatConversationVersion) {
      rememberChatMessage("user", q);
      rememberChatMessage("assistant", responseText);
    }
  } catch (err) {
    const errorText = `Chat unavailable: ${err.message}`;
    typing.textContent = `Chat unavailable: ${err.message}`;
    if (requestVersion === chatConversationVersion) {
      rememberChatMessage("user", q);
      rememberChatMessage("assistant", errorText);
    }
  } finally {
    chatBusy = false;
    chatSend.disabled = false;
    chatClear.disabled = false;
  }
}

// ── Biometric log form submission ────────────────────────────────
document.getElementById("log-form")?.addEventListener("submit", async e => {
  e.preventDefault();
  const athleteId = getAthleteId();
  const val = id => {
    const raw = document.getElementById(id)?.value;
    return raw === undefined || raw === "" ? null : parseFloat(raw);
  };
  const overrides = {
    hours_sleep: val("f-sleep"),
    avg_heart_rate: val("f-hr"),
    stress_level: val("f-stress"),
    hydration_level: val("f-hydration"),
    intensity: document.getElementById("f-intensity")?.value || "Medium"
  };
  const restingHeartRate = val("f-rhr");
  const dailySteps = val("f-steps");
  if (restingHeartRate !== null) overrides.resting_heart_rate = restingHeartRate;
  if (dailySteps !== null) overrides.daily_steps = dailySteps;
  const btn = e.target.querySelector("button[type=submit]");
  const originalHtml = btn.innerHTML;
  btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Recalculating…`;
  btn.disabled = true;
  await loadAnalysis(athleteId, overrides);
  btn.innerHTML = originalHtml;
  btn.disabled = false;
});

// ── Event listeners ───────────────────────────────────────────────
document.getElementById("refresh-btn").addEventListener("click", () => {
  const aid = getAthleteId();
  loadAnalysis(aid, null);
});
document.getElementById("logout-btn").addEventListener("click", () => {
  localStorage.removeItem("athleteiq_user");
  window.location.href = "./login.html";
});
chatSend?.addEventListener("click", sendChat);
chatClear?.addEventListener("click", () => clearChatConversation());
chatInput?.addEventListener("keydown", e => { if (e.key === "Enter") sendChat(); });

// ── Boot ──────────────────────────────────────────────────────────
if (guardRole()) {
  chatAthleteId = getAthleteId();
  addMsg("bot", `Hi! I'm your **AI sports coach**. I've analyzed your recent biometrics. Ask me about your fatigue, readiness, or how to optimize your training today!`);
  loadAnalysis(chatAthleteId, null);
}
