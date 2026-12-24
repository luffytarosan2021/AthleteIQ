/* ================================================================
   app.js — Coach Dashboard Logic
   ================================================================ */

const API = 'http://localhost:5001/api';

let currentAthlete = 1;
let trendChart = null;
let activityChart = null;
let stepsChart = null;
let fatigueGauge = null;
let readinessGauge = null;

// ── Chart.js defaults ───────────────────────────────────────────
Chart.defaults.color = '#64748b';
Chart.defaults.font.family = "'Inter', sans-serif";
Chart.defaults.font.size = 11;

// ── Startup ─────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
  initGauges();
  loadAthletes();
  selectAthlete(1);
});

// ── Athlete selector ────────────────────────────────────────────
function selectAthlete(id) {
  currentAthlete = id;
  [1, 2, 3].forEach(i => {
    document.getElementById(`card-${i}`).classList.toggle('active', i === id);
  });
  document.getElementById('chat-athlete-label').textContent =
    `Context: Athlete ${'Alpha Beta Gamma'.split(' ')[id - 1]}`;
  refreshAnalysis();
  loadWeekly();
}

function refreshAnalysis() {
  const goal = document.getElementById('goal-select').value;
  const risk = document.getElementById('risk-select').value;
  loadAnalysis(currentAthlete, goal, risk);
}

// ── Load all athletes (sidebar badges) ─────────────────────────
async function loadAthletes() {
  try {
    const r = await fetch(`${API}/athletes`);
    const data = await r.json();
    setStatus('API Connected', 'var(--green)');
    data.athletes.forEach(a => renderAthleteCard(a));
  } catch (e) {
    setStatus('API Offline — start api_server.py', 'var(--red)');
  }
}

function renderAthleteCard(a) {
  const el = document.getElementById(`badges-${a.id}`);
  if (!el) return;
  const rCls = a.readiness_score > 70 ? 'green' : a.readiness_score > 45 ? 'amber' : 'red';
  const fCls = a.fatigue_score < 5 ? 'green' : a.fatigue_score < 9 ? 'amber' : 'red';
  el.innerHTML = `
    <span class="badge ${rCls}">R: ${a.readiness_score}</span>
    <span class="badge ${fCls}">F: ${a.fatigue_score}</span>
  `;
}

// ── Load analysis ───────────────────────────────────────────────
async function loadAnalysis(id, goal, risk) {
  showLoader('rec-loader');
  try {
    const r = await fetch(`${API}/athlete/${id}/analysis?goal=${goal}&risk_type=${risk}`);
    const d = await r.json();
    renderAnalysis(d);
  } catch (e) {
    hideLoader('rec-loader');
    document.getElementById('rec-decision').textContent = 'API Unavailable';
    document.getElementById('rec-reasoning').textContent = 'Please start api_server.py (python3 api_server.py)';
    // Show demo data so UI is visible
    renderDemoAnalysis(id);
  }
}

function renderAnalysis(d) {
  hideLoader('rec-loader');
  const m = d.metrics;
  const agents = d.agents;

  // Date
  document.getElementById('athlete-date').textContent = `Last session: ${d.date}`;

  // Gauges
  updateGauge(fatigueGauge, m.fatigue_score, 14, 'fatigue-val', 'fatigue-sub',
    m.fatigue_score < 5 ? '#10b981' : m.fatigue_score < 9 ? '#f59e0b' : '#ef4444',
    m.fatigue_score < 5 ? 'Low fatigue — ready to push' :
    m.fatigue_score < 9 ? 'Moderate fatigue — manage load' : 'High fatigue — recovery priority');

  updateGauge(readinessGauge, m.readiness_score, 100, 'readiness-val', 'readiness-sub',
    m.readiness_score > 70 ? '#10b981' : m.readiness_score > 45 ? '#f59e0b' : '#ef4444',
    m.readiness_label);

  // Stats
  const riskCls = m.injury_risk_pct < 30 ? 'down' : m.injury_risk_pct < 60 ? 'flat' : 'up';
  document.getElementById('risk-val').textContent = `${m.injury_risk_pct}%`;
  document.getElementById('risk-level').className = `stat-trend ${riskCls}`;
  document.getElementById('risk-level').textContent = m.injury_risk_level + ' risk';

  document.getElementById('hr-val').textContent = `${m.heart_rate}`;
  document.getElementById('hr-sub').textContent = `Resting: ${m.resting_heart_rate} bpm`;

  // Recommendation
  document.getElementById('rec-decision').textContent = d.final_recommendation;
  document.getElementById('rec-reasoning').textContent = agents.goal.reasoning;

  // Safety warnings
  const swEl = document.getElementById('safety-warnings');
  swEl.innerHTML = '';
  [...(agents.reflex.safety_warnings || []), ...(agents.safety.warnings || [])]
    .forEach(w => {
      swEl.innerHTML += `<div class="warning-banner">⚠️ ${w}</div>`;
    });
  if (agents.safety.action) {
    swEl.innerHTML += `<div class="warning-banner" style="background:rgba(239,68,68,.2);font-weight:700">🛑 ${agents.safety.action}</div>`;
  }

  // Nutrition
  const nl = document.getElementById('nutrition-list');
  nl.innerHTML = (d.nutrition_tips || []).map(t => `<li>${t}</li>`).join('');

  // Agents grid
  const eu = agents.utility.expected_utility;
  const reward = agents.reward.score;
  document.getElementById('agents-grid').innerHTML = `
    <div class="agent-chip">
      <div class="agent-chip-name">Reflex Agent</div>
      <div class="agent-chip-val">${agents.reflex.base_decision}</div>
      <div class="agent-chip-sub">Immediate safety check</div>
    </div>
    <div class="agent-chip">
      <div class="agent-chip-name">Goal Agent</div>
      <div class="agent-chip-val">${agents.goal.decision}</div>
      <div class="agent-chip-sub">Goal: ${agents.goal.goal.replace('_',' ')}</div>
    </div>
    <div class="agent-chip">
      <div class="agent-chip-name">Expected Utility</div>
      <div class="agent-chip-val" style="color:${eu >= 20 ? 'var(--green)' : eu >= 0 ? 'var(--amber)' : 'var(--red)'}">${eu}</div>
      <div class="agent-chip-sub">${agents.utility.recommended_intensity} intensity</div>
    </div>
    <div class="agent-chip">
      <div class="agent-chip-name">Reward Score</div>
      <div class="agent-chip-val" style="color:${reward >= 0 ? 'var(--green)' : 'var(--red)'}">${reward > 0 ? '+' : ''}${reward}</div>
      <div class="agent-chip-sub">${agents.risk_attitude.type.replace('_',' ')}</div>
    </div>
  `;

  // Component bars
  const comps = m.readiness_components || {};
  const compEl = document.getElementById('components-bars');
  compEl.innerHTML = Object.entries(comps).map(([k, v]) => {
    const pct = Math.round(v.normalized * 100);
    const col = pct > 65 ? 'var(--green)' : pct > 40 ? 'var(--amber)' : 'var(--red)';
    return `
      <div style="margin-bottom:8px">
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--text-dim);margin-bottom:3px">
          <span>${k.replace('_',' ').replace(/\b\w/g,c=>c.toUpperCase())}</span>
          <span style="color:${col}">${pct}%</span>
        </div>
        <div style="height:5px;background:rgba(255,255,255,.08);border-radius:4px;overflow:hidden">
          <div style="width:${pct}%;height:100%;background:${col};border-radius:4px;transition:width .6s ease"></div>
        </div>
      </div>`;
  }).join('');

  // Trend pills
  const rScore = m.readiness_score;
  const fScore = m.fatigue_score;
  document.getElementById('trend-pills').innerHTML = `
    <div class="trend-pill ${rScore > 70 ? 'good' : rScore > 45 ? 'warn' : 'danger'}">
      ${rScore > 70 ? '📈' : rScore > 45 ? '➡️' : '📉'} Readiness ${rScore}
    </div>
    <div class="trend-pill ${fScore < 5 ? 'good' : fScore < 9 ? 'warn' : 'danger'}">
      ${fScore < 5 ? '✅' : fScore < 9 ? '⚠️' : '🔴'} Fatigue ${fScore}
    </div>
  `;
}

// ── Demo data (offline fallback) ────────────────────────────────
function renderDemoAnalysis(id) {
  const demos = {
    1: { fatigue: 4.2, readiness: 72, risk: 18, hr: 103, rhr: 70, rLabel: 'Good — moderate training recommended' },
    2: { fatigue: 7.8, readiness: 52, risk: 38, hr: 128, rhr: 68, rLabel: 'Fair — light training or active recovery' },
    3: { fatigue: 9.5, readiness: 33, risk: 61, hr: 145, rhr: 75, rLabel: 'Low — rest and recovery recommended' },
  };
  const dem = demos[id] || demos[1];
  const fCol = dem.fatigue < 5 ? '#10b981' : dem.fatigue < 9 ? '#f59e0b' : '#ef4444';
  const rCol = dem.readiness > 70 ? '#10b981' : dem.readiness > 45 ? '#f59e0b' : '#ef4444';
  updateGauge(fatigueGauge, dem.fatigue, 14, 'fatigue-val', 'fatigue-sub', fCol, '(demo — start API)');
  updateGauge(readinessGauge, dem.readiness, 100, 'readiness-val', 'readiness-sub', rCol, dem.rLabel + ' (demo)');
  document.getElementById('risk-val').textContent = dem.risk + '%';
  document.getElementById('hr-val').textContent = dem.hr;
  document.getElementById('hr-sub').textContent = `Resting: ${dem.rhr} bpm`;
}

// ── Load weekly data ────────────────────────────────────────────
async function loadWeekly(id) {
  id = id || currentAthlete;
  showLoader('weekly-loader');
  try {
    const r = await fetch(`${API}/athlete/${id}/weekly`);
    const d = await r.json();
    renderWeekly(d);
  } catch (e) {
    hideLoader('weekly-loader');
    renderDemoWeekly(id);
  }
}

function renderWeekly(d) {
  hideLoader('weekly-loader');

  // Trend chart
  const labels = d.dates.map(dt => dt.slice(5)); // MM-DD
  buildTrendChart(labels, d.fatigue_scores, d.readiness_scores);
  buildActivityChart(d.activity_breakdown);
  buildStepsChart(labels, d.daily_steps);

  // Weekly summary stats
  const s = d.summary;
  document.getElementById('weekly-stats').innerHTML = `
    <div class="ws"><div class="ws-val">${s.avg_fatigue}</div><div class="ws-name">Avg Fatigue</div></div>
    <div class="ws"><div class="ws-val">${s.avg_readiness}</div><div class="ws-name">Avg Readiness</div></div>
    <div class="ws"><div class="ws-val">${s.total_calories}</div><div class="ws-name">Total Cal (×100)</div></div>
    <div class="ws"><div class="ws-val">${(s.total_steps/1000).toFixed(1)}k</div><div class="ws-name">Total Steps</div></div>
  `;

  // Trend direction
  const ft = d.trends.fatigue;
  const rt = d.trends.readiness;
  document.getElementById('weekly-trends').innerHTML = `
    <div class="trend-pill ${rt === 'improving' ? 'good' : rt === 'declining' ? 'danger' : 'neutral'}">
      ${rt === 'improving' ? '📈' : rt === 'declining' ? '📉' : '➡️'} Readiness ${rt}
    </div>
    <div class="trend-pill ${ft === 'decreasing' ? 'good' : ft === 'increasing' ? 'danger' : 'neutral'}">
      ${ft === 'decreasing' ? '✅' : ft === 'increasing' ? '🔴' : '➡️'} Fatigue ${ft}
    </div>
  `;
}

function renderDemoWeekly(id) {
  hideLoader('weekly-loader');
  const labels = ['04-26','04-28','04-30','05-01','05-02','05-03','05-04'];
  const fBase = id === 1 ? [3,4,5,4,3,4,4.2] : id === 2 ? [5,6,7,8,7,8,7.8] : [7,8,9,10,9,9,9.5];
  const rBase = id === 1 ? [75,72,68,73,74,71,72] : id === 2 ? [60,55,52,50,53,51,52] : [45,40,38,33,35,34,33];
  buildTrendChart(labels, fBase, rBase);
  buildActivityChart({'Running':3,'Cycling':2,'Swimming':2});
  buildStepsChart(labels, [8000,9200,7500,11000,8800,9500,10200]);
  document.getElementById('weekly-stats').innerHTML = `
    <div class="ws"><div class="ws-val">—</div><div class="ws-name">Avg Fatigue</div></div>
    <div class="ws"><div class="ws-val">—</div><div class="ws-name">Avg Readiness</div></div>
    <div class="ws"><div class="ws-val">—</div><div class="ws-name">Total Cal</div></div>
    <div class="ws"><div class="ws-val">—</div><div class="ws-name">Total Steps</div></div>
  `;
}

// ── Chart builders ──────────────────────────────────────────────
function buildTrendChart(labels, fatigue, readiness) {
  const ctx = document.getElementById('trend-chart');
  if (trendChart) trendChart.destroy();
  trendChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'Fatigue (×10)',
          data: fatigue.map(v => v * 10),
          borderColor: '#ef4444',
          backgroundColor: 'rgba(239,68,68,.08)',
          tension: .4, fill: true, pointRadius: 4, pointHoverRadius: 6,
        },
        {
          label: 'Readiness',
          data: readiness,
          borderColor: '#6366f1',
          backgroundColor: 'rgba(99,102,241,.08)',
          tension: .4, fill: true, pointRadius: 4, pointHoverRadius: 6,
        },
      ],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { position: 'top' } },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,.04)' } },
        y: { grid: { color: 'rgba(255,255,255,.04)' }, min: 0, max: 100 },
      },
    },
  });
}

function buildActivityChart(breakdown) {
  const ctx = document.getElementById('activity-chart');
  if (activityChart) activityChart.destroy();
  const PALETTE = ['#6366f1','#8b5cf6','#06b6d4','#10b981','#f59e0b','#ef4444','#ec4899'];
  const labels = Object.keys(breakdown);
  const values = Object.values(breakdown);
  activityChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{ data: values, backgroundColor: PALETTE, borderWidth: 2, borderColor: '#10111c' }],
    },
    options: {
      responsive: true, maintainAspectRatio: true,
      cutout: '65%',
      plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, padding: 8 } } },
    },
  });
}

function buildStepsChart(labels, steps) {
  const ctx = document.getElementById('steps-chart');
  if (stepsChart) stepsChart.destroy();
  stepsChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Daily Steps',
        data: steps,
        backgroundColor: steps.map(v => v > 10000 ? 'rgba(16,185,129,.6)' : v > 7000 ? 'rgba(99,102,241,.6)' : 'rgba(245,158,11,.6)'),
        borderRadius: 6, borderSkipped: false,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,.04)' } },
        y: { grid: { color: 'rgba(255,255,255,.04)' }, beginAtZero: true },
      },
    },
  });
}

// ── Gauge init & update ─────────────────────────────────────────
function initGauges() {
  fatigueGauge = createGauge('fatigue-gauge', '#334155');
  readinessGauge = createGauge('readiness-gauge', '#334155');
}

function createGauge(canvasId, trackColor) {
  const ctx = document.getElementById(canvasId);
  return new Chart(ctx, {
    type: 'doughnut',
    data: {
      datasets: [{
        data: [0, 100],
        backgroundColor: [trackColor, 'rgba(0,0,0,0)'],
        borderWidth: 0,
      }],
    },
    options: {
      responsive: false, cutout: '78%', rotation: -90, circumference: 270,
      animation: { duration: 800, easing: 'easeOutQuart' },
      plugins: { legend: { display: false }, tooltip: { enabled: false } },
    },
  });
}

function updateGauge(gauge, value, max, valId, subId, color, sublabel) {
  const pct = Math.min(100, (value / max) * 100);
  gauge.data.datasets[0].data = [pct, 100 - pct];
  gauge.data.datasets[0].backgroundColor = [color, 'rgba(255,255,255,.05)'];
  gauge.update();
  document.getElementById(valId).textContent = typeof value === 'number' ? value.toFixed(1) : value;
  document.getElementById(valId).style.color = color;
  if (subId) document.getElementById(subId).textContent = sublabel || '';
}

// ── Chatbot ─────────────────────────────────────────────────────
function toggleChat() {
  document.getElementById('chat-panel').classList.toggle('open');
}

function chatKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
}

async function sendMessage() {
  const input = document.getElementById('chat-input');
  const query = input.value.trim();
  if (!query) return;

  appendMsg(query, 'user');
  input.value = '';

  const typingId = appendTyping();

  try {
    const r = await fetch(`${API}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, athlete_id: currentAthlete }),
    });
    const d = await r.json();
    removeMsg(typingId);
    appendMsg(d.response || 'No response received.', 'bot');
  } catch (e) {
    removeMsg(typingId);
    appendMsg('⚠️ Could not reach the API. Please make sure api_server.py is running.', 'bot');
  }
}

function appendMsg(text, role) {
  const id = 'msg-' + Date.now();
  const el = document.createElement('div');
  el.className = `msg ${role}`;
  el.id = id;
  el.textContent = text;
  document.getElementById('chat-messages').appendChild(el);
  document.getElementById('chat-messages').scrollTop = 99999;
  return id;
}

function appendTyping() {
  const id = 'msg-' + Date.now();
  const el = document.createElement('div');
  el.className = 'msg bot typing';
  el.id = id;
  el.innerHTML = '<div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div>';
  document.getElementById('chat-messages').appendChild(el);
  document.getElementById('chat-messages').scrollTop = 99999;
  return id;
}

function removeMsg(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

// ── Loader helpers ──────────────────────────────────────────────
function showLoader(id) {
  const el = document.getElementById(id);
  if (el) { el.style.opacity = '1'; el.style.pointerEvents = 'all'; }
}
function hideLoader(id) {
  const el = document.getElementById(id);
  if (el) { el.style.opacity = '0'; el.style.pointerEvents = 'none'; }
}

function setStatus(text, color) {
  document.getElementById('status-label').textContent = text;
  document.getElementById('status-label').style.color = color;
}
