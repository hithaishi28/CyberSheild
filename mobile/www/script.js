
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// Dark is deliberate default; system preference never overrides it.
const savedTheme = localStorage.getItem('cybershield-theme') || 'dark';
document.documentElement.dataset.theme = savedTheme;

const header = $('.topbar');

if (header) {
  const controls = document.createElement('div');
  controls.className = 'account-controls';

  controls.innerHTML =
    '<button class="theme-toggle" type="button" aria-label="Switch color theme"></button><button class="logout-button" type="button">Log out</button>';

  header.append(controls);

  const renderTheme = () =>
    controls.querySelector('.theme-toggle').textContent =
      document.documentElement.dataset.theme === 'dark'
        ? '☀ Light'
        : '◐ Dark';

  renderTheme();

  controls.querySelector('.theme-toggle').onclick = () => {
    document.documentElement.dataset.theme =
      document.documentElement.dataset.theme === 'dark'
        ? 'light'
        : 'dark';

    localStorage.setItem(
      'cybershield-theme',
      document.documentElement.dataset.theme
    );

    renderTheme();
  };

  controls.querySelector('.logout-button').onclick = async () => {
    try {
      await fetch(
        `${(window.CYBERSHIELD_API_BASE || `${location.origin}/api`).replace(/\/$/, '')}/auth/logout`,
        {
          method: 'POST',
          credentials: 'include'
        }
      );
    } catch (error) {
      console.error('Logout request failed:', error);
    }

    location.assign('/index.html');
  };
}


const API_CONFIG = Object.freeze({
  baseUrl: (window.CYBERSHIELD_API_BASE || `${location.origin}/api`).replace(/\/$/, ''),
  timeoutMs: 20000,
});

async function api(path, options = {}, timeoutMs = API_CONFIG.timeoutMs) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_CONFIG.baseUrl}${path}`, { ...options, signal: controller.signal });
    const contentType = response.headers.get('content-type') || '';
    const raw = await response.text();
    let body;
    if (!contentType.includes('application/json')) {
      throw new Error(`API returned a non-JSON response (HTTP ${response.status}). Check that Flask is running.`);
    }
    try {
      body = raw ? JSON.parse(raw) : {};
    } catch {
      throw new Error(`API returned invalid JSON (HTTP ${response.status}). Check the Flask server log.`);
    }
    if (!response.ok) {
      throw new Error(body.error || `API request failed with HTTP ${response.status}.`);
    }
    return body;
  } catch (error) {
    console.error('CyberShield API request failed:', path, error);
    if (error.name === 'AbortError') {
      throw new Error(`The backend did not respond within ${timeoutMs / 1000} seconds. Check that Flask is running.`);
    }
    if (error instanceof TypeError) {
      throw new Error(`Cannot reach CyberShield backend at ${API_CONFIG.baseUrl.replace(/\/api$/, '')}. Check that the Flask server is running and refresh this page.`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

const json = body => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

function toast(message) {
  const el = $('#toast');
  if (!el) return;
  el.textContent = message;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2800);
}

function esc(s = '') {
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function busy(button, on, label) {
  if (!button) return;
  button.disabled = on;
  if (on) {
    button.dataset.old = button.innerHTML;
    button.innerHTML = `${label || 'Working'}…`;
  } else if (button.dataset.old) {
    button.innerHTML = button.dataset.old;
  }
}

function openChatWithPrompt(promptText) {
  const toggle = $('#chatToggle');
  const input = $('#chatInput');
  if (toggle && $('#chatPanel')?.hidden) toggle.click();
  if (input && promptText) {
    input.value = promptText;
    input.dispatchEvent(new Event('input'));
    input.focus();
  }
}

const menuBtn = $('.menu');
if (menuBtn) {
  menuBtn.addEventListener('click', () => $('#nav')?.classList.toggle('open'));
  $$('#nav a').forEach(a => a.addEventListener('click', () => $('#nav')?.classList.remove('open')));
}

/* ---------------- HOME PAGE ---------------- */
if ($('#homeStats')) {
  Promise.allSettled([api('/dashboard'), api('/health')]).then(([dashRes, healthRes]) => {
    if (dashRes.status === 'fulfilled') {
      const d = dashRes.value;
      const total = d.messages + d.screenshots + d.scenarios + d.quizzes + (d.permission_reviews || 0);
      const el = $('#homeTotalChecks');
      if (el) el.textContent = String(total);
    }
    if (healthRes.status === 'fulfilled') {
      const c = healthRes.value.capabilities || {};
      const status = $('#homeSystemStatus');
      if (status) {
        status.textContent = c.groq_configured
          ? '● Local Engine + Groq AI Online'
          : '● Local Engine + Fallback Guide Online';
      }
    }
  });
}

/* ---------------- DETECTOR PAGE ---------------- */
if ($('#analyzeText')) {
  api('/health').then(h => {
    const badge = $('#ocrCapBadge');
    if (!badge) return;
    const ready = h.capabilities?.tesseract_available;
    badge.textContent = ready ? '● Tesseract OCR Ready' : '◐ OCR Setup Optional (Text Ready)';
    badge.classList.add(ready ? 'good' : 'warn');
  }).catch(() => {});

  $$('.tab').forEach(tab => tab.addEventListener('click', () => {
    $$('.tab').forEach(t => t.classList.toggle('active', t === tab));
    $('#textTool').classList.toggle('hidden', tab.dataset.tab !== 'text');
    $('#imageTool').classList.toggle('hidden', tab.dataset.tab !== 'image');
    $('#analysis').classList.add('hidden');
  }));

  const msgEl = $('#message');
  const countEl = $('#messageChars');
  const syncCount = () => {
    if (countEl && msgEl) countEl.textContent = `${msgEl.value.length} / 10,000`;
  };
  msgEl?.addEventListener('input', syncCount);

  $$('[data-example]').forEach(b => b.addEventListener('click', () => {
    msgEl.value = b.dataset.example;
    $('#language').value = b.dataset.lang || 'auto';
    syncCount();
    msgEl.focus();
  }));

  $('#clearTextInput')?.addEventListener('click', () => {
    msgEl.value = '';
    syncCount();
    $('#analysis').classList.add('hidden');
  });

  const handleImageFile = file => {
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {
      toast('Image must be under 8 MB.');
      $('#image').value = '';
      return;
    }
    $('#preview').src = URL.createObjectURL(file);
    $('#preview').classList.remove('hidden');
    $('#analyzeImage').disabled = false;
  };

  $('#image').addEventListener('change', e => handleImageFile(e.target.files[0]));
  const dropzone = $('#dropzone');
  if (dropzone) {
    ['dragenter', 'dragover'].forEach(ev => dropzone.addEventListener(ev, e => { e.preventDefault(); dropzone.classList.add('dragover'); }));
    ['dragleave', 'drop'].forEach(ev => dropzone.addEventListener(ev, e => { e.preventDefault(); dropzone.classList.remove('dragover'); }));
    dropzone.addEventListener('drop', e => {
      const file = e.dataTransfer?.files?.[0];
      if (!file) return;
      const dt = new DataTransfer();
      dt.items.add(file);
      $('#image').files = dt.files;
      handleImageFile(file);
    });
  }

  function renderAssessment(r, extracted = false) {
    const box = $('#analysis');
    box.classList.remove('hidden');
    const color = r.score >= 55 ? 'var(--red)' : r.score >= 30 ? 'var(--amber)' : 'var(--green)';
    const matchedTermsHtml = (r.matched_terms && r.matched_terms.length)
      ? `<h4>Highlighted trigger terms</h4><div class="pill-row">${r.matched_terms.map(t => `<span class="term-pill">${esc(t)}</span>`).join('')}</div>`
      : '';
    const urlsHtml = (r.urls && r.urls.length)
      ? `<h4>URLs / links detected (non-clickable for safety)</h4><div class="pill-row">${r.urls.map(u => `<span class="url-pill">${esc(u)}</span>`).join('')}</div>`
      : '';
    const ruleBarsHtml = (r.rule_matches && r.rule_matches.length)
      ? `<h4>Signal weight breakdown</h4><div class="rule-bars">${r.rule_matches.map(m => `<div class="rule-bar-item"><div class="rule-bar-top"><span>${esc(m.label)}</span><b>+${m.weight} pts</b></div><div class="rule-bar-track"><i style="width:${Math.min(100, m.weight * 3)}%"></i></div></div>`).join('')}</div>`
      : '';

    box.innerHTML = `
      <div class="result-header">
        <div class="meter" style="--score:${r.score};--meter-color:${color}" data-score="${r.score}"></div>
        <div class="risk-label">
          AWARENESS INDICATOR
          <b style="color:${color}">${esc(r.category)} risk</b>
          <span>Detected language: ${esc(r.language || 'Unknown')}</span>
        </div>
        <button type="button" class="btn ghost small" id="askAiResult">Ask AI about this ↗</button>
      </div>
      ${extracted ? `<h4>Text extracted from screenshot</h4><pre>${esc(r.text)}</pre>` : ''}
      ${matchedTermsHtml}
      ${urlsHtml}
      ${ruleBarsHtml}
      <h4>Signals found</h4>
      <ul>${(r.indicators.length ? r.indicators : ['No common signals found']).map(x => `<li>${esc(x)}</li>`).join('')}</ul>
      <h4>Why this was flagged</h4>
      <ul>${r.reasons.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
      <h4>Safer next steps</h4>
      <ul>${r.actions.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
      <p>${esc(r.disclaimer)}</p>
      <button class="text-button" id="clearAnalysis" type="button">Clear result</button>
    `;

    window.cyberShieldChatContext = {
      kind: extracted ? 'screenshot_analysis' : 'message_analysis',
      score: r.score,
      category: r.category,
      language: r.language,
      indicators: r.indicators,
      reasons: r.reasons,
      actions: r.actions,
    };

    $('#askAiResult').onclick = () => openChatWithPrompt('Can you explain this CyberShield scam indicator result and what I should do next?');
    $('#clearAnalysis').onclick = () => {
      box.classList.add('hidden');
      box.innerHTML = '';
      window.cyberShieldChatContext = null;
      $('#image').value = '';
      $('#preview').classList.add('hidden');
      $('#analyzeImage').disabled = true;
    };
    box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  $('#analyzeText').addEventListener('click', async e => {
    const b = e.currentTarget;
    busy(b, true, 'Analyzing');
    try {
      renderAssessment(await api('/analyze/message', json({ text: msgEl.value, language: $('#language').value })));
    } catch (err) {
      toast(err.message);
    } finally {
      busy(b, false);
    }
  });

  $('#analyzeImage').addEventListener('click', async e => {
    const b = e.currentTarget;
    const file = $('#image').files[0];
    if (!file) { toast('Choose an image first.'); return; }
    busy(b, true, 'Reading screenshot');
    try {
      const fd = new FormData();
      fd.append('image', file);
      // Multilingual OCR can take longer than lightweight JSON requests,
      // particularly while a Render free instance is waking up.
      renderAssessment(await api('/analyze/screenshot', { method: 'POST', body: fd }, 55000), true);
    } catch (err) {
      toast(err.message);
    } finally {
      busy(b, false);
    }
  });
}

/* ---------------- SIMULATOR PAGE ---------------- */
if ($('#simulatorUI')) {
  let scenarios = [];
  let completedMap = {};
  let sim = { scenario: null, index: 0, score: 0, answered: false, complete: false, selected: null, saved: false };

  async function loadSimulator() {
    try {
      const [scenData, dashData] = await Promise.all([api('/simulator/scenarios'), api('/dashboard')]);
      scenarios = scenData;
      completedMap = dashData.completed_scenarios || {};
      const badge = $('#simProgressBadge');
      if (badge) {
        const doneCount = Object.keys(completedMap).length;
        badge.textContent = `${doneCount} / ${scenarios.length} scenarios practiced · ${dashData.simulator_average || 0}% avg safe choices`;
      }
      const requested = new URLSearchParams(location.search).get('scenario');
      if (requested) {
        const match = scenarios.find(s => s.id === requested);
        if (match) sim.scenario = match;
      }
      renderSimulator();
    } catch (e) {
      $('#simulatorUI').textContent = e.message;
    }
  }

  function renderSimulator() {
    const root = $('#simulatorUI');
    if (!sim.scenario) {
      root.innerHTML = `
        <div class="sim-title">
          <h3>Choose an incident scenario</h3>
          <span>${scenarios.length} SCENARIOS</span>
        </div>
        <p class="sim-prompt" style="margin:10px 0 4px">Select any scenario below to practice recognizing pressure tactics and making safer choices.</p>
        <div class="sim-card-grid">
          ${scenarios.map(s => {
            const stat = completedMap[s.id];
            return `
              <button type="button" class="sim-scenario-card scenario-start" data-id="${s.id}">
                <div class="sim-scenario-media">
                  <img src="${esc(s.image || '/assets/images/feature-simulator.svg')}" alt="${esc(s.title)}">
                </div>
                <div class="sim-scenario-body">
                  <div class="sim-scenario-meta">
                    <span>${esc(s.category || 'Scenario')} · ${esc(s.difficulty || 'Beginner')}</span>
                    <span class="${stat ? 'sim-done-pill' : ''}">${stat ? `✓ Best ${stat.best_score}%` : esc(s.duration || '2 min')}</span>
                  </div>
                  <h4>${esc(s.title)}</h4>
                  <p>${esc(s.summary || 'Practice safe responses in 3 decisions.')}</p>
                  <span class="card-link">Start scenario →</span>
                </div>
              </button>
            `;
          }).join('')}
        </div>
      `;
      $$('.scenario-start', root).forEach(b => b.onclick = () => {
        sim = { scenario: scenarios.find(s => s.id === b.dataset.id), index: 0, score: 0, answered: false, complete: false, selected: null, saved: false };
        renderSimulator();
      });
      return;
    }

    const s = sim.scenario;
    if (sim.complete) {
      const pct = Math.round(sim.score / s.steps.length * 100);
      const color = pct >= 67 ? 'var(--green)' : 'var(--amber)';
      root.innerHTML = `
        <div class="sim-title"><h3>${esc(s.title)} — Complete</h3><span>LEARNING SUMMARY</span></div>
        <div class="result-header" style="margin:22px 0">
          <div class="meter" style="--score:${pct};--meter-color:${color}" data-score="${pct}%"></div>
          <div class="risk-label">
            SAFE DECISION SCORE
            <b style="color:${color}">${sim.score} of ${s.steps.length} safe decisions</b>
            <span>Saved to your local SQLite dashboard</span>
          </div>
        </div>
        <p class="sim-prompt">Remember: pause, ignore urgency or secrecy demands, keep OTPs private, and verify independently through an official channel.</p>
        <div class="btn-row">
          <button class="btn primary" id="simAgain">Restart scenario ↺</button>
          <button class="btn ghost" id="simOther">Choose another scenario</button>
          <a class="btn ghost" href="/dashboard">View Dashboard ↗</a>
        </div>
      `;
      $('#simAgain').onclick = () => { sim.index = 0; sim.score = 0; sim.answered = false; sim.complete = false; sim.selected = null; sim.saved = false; renderSimulator(); };
      $('#simOther').onclick = () => { sim.scenario = null; loadSimulator(); };
      if (!sim.saved) {
        api('/simulator/progress', json({ scenario: s.id, score: pct })).catch(err => toast(err.message));
        sim.saved = true;
      }
      return;
    }

    const step = s.steps[sim.index];
    const o = sim.selected === null ? null : step.options[sim.selected];
    root.innerHTML = `
      <div class="sim-active-head">
        <img src="${esc(s.image || '/assets/images/feature-simulator.svg')}" alt="${esc(s.title)}" class="sim-active-thumb">
        <div style="flex:1">
          <div class="sim-title"><h3>${esc(s.title)}</h3><span>DECISION ${sim.index + 1} / ${s.steps.length}</span></div>
          <div class="riskbar"><i style="width:${(sim.index + (sim.answered ? 1 : 0)) / s.steps.length * 100}%;background:linear-gradient(90deg,var(--cyan),var(--blue))"></i></div>
        </div>
      </div>
      <p class="sim-prompt">${esc(step.prompt)}</p>
      <div class="choice-list">
        ${step.options.map((x, i) => `<button class="choice sim-choice ${sim.answered && i === sim.selected ? (x.safe ? 'answer-correct' : 'answer-incorrect') : ''}" data-i="${i}" ${sim.answered ? 'disabled' : ''}>${sim.answered && i === sim.selected ? (x.safe ? '<span class="answer-symbol" aria-label="Correct">✓</span> ' : '<span class="answer-symbol" aria-label="Incorrect">✕</span> ') : ''}${esc(x.text)}</button>`).join('')}
      </div>
      ${sim.answered ? `<div class="feedback ${o.safe ? 'good' : 'bad'}" role="status"><b>${o.safe ? '✓ Correct — good choice' : '✕ Incorrect — pause and reconsider'}.</b> ${esc(o.feedback)}</div>` : ''}
      <div class="sim-footer">
        <span class="step-label">${sim.score} SAFE DECISIONS · <button type="button" class="text-button" id="simBack">← All scenarios</button></span>
        ${sim.answered ? `<button id="simNext" class="btn primary small">${sim.index === s.steps.length - 1 ? 'Finish scenario' : 'Next decision'} →</button>` : ''}
      </div>
    `;
    $('#simBack').onclick = () => { sim.scenario = null; renderSimulator(); };
    $$('.sim-choice', root).forEach(b => b.onclick = () => {
      sim.selected = Number(b.dataset.i);
      sim.answered = true;
      if (step.options[sim.selected].safe) sim.score++;
      renderSimulator();
    });
    if (sim.answered) {
      $('#simNext').onclick = () => {
        if (sim.index === s.steps.length - 1) sim.complete = true;
        else { sim.index++; sim.answered = false; sim.selected = null; }
        renderSimulator();
      };
    }
  }

  loadSimulator();
}

/* ---------------- ATTACK CHAIN VISUALIZER PAGE ---------------- */
if ($('#chainNodes')) {
  let chain = [];
  let chainIndex = 0;

  async function loadChain() {
    const type = $('#chainType').value;
    $$('.pill-tab[data-chain]').forEach(p => p.classList.toggle('active', p.dataset.chain === type));
    try {
      chain = await api(`/attack-chain?type=${type}`);
      chainIndex = 0;
      renderChain();
    } catch (e) {
      $('#chainDetail').textContent = e.message;
    }
  }

  function renderChain() {
    const nodes = $('#chainNodes');
    nodes.innerHTML = chain.map((x, i) => `
      <div class="chain-node ${i === chainIndex ? 'active' : ''} ${i < chainIndex ? 'done' : ''}" data-i="${i}">
        <div class="node-dot">${i < chainIndex ? '✓' : i + 1}</div>
        <strong>${esc(x.title)}</strong>
      </div>
    `).join('');
    $$('.chain-node', nodes).forEach(n => n.onclick = () => { chainIndex = Number(n.dataset.i); renderChain(); });

    const x = chain[chainIndex];
    $('#chainProgress').textContent = `STAGE ${chainIndex + 1} / ${chain.length}`;
    $('#chainPrev').disabled = chainIndex === 0;
    $('#chainNext').disabled = chainIndex === chain.length - 1;
    const riskClass = x.risk_level === 'Critical' || x.risk_level === 'High' ? 'High' : x.risk_level === 'Medium' ? 'Medium' : 'Low';
    $('#chainDetail').innerHTML = `
      <div class="chain-detail-head">
        <h3>Stage ${chainIndex + 1}: ${esc(x.title)}</h3>
        <span class="risk-pill risk-${riskClass}">${esc(x.risk_level || 'Elevated')} Escalation</span>
      </div>
      <p style="color:#d6e2f5;margin:0 0 10px">${esc(x.explanation)}</p>
      ${x.example ? `<div class="chain-example">Example tactic: ${esc(x.example)}</div>` : ''}
      <div class="chain-split">
        <div class="chain-box warn"><b>Warning sign:</b><br>${esc(x.warning)}</div>
        <div class="chain-box safe"><b>Prevention checkpoint:</b><br>${esc(x.prevention)}</div>
      </div>
    `;
  }

  const requestedType = new URLSearchParams(location.search).get('type');
  if (requestedType && ['phishing', 'kyc', 'arrest'].includes(requestedType)) {
    $('#chainType').value = requestedType;
  }
  $$('.pill-tab[data-chain]').forEach(p => p.onclick = () => { $('#chainType').value = p.dataset.chain; loadChain(); });
  $('#chainType').onchange = loadChain;
  $('#chainPrev').onclick = () => { chainIndex = Math.max(0, chainIndex - 1); renderChain(); };
  $('#chainNext').onclick = () => { chainIndex = Math.min(chain.length - 1, chainIndex + 1); renderChain(); };
  $('#chainReset').onclick = () => { chainIndex = 0; renderChain(); };
  loadChain();
}

/* ---------------- PERMISSION MAPPER PAGE ---------------- */
if ($('#permissionCards')) {
  const PERM_ICONS = {
    camera: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>',
    mic: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/></svg>',
    'map-pin': '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>',
    users: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/></svg>',
    'message-square': '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    folder: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>',
    phone: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
    'shield-alert': '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    bell: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
  };

  const PRESETS = {
    camera: ['camera', 'contacts', 'sms', 'location'],
    delivery: ['location', 'notifications', 'phone'],
    loan: ['contacts', 'sms', 'phone', 'storage', 'accessibility', 'location'],
    video: ['camera', 'microphone', 'notifications'],
  };

  api('/permissions').then(perms => {
    $('#permissionCards').innerHTML = perms.map(p => `
      <label class="permission-card">
        <input type="checkbox" value="${esc(p.id)}">
        <div class="perm-card-top">
          <span class="perm-icon">${PERM_ICONS[p.icon] || '◉'}</span>
          <strong>${esc(p.name)}</strong>
        </div>
        <span class="sev-tag sev-${esc(p.severity || 'Standard')}">${esc(p.severity || 'Standard')}</span>
        <small>${esc(p.allows)}</small>
      </label>
    `).join('');
  }).catch(e => toast(e.message));

  async function runPermissionAnalysis(btn = null) {
    const ids = $$('#permissionCards input:checked').map(x => x.value);
    busy(btn, true, 'Reviewing');
    try {
      const r = await api('/permissions/analyze', json({ permissions: ids }));
      const comboHtml = (r.combination_warnings && r.combination_warnings.length)
        ? r.combination_warnings.map(w => `<div class="combo-warn"><b>Combination alert:</b> ${esc(w)}</div>`).join('')
        : '';
      $('#permissionResult').innerHTML = `
        <div class="perm-result">
          <div class="eyebrow">COMBINED AWARENESS INDICATOR</div>
          <h3 style="margin:6px 0">${r.risk} / 100 · ${esc(r.category)}</h3>
          <div class="riskbar"><i style="width:${r.risk}%"></i></div>
          <p style="font-size:11.5px;color:var(--muted)">${esc(r.recommendation)}</p>
          ${comboHtml}
          ${r.permissions.map(p => `
            <article>
              <h4>${esc(p.name)}</h4>
              <p><b>Allows:</b> ${esc(p.allows)} <b>Legitimate use:</b> ${esc(p.legit)}</p>
              <p><b>Possible misuse:</b> ${esc(p.risk)}</p>
              <p><b>Safety:</b> ${esc(p.tip)}</p>
            </article>
          `).join('') || '<p>No permissions selected. Select cards to see individual explanations.</p>'}
          <div class="btn-row">
            <button type="button" class="btn ghost small" id="askAiPerm">Ask AI about these permissions ↗</button>
          </div>
          <p style="font-size:10.5px;color:var(--muted);margin-top:12px">${esc(r.disclaimer)}</p>
        </div>
      `;
      window.cyberShieldChatContext = {
        kind: 'permission_analysis',
        risk: r.risk,
        category: r.category,
        permissions: r.permissions.map(x => x.name),
      };
      $('#askAiPerm')?.addEventListener('click', () => openChatWithPrompt('Are these app permissions risky together?'));
    } catch (err) {
      toast(err.message);
    } finally {
      busy(btn, false);
    }
  }

  $$('[data-preset]').forEach(btn => btn.addEventListener('click', () => {
    $$('[data-preset]').forEach(b => b.classList.toggle('active', b === btn));
    const list = PRESETS[btn.dataset.preset] || [];
    $$('#permissionCards input').forEach(cb => { cb.checked = list.includes(cb.value); });
    runPermissionAnalysis($('#analyzePermissions'));
  }));

  $('#resetPermissions').onclick = () => {
    $$('[data-preset]').forEach(b => b.classList.remove('active'));
    $$('#permissionCards input').forEach(x => { x.checked = false; });
    window.cyberShieldChatContext = null;
    $('#permissionResult').innerHTML = '<div class="empty-state">Selection cleared. Choose permissions to review their consequences.</div>';
  };

  $('#analyzePermissions').onclick = e => runPermissionAnalysis(e.currentTarget);
}

/* ---------------- LEARN & QUIZ PAGE ---------------- */
if ($('#quiz')) {
  let quizQuestions = [];

  function syncLessons() {
    api('/dashboard').then(d => {
      const doneSet = new Set(d.completed_lessons || []);
      const badge = $('#lessonProgressBadge');
      if (badge) badge.textContent = `${doneSet.size} / ${d.lessons_total || 6} lessons completed`;
      $$('[data-status]').forEach(el => {
        const isDone = doneSet.has(el.dataset.status);
        el.textContent = isDone ? 'Completed ✓' : 'Open';
        el.classList.toggle('done', isDone);
      });
    }).catch(() => {});
  }
  syncLessons();

  $$('.lesson-visual-grid details').forEach(details => {
    details.addEventListener('toggle', async () => {
      if (!details.open) return;
      try {
        await api('/learning/progress', json({ lesson: details.dataset.lesson }));
        syncLessons();
      } catch (err) {
        toast(err.message);
      }
    });
  });

  function renderQuiz() {
    const root = $('#quiz');
    root.innerHTML = quizQuestions.map((q, i) => `
      <div class="quiz-item">
        ${q.topic ? `<span class="quiz-topic">${esc(q.topic)}</span>` : ''}
        <h4>${i + 1}. ${esc(q.q)}</h4>
        ${q.options.map((o, j) => `<label class="quiz-option"><input type="radio" name="q${i}" value="${j}"> ${esc(o)}</label>`).join('')}
      </div>
    `).join('') + `
      <div class="btn-row">
        <button class="btn primary" id="submitQuiz">Check answers →</button>
        <button class="btn ghost small" id="resetQuiz" type="button">Restart quiz ↺</button>
      </div>
      <div id="quizResult" style="margin-top:16px"></div>
    `;

    $('#resetQuiz').onclick = renderQuiz;
    $$('.quiz-option input', root).forEach(input => input.addEventListener('change', () => {
      const item = input.closest('.quiz-item');
      $$('.quiz-option', item).forEach(option => {
        option.classList.remove('answer-correct', 'answer-incorrect');
        option.querySelector('.answer-status')?.remove();
      });
    }));
    $('#submitQuiz').onclick = async e => {
      const answers = quizQuestions.map((_, i) => {
        const a = $(`input[name="q${i}"]:checked`);
        return a ? Number(a.value) : -1;
      });
      if (answers.includes(-1)) { toast('Please answer all four questions.'); return; }
      busy(e.currentTarget, true, 'Checking');
      try {
        const r = await api('/quiz/submit', json({ answers }));
        $$('.quiz-item', root).forEach((item, i) => {
          const selected = item.querySelector(`input[value="${answers[i]}"]`)?.closest('.quiz-option');
          if (!selected) return;
          selected.classList.remove('answer-correct', 'answer-incorrect');
          selected.querySelector('.answer-status')?.remove();
          const correct = r.feedback[i].correct;
          selected.classList.add(correct ? 'answer-correct' : 'answer-incorrect');
          const status = document.createElement('span');
          status.className = 'answer-status';
          status.textContent = correct ? '✓ Correct' : '✕ Incorrect';
          selected.append(status);
        });
        $('#quizResult').innerHTML = `
          <h3 style="margin:0 0 10px">${r.score} / ${r.total} correct · ${r.percent}%</h3>
          ${r.feedback.map((f, i) => `<p class="quiz-feedback ${f.correct ? 'ok' : 'no'}"><strong>${f.correct ? '✓ Correct' : '✕ Incorrect'} · Question ${i + 1}:</strong> ${esc(f.why)}</p>`).join('')}
        `;
      } catch (err) {
        toast(err.message);
      } finally {
        busy(e.currentTarget, false);
      }
    };
  }

  api('/quiz').then(q => { quizQuestions = q; renderQuiz(); }).catch(e => { $('#quiz').textContent = e.message; });
}

/* ---------------- DASHBOARD PAGE ---------------- */
if ($('#dashboardContent')) {
  let latestDashboard = null;

  function renderDonut(breakdown) {
    const entries = [
      ['Low', breakdown.Low || 0, '#63e6a5'],
      ['Medium', breakdown.Medium || 0, '#ffd071'],
      ['High', breakdown.High || 0, '#ff9f6b'],
      ['Critical', breakdown.Critical || 0, '#ff6b83'],
    ];
    const total = entries.reduce((acc, [, v]) => acc + v, 0);
    const r = 46;
    const c = 2 * Math.PI * r;
    let offset = 0;
    const circles = total ? entries.map(([, val, color]) => {
      if (!val) return '';
      const len = (val / total) * c;
      const seg = `<circle cx="62" cy="62" r="${r}" fill="none" stroke="${color}" stroke-width="16" stroke-dasharray="${len} ${c}" stroke-dashoffset="${-offset}" transform="rotate(-90 62 62)"/>`;
      offset += len;
      return seg;
    }).join('') : `<circle cx="62" cy="62" r="${r}" fill="none" stroke="#22314f" stroke-width="16"/>`;

    return `
      <div class="donut-wrap">
        <svg width="124" height="124" viewBox="0 0 124 124" aria-label="Risk distribution chart">
          <circle cx="62" cy="62" r="${r}" fill="none" stroke="#18253f" stroke-width="16"/>
          ${circles}
          <text x="62" y="59" text-anchor="middle" fill="#eef3ff" font-size="19" font-weight="800">${total}</text>
          <text x="62" y="75" text-anchor="middle" fill="#9aa8bd" font-size="9">SCANS</text>
        </svg>
        <div class="donut-legend">
          ${entries.map(([name, val, color]) => `
            <div class="donut-legend-row">
              <span><i class="dot" style="background:${color}"></i>${name}</span>
              <b>${val}</b>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function renderRing(pct, label, color) {
    const r = 30;
    const c = 2 * Math.PI * r;
    const dash = (Math.max(0, Math.min(100, pct)) / 100) * c;
    return `
      <div class="mastery-item">
        <svg width="76" height="76" viewBox="0 0 76 76">
          <circle cx="38" cy="38" r="${r}" fill="none" stroke="#1b2945" stroke-width="7"/>
          <circle cx="38" cy="38" r="${r}" fill="none" stroke="${color}" stroke-width="7" stroke-linecap="round" stroke-dasharray="${dash} ${c}" transform="rotate(-90 38 38)"/>
          <text x="38" y="42" text-anchor="middle" fill="#eef3ff" font-size="14" font-weight="800">${pct}%</text>
        </svg>
        <small>${esc(label)}</small>
      </div>
    `;
  }

  async function refreshDashboard() {
    try {
      const d = await api('/dashboard');
      latestDashboard = d;
      const lessonPct = d.lessons_total ? Math.round((d.lessons_completed / d.lessons_total) * 100) : 0;

      $('#dashboardContent').innerHTML = `
        <div class="kpi-grid">
          <div class="dash-card"><strong>${d.messages}</strong><span>Messages analyzed</span></div>
          <div class="dash-card"><strong>${d.screenshots}</strong><span>Screenshots OCR</span></div>
          <div class="dash-card"><strong>${d.scenarios}</strong><span>Scenarios completed</span></div>
          <div class="dash-card"><strong>${d.quiz_average}%</strong><span>Quiz avg (${d.quizzes})</span></div>
          <div class="dash-card"><strong>${d.permission_reviews || 0}</strong><span>Permission audits</span></div>
          <div class="dash-card"><strong>${d.lessons_completed}/${d.lessons_total}</strong><span>Lessons opened</span></div>
        </div>

        <div class="charts-row">
          <div class="panel chart-card">
            <h3>Scam Risk Distribution</h3>
            ${renderDonut(d.risk_breakdown || {})}
          </div>
          <div class="panel chart-card">
            <h3>Learning Readiness Rings</h3>
            <div class="mastery-rings">
              ${renderRing(lessonPct, 'Lessons Opened', '#50e1e5')}
              ${renderRing(d.simulator_average || 0, 'Simulator Safe %', '#a78bfa')}
              ${renderRing(d.quiz_average || 0, 'Quiz Average', '#63e6a5')}
            </div>
          </div>
        </div>

        <div class="dash-history-grid">
          <div class="panel dash-history">
            <h3>Recent analysis history</h3>
            ${d.history.length ? `
              <table>
                <thead><tr><th>TYPE</th><th>EXCERPT</th><th>LANG</th><th>RISK</th><th>WHEN</th></tr></thead>
                <tbody>
                  ${d.history.map(h => `
                    <tr>
                      <td>${esc(h.kind)}</td>
                      <td>${esc(h.input.slice(0, 62))}${h.input.length > 62 ? '…' : ''}</td>
                      <td>${esc(h.language || '—')}</td>
                      <td><span class="risk-pill risk-${esc(h.category)}">${esc(h.category)} · ${h.score}</span></td>
                      <td>${esc(h.created_at)}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            ` : '<p class="fine">No scans recorded yet. Try analyzing a sample message on the Scam Detector page.</p>'}
          </div>

          <div class="panel">
            <h3 style="margin:0 0 12px;font-size:15px">Recent activities</h3>
            <div class="timeline-list">
              ${d.activities.length ? d.activities.map(a => `
                <div class="timeline-item">
                  <b>${esc(a.kind)}</b>
                  <span>${esc(a.detail)}</span><br>
                  <small>${esc(a.created_at)}</small>
                </div>
              `).join('') : '<p class="fine">Quiz, simulator, permission, and lesson events appear here.</p>'}
            </div>
          </div>
        </div>
      `;
    } catch (e) {
      $('#dashboardContent').innerHTML = `<div class="panel">Dashboard unavailable: ${esc(e.message)}</div>`;
    }
  }

  $('#refreshDashboard')?.addEventListener('click', refreshDashboard);
  $('#exportDashboard')?.addEventListener('click', () => {
    if (!latestDashboard) return;
    const blob = new Blob([JSON.stringify(latestDashboard, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'cybershield-dashboard-report.json';
    a.click();
    toast('Dashboard summary exported as JSON.');
  });
  $('#resetDashboard')?.addEventListener('click', async () => {
    try {
      await api('/dashboard/reset', { method: 'POST' });
      toast('Local demo records cleared.');
      refreshDashboard();
    } catch (err) {
      toast(err.message);
    }
  });
  refreshDashboard();
}
