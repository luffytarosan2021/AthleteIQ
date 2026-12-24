/* ================================================================
   coach-dashboard.js — Coach Dashboard Logic
   Uses api_server.py endpoints: /api/athletes, /api/athlete/<id>/analysis,
   /api/athlete/<id>/weekly, /api/chat
   ================================================================ */

const API = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "http://localhost:5001";

let selectedAthleteId = null;
let allAthletes = [];

// ── Session guard ─────────────────────────────────────────────────
function getSessionUser() {
  const raw = localStorage.getItem("athleteiq_user");
  return raw ? JSON.parse(raw) : null;
}

function guardRole() {
  const user = getSessionUser();
  if (!user) {
    window.location.href = "./login.html";
    return false;
  }
  return true;
}

// ── Helpers ───────────────────────────────────────────────────────
function riskColor(pct) {
  if (pct >= 60) return "#ef4444";
  if (pct >= 35) return "#f59e0b";
  return "#10b981";
}

function readinessColor(score) {
  if (score >= 75) return "#10b981";
  if (score >= 50) return "#f59e0b";
  return "#ef4444";
}

function fatigueColor(score) {
  if (score >= 10) return "#ef4444";
  if (score >= 6) return "#f59e0b";
  return "#10b981";
}

// ── Load athlete list ─────────────────────────────────────────────
async function loadAthletes() {
  const state = document.getElementById("team-state");
  const wrap = document.getElementById("team-table-wrap");
  state.classList.remove("hidden");
  wrap.classList.add("hidden");
  state.innerHTML = `
    <div class="loading-pulse">
      <i class="fa-solid fa-spinner fa-spin"></i>
      <span>Loading team data from CSV…</span>
    </div>`;

  try {
    const res = await fetch(`${API}/api/athletes`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    allAthletes = data.athletes || [];
    renderTeamTable(allAthletes);
    if (allAthletes.length > 0) selectAthlete(allAthletes[0].id);
  } catch (err) {
    state.innerHTML = `
      <div style="color:var(--danger);padding:24px;text-align:center;">
        <i class="fa-solid fa-circle-xmark" style="font-size:2.5rem;margin-bottom:12px;"></i>
        <div><strong>Cannot connect to backend</strong></div>
        <div class="muted" style="font-size:0.85rem;margin-top:4px;">${err.message}</div>
        <div class="muted" style="font-size:0.8rem;margin-top:16px;">Run: <code>python3 api_server.py</code></div>
      </div>`;
  }
}

function renderTeamTable(athletes) {
  const state = document.getElementById("team-state");
  const wrap = document.getElementById("team-table-wrap");
  const body = document.getElementById("team-body");

  state.classList.add("hidden");
  wrap.classList.remove("hidden");

  body.innerHTML = athletes.map(a => {
    const pillClass = a.readiness_score >= 75 ? "pill-high" : a.readiness_score >= 50 ? "pill-moderate" : "pill-recovery";
    const riskCls = a.injury_risk_pct >= 60 ? "pill-recovery" : a.injury_risk_pct >= 35 ? "pill-moderate" : "pill-high";
    return `
      <tr>
        <td>
          <div style="font-weight:700;color:var(--text);font-size:1.05rem;">${a.name}</div>
          <div class="muted" style="font-size:0.85rem;text-transform:uppercase;letter-spacing:0.5px;">${a.sport}</div>
        </td>
        <td><span class="pill ${pillClass}">Readiness: ${a.readiness_score}%</span></td>
        <td style="color:${riskColor(a.injury_risk_pct)};font-weight:800;font-size:1.1rem;">${a.injury_risk_pct}%</td>
        <td style="font-weight:800;color:${fatigueColor(a.fatigue_score)};font-size:1.1rem;">${a.fatigue_score}</td>
        <td><span class="pill ${riskCls}">${a.readiness_label}</span></td>
        <td><button class="btn btn-ghost" onclick="selectAthlete(${a.id})" style="padding:6px 12px;font-size:0.95rem;"><i class="fa-solid fa-chart-simple"></i> View</button></td>
      </tr>`;
  }).join("");
}

// ── Select individual athlete ─────────────────────────────────────
async function selectAthlete(athleteId) {
  if (selectedAthleteId !== null && selectedAthleteId !== athleteId) {
    clearChatConversation("Conversation cleared because the selected athlete changed.");
  }
  selectedAthleteId = athleteId;
  const detail = document.getElementById("athlete-detail");
  const summary = document.getElementById("agents-summary");
  detail.classList.remove("hidden");
  summary.classList.remove("hidden");
  detail.innerHTML = `
    <div class="loading-pulse">
      <i class="fa-solid fa-spinner fa-spin"></i>
      <span>Loading analysis for Athlete ${athleteId}…</span>
    </div>`;
  summary.innerHTML = "";

  const goal = document.getElementById("goal-select")?.value || "general_fitness";
  const riskType = document.getElementById("risk-type-select")?.value || "risk_neutral";

  try {
    const [analysisRes, weeklyRes] = await Promise.all([
      fetch(`${API}/api/athlete/${athleteId}/analysis?goal=${goal}&risk_type=${riskType}`),
      fetch(`${API}/api/athlete/${athleteId}/weekly`)
    ]);

    if (!analysisRes.ok) throw new Error(`Analysis HTTP ${analysisRes.status}`);
    if (!weeklyRes.ok) throw new Error(`Weekly HTTP ${weeklyRes.status}`);

    const analysis = await analysisRes.json();
    const weekly = await weeklyRes.json();

    renderAthleteDetail(analysis);
    renderAgentsSummary(analysis);
    renderWeeklyCharts(weekly);
  } catch (err) {
    detail.innerHTML = `
      <div style="color:var(--danger);padding:24px;text-align:center;">
        <i class="fa-solid fa-circle-exclamation" style="font-size:2rem;margin-bottom:8px;"></i>
        <div>${err.message}</div>
      </div>`;
  }
}

// ── Render athlete detail panel ───────────────────────────────────
function renderAthleteDetail(a) {
  const m = a.metrics;
  const detail = document.getElementById("athlete-detail");
  const recDecision = a.final_recommendation || "Recovery";
  const recClass = recommendationClass(recDecision);

  detail.innerHTML = `
    <div style="display:flex;align-items:center;gap:16px;margin-bottom:24px;flex-wrap:wrap;">
      <div style="width:56px;height:56px;background:rgba(99,102,241,0.1);border-radius:14px;display:flex;align-items:center;justify-content:center;color:var(--primary);">
        <i class="fa-solid fa-user-tie" style="font-size:1.8rem;"></i>
      </div>
      <div>
        <h2 style="margin:0;font-size:1.5rem;">${a.name}</h2>
        <span class="muted" style="font-size:0.95rem;">Reference Date: ${a.date}</span>
      </div>
      <div style="margin-left:auto;display:flex;gap:8px;">
        <div class="field" style="margin-bottom:0;">
          <select id="goal-select" onchange="selectAthlete(${a.athlete_id})" style="padding:8px 12px;font-size:0.95rem;">
            <option value="general_fitness">General Fitness</option>
            <option value="build_endurance">Build Endurance</option>
            <option value="build_strength">Build Strength</option>
            <option value="lose_weight">Lose Weight</option>
            <option value="competition_prep">Competition Prep</option>
          </select>
        </div>
        <div class="field" style="margin-bottom:0;">
          <select id="risk-type-select" onchange="selectAthlete(${a.athlete_id})" style="padding:8px 12px;font-size:0.95rem;">
            <option value="risk_neutral">Risk Neutral</option>
            <option value="risk_averse">Risk Averse</option>
            <option value="risk_seeking">Risk Seeking</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Metric Gauges -->
    <div class="metrics-grid" style="grid-template-columns:repeat(auto-fit, minmax(180px, 1fr));gap:16px;margin-bottom:24px;">
      <div class="metric">
        <div style="position:relative;width:70px;height:70px;margin:0 auto;">
           <svg width="70" height="70" viewBox="0 0 70 70">
             <circle cx="35" cy="35" r="30" fill="none" stroke="rgba(255,255,255,0.05)" stroke-width="6"/>
             <circle cx="35" cy="35" r="30" fill="none" stroke="${fatigueColor(m.fatigue_score)}" stroke-width="6"
               stroke-dasharray="${2 * Math.PI * 30}" stroke-dashoffset="${2 * Math.PI * 30 * (1 - m.fatigue_score / 14)}"
               stroke-linecap="round" transform="rotate(-90 35 35)"/>
           </svg>
           <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-weight:800;font-size:1.1rem;">${m.fatigue_score}</div>
        </div>
        <div class="label" style="margin-top:10px;font-size:0.85rem;">Fatigue /14</div>
      </div>
      <div class="metric">
        <div style="position:relative;width:70px;height:70px;margin:0 auto;">
           <svg width="70" height="70" viewBox="0 0 70 70">
             <circle cx="35" cy="35" r="30" fill="none" stroke="rgba(255,255,255,0.05)" stroke-width="6"/>
             <circle cx="35" cy="35" r="30" fill="none" stroke="${readinessColor(m.readiness_score)}" stroke-width="6"
               stroke-dasharray="${2 * Math.PI * 30}" stroke-dashoffset="${2 * Math.PI * 30 * (1 - m.readiness_score / 100)}"
               stroke-linecap="round" transform="rotate(-90 35 35)"/>
           </svg>
           <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-weight:800;font-size:1.1rem;">${m.readiness_score}%</div>
        </div>
        <div class="label" style="margin-top:10px;font-size:0.85rem;">Readiness</div>
      </div>
      <div class="metric">
        <div style="position:relative;width:70px;height:70px;margin:0 auto;">
           <svg width="70" height="70" viewBox="0 0 70 70">
             <circle cx="35" cy="35" r="30" fill="none" stroke="rgba(255,255,255,0.05)" stroke-width="6"/>
             <circle cx="35" cy="35" r="30" fill="none" stroke="${riskColor(m.injury_risk_pct)}" stroke-width="6"
               stroke-dasharray="${2 * Math.PI * 30}" stroke-dashoffset="${2 * Math.PI * 30 * (1 - m.injury_risk_pct / 100)}"
               stroke-linecap="round" transform="rotate(-90 35 35)"/>
           </svg>
           <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-weight:800;font-size:1.1rem;">${m.injury_risk_pct}%</div>
        </div>
        <div class="label" style="margin-top:10px;font-size:0.85rem;">Injury Risk</div>
      </div>
      <div class="metric" style="display:flex;flex-direction:column;justify-content:center;align-items:center;">
        <i class="fa-solid fa-moon" style="font-size:1.8rem;color:var(--primary);margin-bottom:4px;"></i>
        <div style="font-size:1.5rem;font-weight:800;">${m.sleep_hours}h</div>
        <div class="label" style="font-size:0.85rem;">Sleep</div>
      </div>
    </div>

    <!-- Recommendation Banner -->
    <div class="recommendation-card" style="background:rgba(99,102,241,0.05);border-radius:12px;padding:20px;margin-bottom:24px;border:1px solid var(--border);">
      <div style="font-size:0.95rem;color:var(--muted);font-weight:700;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px;">
        <i class="fa-solid fa-robot"></i> AI Master Recommendation
      </div>
      <div class="recommendation-large ${recClass}" style="font-size:1.5rem;font-weight:900;margin:4px 0;">${recDecision}</div>
      <div class="muted" style="margin-top:8px;font-size:1.05rem;line-height:1.5;">${a.agents?.goal?.reasoning || ""}</div>
    </div>

    <!-- Vitals Strip -->
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(100px, 1fr));gap:12px;margin-bottom:24px;">
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:10px;padding:12px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Stress</div>
        <div style="font-weight:800;font-size:1.2rem;color:var(--warning);">${m.stress_level}/10</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:10px;padding:12px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Hydration</div>
        <div style="font-weight:800;font-size:1.2rem;color:var(--primary);">${m.hydration_level}L</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:10px;padding:12px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Steps</div>
        <div style="font-weight:800;font-size:1.2rem;">${Number(m.daily_steps).toLocaleString()}</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:10px;padding:12px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">HR (Avg)</div>
        <div style="font-weight:800;font-size:1.2rem;">${m.heart_rate} <span style="font-size:0.85rem;font-weight:400;">bpm</span></div>
      </div>
    </div>

    <!-- Nutrition Tips -->
    <div style="background:rgba(0,0,0,0.2);border:1px solid var(--border);border-radius:12px;padding:16px;">
      <div style="font-weight:700;margin-bottom:12px;font-size:0.95rem;color:var(--muted);text-transform:uppercase;">
        <i class="fa-solid fa-utensils"></i> Nutrition Strategy
      </div>
      <div style="display:grid;gap:8px;">
        ${(a.nutrition_tips || []).map(t => `
          <div style="font-size:1rem;display:flex;gap:10px;">
            <i class="fa-solid fa-circle-check" style="color:var(--success);margin-top:4px;font-size:0.85rem;"></i>
            <span>${t}</span>
          </div>`).join("")}
      </div>
    </div>
  `;
}

// ── Render agents pipeline summary ────────────────────────────────
function renderAgentsSummary(a) {
  const container = document.getElementById("agents-summary");
  const ag = a.agents;

  container.innerHTML = `
    <h3 style="margin-top:0;margin-bottom:20px;">
      <i class="fa-solid fa-microchip" style="color:var(--primary);margin-right:8px;"></i>
      Agentic Decision Pipeline — ${a.name}
    </h3>
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(280px, 1fr));gap:16px;">
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:12px;padding:16px;">
        <div style="font-weight:800;margin-bottom:10px;color:var(--primary);font-size:0.95rem;text-transform:uppercase;letter-spacing:1px;">Reflex Agent</div>
        <div style="font-size:1.05rem;">Decision: <strong>${ag.reflex?.base_decision}</strong></div>
        ${ag.reflex?.safety_warnings?.length ? `<div style="color:var(--warning);font-size:0.85rem;margin-top:8px;"><i class="fa-solid fa-triangle-exclamation"></i> ${ag.reflex.safety_warnings.join(", ")}</div>` : `<div style="color:var(--success);font-size:0.85rem;margin-top:8px;"><i class="fa-solid fa-shield-check"></i> Baseline Safe</div>`}
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:12px;padding:16px;">
        <div style="font-weight:800;margin-bottom:10px;color:#8b5cf6;font-size:0.95rem;text-transform:uppercase;letter-spacing:1px;">Goal Agent</div>
        <div style="font-size:1.05rem;">Decision: <strong>${ag.goal?.decision}</strong></div>
        <div class="muted" style="font-size:0.9rem;margin-top:8px;line-height:1.4;">${ag.goal?.reasoning}</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:12px;padding:16px;">
        <div style="font-weight:800;margin-bottom:10px;color:#0ea5e9;font-size:0.95rem;text-transform:uppercase;letter-spacing:1px;">Utility Agent</div>
        <div style="font-size:1.05rem;display:flex;justify-content:space-between;"><span>EU Score:</span> <strong>${ag.utility?.expected_utility?.toFixed(1)}</strong></div>
        <div style="font-size:1.05rem;display:flex;justify-content:space-between;margin-top:4px;"><span>Recommended:</span> <strong>${ag.utility?.recommended_intensity}</strong></div>
        <div class="muted" style="font-size:0.85rem;margin-top:8px;font-style:italic;">"${ag.utility?.explanation || ""}"</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:12px;padding:16px;">
        <div style="font-weight:800;margin-bottom:10px;color:var(--warning);font-size:0.95rem;text-transform:uppercase;letter-spacing:1px;">Risk Personalization</div>
        <div style="font-size:1.05rem;">Attitude: <strong>${ag.risk_attitude?.type}</strong></div>
        <div style="font-size:0.95rem;margin-top:8px;color:var(--text);opacity:0.9;">${ag.risk_attitude?.updated_recommendation}</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:12px;padding:16px;">
        <div style="font-weight:800;margin-bottom:10px;color:var(--success);font-size:0.95rem;text-transform:uppercase;letter-spacing:1px;">Reward Feedback</div>
        <div style="font-size:2rem;font-weight:900;color:var(--success);">${ag.reward?.score?.toFixed(1)}</div>
        <div class="muted" style="font-size:0.9rem;margin-top:4px;">${ag.reward?.explanation || ""}</div>
      </div>
      <div style="background:rgba(255,255,255,0.02);border:1px solid var(--border);border-radius:12px;padding:16px;">
        <div style="font-weight:800;margin-bottom:10px;color:var(--danger);font-size:0.95rem;text-transform:uppercase;letter-spacing:1px;">Safety Override</div>
        <div style="font-size:1.05rem;">Action: <strong>${ag.safety?.action}</strong></div>
        ${ag.safety?.warnings?.length ? `<div style="color:var(--danger);font-size:0.85rem;margin-top:8px;"><i class="fa-solid fa-lock"></i> ${ag.safety.warnings.join(", ")}</div>` : `<div style="color:var(--success);font-size:0.85rem;margin-top:8px;"><i class="fa-solid fa-unlock"></i> Optimal Conditions</div>`}
      </div>
    </div>
  `;
}

// ── Render weekly trend charts ──────────────────
function renderWeeklyCharts(weekly) {
  const existing = document.getElementById("weekly-section");
  if (existing) existing.remove();

  const main = document.querySelector("main.container");
  const section = document.createElement("section");
  section.id = "weekly-section";
  section.className = "card";

  const dates = weekly.dates || [];
  const fatScores = weekly.fatigue_scores || [];
  const readScores = weekly.readiness_scores || [];
  const steps = weekly.daily_steps || [];
  const maxSteps = Math.max(...steps, 1);

  section.innerHTML = `
    <h3 style="margin-top:0;margin-bottom:24px;">
      <i class="fa-solid fa-chart-line" style="color:var(--primary);margin-right:8px;"></i>
      Weekly Trends & Team Performance
    </h3>
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(300px, 1fr));gap:32px;margin-bottom:32px;">
      <!-- Fatigue trend -->
      <div>
        <div style="font-weight:800;margin-bottom:16px;font-size:0.9rem;color:var(--muted);text-transform:uppercase;letter-spacing:1px;">Fatigue Level (7 Days)</div>
        <div style="display:flex;align-items:flex-end;gap:6px;height:120px;background:rgba(255,255,255,0.02);padding:12px;border-radius:14px;">
          ${fatScores.map((f, i) => `
            <div style="flex:1;display:flex;flex-direction:column;align-items:center;height:100%;">
              <div style="flex:1;display:flex;align-items:flex-end;width:100%;">
                <div style="width:100%;height:${Math.max(5, (f / 14) * 100)}%;background:${fatigueColor(f)};border-radius:4px;transition:all 0.6s cubic-bezier(0.4, 0, 0.2, 1);"></div>
              </div>
              <div style="font-size:0.75rem;color:var(--muted);margin-top:8px;">${(dates[i] || "").slice(5)}</div>
            </div>`).join("")}
        </div>
      </div>
      <!-- Readiness trend -->
      <div>
        <div style="font-weight:800;margin-bottom:16px;font-size:.75rem;color:var(--muted);text-transform:uppercase;letter-spacing:1px;">Readiness Score (7 Days)</div>
        <div style="display:flex;align-items:flex-end;gap:6px;height:120px;background:rgba(255,255,255,0.02);padding:12px;border-radius:14px;">
          ${readScores.map((r, i) => `
            <div style="flex:1;display:flex;flex-direction:column;align-items:center;height:100%;">
              <div style="flex:1;display:flex;align-items:flex-end;width:100%;">
                <div style="width:100%;height:${Math.max(5, (r / 100) * 100)}%;background:${readinessColor(r)};border-radius:4px;transition:all 0.6s cubic-bezier(0.4, 0, 0.2, 1);"></div>
              </div>
              <div style="font-size:.6rem;color:var(--muted);margin-top:8px;">${(dates[i] || "").slice(5)}</div>
            </div>`).join("")}
        </div>
      </div>
    </div>
    <!-- Steps trend -->
    <div style="margin-bottom:32px;">
      <div style="font-weight:800;margin-bottom:16px;font-size:0.9rem;color:var(--muted);text-transform:uppercase;letter-spacing:1px;">Daily Activity (Steps)</div>
      <div style="display:flex;align-items:flex-end;gap:4px;height:80px;background:rgba(255,255,255,0.02);padding:12px;border-radius:14px;">
        ${steps.map((s, i) => `
          <div style="flex:1;display:flex;flex-direction:column;align-items:center;height:100%;">
            <div style="flex:1;display:flex;align-items:flex-end;width:100%;">
              <div style="width:100%;height:${Math.max(5, (s / maxSteps) * 100)}%;background:var(--primary);border-radius:3px;opacity:0.7;"></div>
            </div>
            <div style="font-size:0.75rem;color:var(--muted);margin-top:8px;">${Number(s / 1000).toFixed(1)}k</div>
          </div>`).join("")}
      </div>
    </div>
    <!-- Summary stats -->
    <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(160px, 1fr));gap:16px;">
      <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Avg Fatigue</div>
        <div style="font-weight:900;font-size:1.6rem;color:${fatigueColor(weekly.summary?.avg_fatigue || 0)};">${weekly.summary?.avg_fatigue}</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Avg Readiness</div>
        <div style="font-weight:900;font-size:1.6rem;color:${readinessColor(weekly.summary?.avg_readiness || 0)};">${weekly.summary?.avg_readiness}%</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Total Cal</div>
        <div style="font-weight:900;font-size:1.6rem;color:var(--success);">${weekly.summary?.total_calories}</div>
      </div>
      <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center;">
        <div class="muted" style="font-size:0.85rem;font-weight:600;text-transform:uppercase;">Total Steps</div>
        <div style="font-weight:900;font-size:1.6rem;">${Number(weekly.summary?.total_steps || 0).toLocaleString()}</div>
      </div>
    </div>
  `;

  main.appendChild(section);
}

// ── Chatbot ────────────────────────────────────────────────────────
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

function clearChatConversation(message = "Conversation cleared. Ask a new question about the selected athlete.") {
  chatHistory.length = 0;
  chatConversationVersion += 1;
  chatFeed.innerHTML = "";
  addChatMessage("bot", message);
}

function addChatMessage(role, text) {
  const div = document.createElement("div");
  div.className = `chat-msg ${role === "user" ? "chat-user" : "chat-bot"}`;
  div.textContent = text;
  div.style.whiteSpace = "pre-wrap";
  chatFeed.appendChild(div);
  chatFeed.scrollTop = chatFeed.scrollHeight;
}

async function sendChat() {
  const query = chatInput.value.trim();
  if (!query || chatBusy) return;
  chatBusy = true;
  chatSend.disabled = true;
  chatClear.disabled = true;
  const requestVersion = chatConversationVersion;
  const requestAthleteId = selectedAthleteId || 1;
  const history = chatHistory.map(message => ({ ...message }));
  addChatMessage("user", query);
  chatInput.value = "";

  const typingDiv = document.createElement("div");
  typingDiv.className = "chat-msg chat-bot";
  typingDiv.textContent = "Analyzing query…";
  typingDiv.style.whiteSpace = "pre-wrap";
  chatFeed.appendChild(typingDiv);
  chatFeed.scrollTop = chatFeed.scrollHeight;

  try {
    const res = await fetch(`${API}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, athlete_id: requestAthleteId, history })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    const responseText = data.response || "No response from AI.";
    typingDiv.textContent = responseText;
    if (requestVersion === chatConversationVersion) {
      rememberChatMessage("user", query);
      rememberChatMessage("assistant", responseText);
    }
  } catch (err) {
    const errorText = `Chat unavailable: ${err.message}`;
    typingDiv.textContent = errorText;
    if (requestVersion === chatConversationVersion) {
      rememberChatMessage("user", query);
      rememberChatMessage("assistant", errorText);
    }
  } finally {
    chatBusy = false;
    chatSend.disabled = false;
    chatClear.disabled = false;
  }
}

// ── Event listeners ───────────────────────────────────────────────
document.getElementById("refresh-btn").addEventListener("click", loadAthletes);
document.getElementById("logout-btn").addEventListener("click", () => {
  localStorage.removeItem("athleteiq_user");
  window.location.href = "./login.html";
});
chatSend.addEventListener("click", sendChat);
chatClear.addEventListener("click", () => clearChatConversation());
chatInput.addEventListener("keydown", e => { if (e.key === "Enter") sendChat(); });

// ── Boot ──────────────────────────────────────────────────────────
if (guardRole()) {
  addChatMessage("bot", "Hi Coach! I've connected to the athlete database. Select an athlete to see detailed AI analysis or ask me anything about the team's performance.");
  loadAthletes();
}
