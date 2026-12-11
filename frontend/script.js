
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

const t = text => window.CyberShieldI18n?.t(text) ?? text;

// Dark is deliberate default; system preference never overrides it.
const savedTheme = localStorage.getItem('cybershield-theme') || 'dark';
document.documentElement.dataset.theme = savedTheme;

const header = $('.topbar');

if (header) {
  const controls = document.createElement('div');
  controls.className = 'account-controls';

  controls.innerHTML = `
    <button class="theme-toggle" type="button" aria-label="Switch color theme"></button>

    <select id="websiteLanguage" class="language-toggle" aria-label="Website language" data-i18n-ignore>
      <option value="en">Language: English</option>
      <option value="kn">ಭಾಷೆ: ಕನ್ನಡ</option>
      <option value="hi">भाषा: हिन्दी</option>
    </select>

    <button class="logout-button" type="button">${t('Log out')}</button>
  `;

  header.append(controls);

  const renderTheme = () => {
    controls.querySelector('.theme-toggle').textContent =
      t(document.documentElement.dataset.theme === 'dark' ? '☀ Light' : '◐ Dark');
  };

  renderTheme();
  window.addEventListener('cybershield:languagechange', renderTheme);

  controls.querySelector('.theme-toggle').onclick = () => {
    document.documentElement.dataset.theme =
      document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';

    localStorage.setItem('cybershield-theme', document.documentElement.dataset.theme);
    renderTheme();
  };

  controls.querySelector('.logout-button').onclick = async () => {
    await fetch('/api/auth/logout', { method: 'POST' });
    location.assign('/');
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
    const response = await fetch(`${API_CONFIG.baseUrl}${path}`, {
      ...options,
      signal: controller.signal
    });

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

  el.textContent = t(message);
  el.classList.add('show');

  setTimeout(() => el.classList.remove('show'), 2800);
}

function esc(s = '') {
  return String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  }[c]));
}

function busy(button, on, label) {
  if (!button) return;

  button.disabled = on;

  if (on) {
    button.dataset.old = button.innerHTML;
    button.innerHTML = `${esc(t(label || 'Working'))}…`;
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
const headerNav = $('#nav');

function fitHeaderNavigation() {
  if (!header || !headerNav) return;

  header.classList.remove('compact-nav');
  const shouldCollapse = window.innerWidth > 1240 &&
    headerNav.scrollWidth > headerNav.clientWidth + 1;
  header.classList.toggle('compact-nav', shouldCollapse);
}

fitHeaderNavigation();
window.addEventListener('resize', fitHeaderNavigation);
window.addEventListener('cybershield:languagechange', fitHeaderNavigation);
document.fonts?.ready?.then(fitHeaderNavigation);

if (menuBtn) {
  menuBtn.addEventListener('click', () => $('#nav')?.classList.toggle('open'));

  $$('#nav a').forEach(a => {
    a.addEventListener('click', () => $('#nav')?.classList.remove('open'));
  });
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
          ? t('● Local Engine + Groq AI Online')
          : t('● Local Engine + Fallback Guide Online');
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

    badge.textContent = ready
      ? t('● Tesseract OCR Ready')
      : t('◐ OCR Setup Optional (Text Ready)');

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
  if (msgEl && new URLSearchParams(location.search).has('context')) {
    try { const context=JSON.parse(localStorage.getItem('cyberShieldScenarioContext')||'null'); if(context?.description) { msgEl.value=context.description; if(countEl) countEl.textContent=`${msgEl.value.length} / 10,000`; } } catch (_) {}
  }
  const syncCount = () => {
    if (countEl && msgEl) {
      countEl.textContent = `${msgEl.value.length} / 10,000`;
    }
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
    ['dragenter', 'dragover'].forEach(ev => {
      dropzone.addEventListener(ev, e => {
        e.preventDefault();
        dropzone.classList.add('dragover');
      });
    });

    ['dragleave', 'drop'].forEach(ev => {
      dropzone.addEventListener(ev, e => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
      });
    });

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

    const color = r.score >= 55
      ? 'var(--red)'
      : r.score >= 30
        ? 'var(--amber)'
        : 'var(--green)';

    const matchedTermsHtml = (r.matched_terms && r.matched_terms.length)
      ? `<h4>${esc(t('Highlighted trigger terms'))}</h4>
         <div class="pill-row" data-i18n-ignore>${r.matched_terms.map(x => `<span class="term-pill">${esc(x)}</span>`).join('')}</div>`
      : '';

    const urlsHtml = (r.urls && r.urls.length)
      ? `<h4>${esc(t('URLs / links detected (non-clickable for safety)'))}</h4>
         <div class="pill-row" data-i18n-ignore>${r.urls.map(u => `<span class="url-pill">${esc(u)}</span>`).join('')}</div>`
      : '';

    const ruleBarsHtml = (r.rule_matches && r.rule_matches.length)
      ? `<h4>${esc(t('Signal weight breakdown'))}</h4>
         <div class="rule-bars">
           ${r.rule_matches.map(m => `
             <div class="rule-bar-item">
               <div class="rule-bar-top">
                 <span>${esc(t(m.label))}</span>
                 <b>+${m.weight} pts</b>
               </div>
               <div class="rule-bar-track">
                 <i style="width:${Math.min(100, m.weight * 3)}%"></i>
               </div>
             </div>
           `).join('')}
         </div>`
      : '';

    box.innerHTML = `
      <div class="result-header">
        <div class="meter" style="--score:${r.score};--meter-color:${color}" data-score="${r.score}"></div>

        <div class="risk-label">
          ${esc(t('AWARENESS INDICATOR'))}
          <b style="color:${color}">${esc(t(r.category))} ${esc(t('risk'))}</b>
          <span>${esc(t('Detected language'))}: ${esc(r.language || 'Unknown')}</span>
        </div>

        <button type="button" class="btn ghost small" id="askAiResult">
          ${esc(t('Ask AI about this ↗'))}
        </button>
      </div>

      ${extracted ? `<h4>${esc(t('Text extracted from screenshot'))}</h4><pre data-i18n-ignore>${esc(r.text)}</pre>` : ''}
      ${matchedTermsHtml}
      ${urlsHtml}
      ${ruleBarsHtml}

      <h4>${esc(t('Signals found'))}</h4>
      <ul>
        ${(r.indicators.length ? r.indicators : [t('No common signals found')])
          .map(x => `<li>${esc(t(x))}</li>`).join('')}
      </ul>

      <h4>${esc(t('Why this was flagged'))}</h4>
      <ul>${r.reasons.map(x => `<li>${esc(t(x))}</li>`).join('')}</ul>

      <h4>${esc(t('Safer next steps'))}</h4>
      <ul>${r.actions.map(x => `<li>${esc(t(x))}</li>`).join('')}</ul>

      <p>${esc(t(r.disclaimer))}</p>

      <button class="text-button" id="clearAnalysis" type="button">
        ${esc(t('Clear result'))}
      </button>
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

    $('#askAiResult').onclick = () => {
      openChatWithPrompt('Can you explain this CyberShield scam indicator result and what I should do next?');
    };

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
      renderAssessment(await api('/analyze/message', json({
        text: msgEl.value,
        language: $('#language').value
      })));
    } catch (err) {
      toast(err.message);
    } finally {
      busy(b, false);
    }
  });

  $('#analyzeImage').addEventListener('click', async e => {
    const b = e.currentTarget;
    const file = $('#image').files[0];

    if (!file) {
      toast('Choose an image first.');
      return;
    }

    busy(b, true, 'Reading screenshot');

    try {
      const fd = new FormData();
      fd.append('image', file);

      renderAssessment(
        await api('/analyze/screenshot', { method: 'POST', body: fd }, 55000),
        true
      );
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
  let sim = {
    scenario: null,
    index: 0,
    score: 0,
    answered: false,
    complete: false,
    selected: null,
    saved: false
  };

  const tr = text => {
    if (typeof text === 'string') {
      const suffix = ' What is the safest first move?';
      if (text.endsWith(suffix)) {
        const summary = text.slice(0, -suffix.length);
        return `${CyberShieldI18n.t(summary)} ${CyberShieldI18n.t(suffix.trim())}`;
      }
    }
    return CyberShieldI18n.t(text);
  };
  let scenarioQuery = '', scenarioCategory = 'All', scenarioDifficulty = 'All';

  async function loadSimulator() {
    try {
      const [scenData, dashData] = await Promise.all([
        api('/simulator/scenarios'),
        api('/dashboard')
      ]);

      scenarios = scenData;
      const reportCategory=$('#scamReportForm [name="category"]');
      if(reportCategory){const categories=[...new Set(scenarios.map(s=>s.category))];reportCategory.innerHTML=`<option value="Other">${esc(t('Other'))}</option>`+categories.map(c=>`<option value="${esc(c)}">${esc(t(c))}</option>`).join('');}
      completedMap = dashData.completed_scenarios || {};

      const badge = $('#simProgressBadge');

      if (badge) {
        const doneCount = Object.keys(completedMap).length;
        badge.replaceChildren(
          document.createTextNode(`${doneCount} / ${scenarios.length} `),
          document.createTextNode(tr('scenarios practiced')),
          document.createTextNode(` · ${dashData.simulator_average || 0}% `),
          document.createTextNode(tr('avg safe choices'))
        );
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
          <h3>${esc(tr('Choose an incident scenario'))}</h3>
          <span>${scenarios.length} ${esc(tr('SCENARIOS'))}</span>
        </div>

        <p class="sim-prompt" style="margin:10px 0 4px">
          ${esc(tr('Select any scenario below to practice recognizing pressure tactics and making safer choices.'))}
        </p>

        <div class="sim-card-grid">
          ${scenarios.filter(s=>(scenarioCategory==='All'||s.category===scenarioCategory)&&(scenarioDifficulty==='All'||s.difficulty===scenarioDifficulty)&&(!scenarioQuery||(s.title+' '+s.category+' '+s.summary).toLowerCase().includes(scenarioQuery.toLowerCase()))).map(s => {
            const stat = completedMap[s.id];

            return `
              <button type="button"
                class="sim-scenario-card scenario-start"
                data-id="${esc(s.id)}">

                <div class="sim-scenario-media">
                  <img
                    src="${esc(s.image || '/assets/images/feature-simulator.svg')}"
                    alt="${esc(tr(s.title))}">
                </div>

                <div class="sim-scenario-body">

                  <div class="sim-scenario-meta">
                    <span>
                      ${esc(tr(s.category || 'Scenario'))}
                      ·
                      ${esc(tr(s.difficulty || 'Beginner'))}
                    </span>

                    <span class="${stat ? 'sim-done-pill' : ''}">
                      ${stat
                        ? `✓ ${esc(tr('Best'))} ${stat.best_score}%`
                        : esc(tr(s.duration || '2 min'))}
                    </span>
                  </div>

                  <h4>${esc(tr(s.title))}</h4>

                  <p>
                    ${esc(tr(s.summary || 'Practice safe responses in 3 decisions.'))}
                  </p>

                  <span class="text-button">
                    ${esc(tr('Start scenario'))} →
                  </span>

                </div>
              </button>
            `;
          }).join('')}
        </div>
      `;
      $$('.scenario-start', root).forEach(b => b.onclick = () => {
        const selectedScenario=scenarios.find(s => s.id === b.dataset.id);
        sim = { scenario: scenarioDifficulty==='All'?selectedScenario:{...selectedScenario,difficulty:scenarioDifficulty}, index: 0, score: 0, answered: false, complete: false, selected: null, saved: false, attempt_id:null };
        localStorage.setItem('cyberShieldScenarioContext',JSON.stringify({description:sim.scenario.summary,category:sim.scenario.category}));
        api('/simulator/attempt',json({scenario:sim.scenario.id,difficulty:sim.scenario.difficulty||'Beginner'})).then(x=>sim.attempt_id=x.attempt_id).catch(err=>toast(err.message));
        renderSimulator();
      });
      const scenarioSearch = $('#scenarioSearch');
      if (scenarioSearch) scenarioSearch.oninput = e => { scenarioQuery=e.target.value; renderSimulator(); const field=$('#scenarioSearch'); if(field){field.focus();field.setSelectionRange(field.value.length,field.value.length);} };
      const scenarioCategorySelect=$('#scenarioCategory');
      if(scenarioCategorySelect) scenarioCategorySelect.onchange = e => { scenarioCategory=e.target.value; renderSimulator(); };
      const scenarioDifficultySelect=$('#scenarioDifficulty');
      if(scenarioDifficultySelect) scenarioDifficultySelect.onchange = e => { scenarioDifficulty=e.target.value; renderSimulator(); };
      const customScenarioForm=$('#customScenarioForm');
      if(customScenarioForm) customScenarioForm.onsubmit = async e => { e.preventDefault(); const form=e.currentTarget; const status=$('#customScenarioStatus'); const button=form.querySelector('button'); busy(button,true,'Generating'); try { const result=await api('/simulator/generate',json({description:form.description.value,difficulty:form.difficulty.value})); sim={scenario:result.scenario,index:0,score:0,answered:false,complete:false,selected:null,saved:false,attempt_id:null}; const attempt=await api('/simulator/attempt',json({scenario:sim.scenario.id,difficulty:sim.scenario.difficulty}));sim.attempt_id=attempt.attempt_id; status.textContent=`${result.source}. ${result.notice}`; localStorage.setItem('cyberShieldScenarioContext',JSON.stringify({description:result.safe_context,category:sim.scenario.category})); renderSimulator(); } catch(err) { status.textContent=err.message; } finally { busy(button,false); } };
      if (new URLSearchParams(location.search).has('custom')) {
        try { const context=JSON.parse(localStorage.getItem('cyberShieldScenarioContext')||'null'); if(context?.description) $('#customScenarioForm [name="description"]').value=context.description; } catch (_) {}
      }
      return;
    }

    const s = sim.scenario;

    /* COMPLETION SCREEN */
    if (sim.complete) {
      const pct = Math.round(sim.score / s.steps.length * 100);
      const color = pct >= 67 ? 'var(--green)' : 'var(--amber)';
      const recommendation = pct === 100 ? tr('You consistently chose safe responses. Keep verifying unexpected requests independently and protect authentication codes.') : pct >= 67 ? tr('You recognized several warning signs. Review the decisions you missed and pause before sharing information or approving a payment.') : tr('Practice spotting urgency, secrecy, and requests for codes or money. Verify through an official channel before acting.');

      root.innerHTML = `
        <div class="sim-title">
          <h3>${esc(tr(s.title))} — ${esc(tr('Complete'))}</h3>
          <span>${esc(tr('LEARNING SUMMARY'))}</span>
        </div>

        <div class="result-header" style="margin:22px 0">

          <div class="meter"
            style="--score:${pct};--meter-color:${color}"
            data-score="${pct}%">
          </div>

          <div class="risk-label">
            ${esc(tr('SAFE DECISION SCORE'))}

            <b style="color:${color}">
              ${sim.score}
              ${esc(tr('of'))}
              ${s.steps.length}
              ${esc(tr('safe decisions'))}
            </b>

            <span>
              ${esc(tr('Saved to your local SQLite dashboard'))}
            </span>
          </div>
        </div>
        <p class="sim-prompt">${esc(recommendation)}</p>
        <div class="btn-row">
          <button class="btn primary" id="simAgain">${esc(tr('Restart scenario ↺'))}</button>
          <button class="btn ghost" id="simOther">${esc(tr('Choose another scenario'))}</button>
          <a class="btn ghost" href="/visualizer?type=${encodeURIComponent(s.id)}">${esc(tr('Explore attack chain'))}</a>
          <a class="btn ghost" href="/detector?context=1">${esc(tr('Analyze suspicious message'))}</a>
          <a class="btn ghost" href="/learn">${esc(tr('Learn how to stay safe'))}</a>
          <button class="btn ghost" id="askScenarioAi">${esc(tr('Ask CyberShield AI'))}</button>
          <a class="btn ghost" href="/dashboard">${esc(tr('View Dashboard ↗'))}</a>
        </div>
      `;
      $('#simAgain').onclick = async () => { sim.index = 0; sim.score = 0; sim.answered = false; sim.complete = false; sim.selected = null; sim.saved = false; sim.attempt_id=null; try{const x=await api('/simulator/attempt',json({scenario:s.id,difficulty:s.difficulty||'Beginner'}));sim.attempt_id=x.attempt_id;}catch(err){toast(err.message);} renderSimulator(); };
      $('#askScenarioAi').onclick=()=>{window.cyberShieldChatContext={kind:'simulation',scenario:s.title,category:s.category,summary:s.summary};$('#chatToggle')?.click();};
      $('#simOther').onclick = () => { sim.scenario = null; loadSimulator(); };
      if (!sim.saved) {
        api('/simulator/progress', json({ scenario: s.id, score: pct, attempt_id:sim.attempt_id })).catch(err => toast(err.message));
        sim.saved = true;
      }

      return;
    }

    /* ACTIVE SCENARIO */
    const step = s.steps[sim.index];
    const o = sim.selected === null
      ? null
      : step.options[sim.selected];

    root.innerHTML = `
      <div class="sim-active-head">

        <img
          src="${esc(s.image || '/assets/images/feature-simulator.svg')}"
          alt="${esc(tr(s.title))}"
          class="sim-active-thumb">

        <div style="flex:1">

          <div class="sim-title">
            <h3>${esc(tr(s.title))}</h3>

            <span>
              ${esc(tr('DECISION'))}
              ${sim.index + 1} / ${s.steps.length}
            </span>
          </div>

          <div class="riskbar">
            <i style="
              width:${(sim.index + (sim.answered ? 1 : 0)) / s.steps.length * 100}%;
              background:linear-gradient(90deg,var(--cyan),var(--blue))">
            </i>
          </div>

        </div>
      </div>
      <p class="sim-prompt">${esc(tr(step.prompt))}</p>
      <p class="fine">${esc(tr(s.difficulty==='Beginner'?'Beginner: look for clear urgency, secrecy, and requests for private information.':s.difficulty==='Advanced'?'Advanced: weigh the sender, channel, requested action, and possible consequences together.':'Intermediate: compare the request with a trusted, independent way to verify it.'))}</p>
      <div class="choice-list">

        ${step.options.map((x, i) => `
          <button
            class="choice sim-choice ${
              sim.answered && i === sim.selected
                ? (x.safe ? 'answer-correct' : 'answer-incorrect')
                : ''
            }"
            data-i="${i}"
            ${sim.answered ? 'disabled' : ''}>

            ${
              sim.answered && i === sim.selected
                ? (x.safe
                    ? '<span class="answer-symbol" aria-label="Correct">✓</span> '
                    : '<span class="answer-symbol" aria-label="Incorrect">✕</span> ')
                : ''
            }

            ${esc(tr(x.text))}

          </button>
        `).join('')}

      </div>

      ${
        sim.answered
          ? `
            <div class="feedback ${o.safe ? 'good' : 'bad'}" role="status">

              <b>
                ${
                  o.safe
                    ? `✓ ${esc(tr('Correct — good choice'))}`
                    : `✕ ${esc(tr('Incorrect — pause and reconsider'))}`
                }
              </b>.

              ${esc(tr(o.feedback))}

            </div>
          `
          : ''
      }

      <div class="sim-footer">

        <span class="step-label">

          ${sim.score}
          ${esc(tr('SAFE DECISIONS'))}
          ·

          <button
            type="button"
            class="text-button"
            id="simBack">

            ← ${esc(tr('All scenarios'))}

          </button>

        </span>

        ${
          sim.answered
            ? `
              <button id="simNext" class="btn primary small">

                ${
                  sim.index === s.steps.length - 1
                    ? esc(tr('Finish scenario'))
                    : esc(tr('Next decision'))
                }

                →

              </button>
            `
            : ''
        }

      </div>
    `;

    $('#simBack').onclick = () => {
      sim.scenario = null;
      renderSimulator();
    };

    $$('.sim-choice', root).forEach(button => {
      button.onclick = () => {
        if (sim.answered) return;

        sim.selected = Number(button.dataset.i);
        sim.answered = true;

        if (step.options[sim.selected].safe) {
          sim.score++;
        }

        renderSimulator();
      };
    });

    if (sim.answered) {
      $('#simNext').onclick = () => {
        if (sim.index === s.steps.length - 1) {
          sim.complete = true;
        } else {
          sim.index++;
          sim.answered = false;
          sim.selected = null;
        }

        renderSimulator();
      };
    }
  }

  loadSimulator();
}


if ($('#scamReportForm')) {
  $('#scamReportForm').onsubmit = async e => {
    e.preventDefault(); const form=e.currentTarget; const status=$('#reportStatus'); const button=form.querySelector('button');
    busy(button,true,'Submitting');
    try { const data=Object.fromEntries(new FormData(form).entries()); data.anonymous=form.anonymous.checked; await api('/reports',json(data)); status.textContent=t('Report submitted. This is not an official complaint.'); form.description.value=''; }
    catch(err) { status.textContent=err.message; } finally { busy(button,false); }
  };
}

/* ---------------- ADMIN AGGREGATED ANALYTICS ---------------- */
if ($('#adminMetrics')) {
  let adminData = null;
  let trendMode='daily';
  const toYmd = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
  const now = new Date(); $('#adminEnd').value=toYmd(now); const monthAgo=new Date(now);monthAgo.setDate(monthAgo.getDate()-30);$('#adminStart').value=toYmd(monthAgo);
  function applyAdminPeriod(){const value=$('#adminPeriod').value;if(value==='custom')return;const end=new Date();const start=new Date(end);if(value==='today')start.setDate(start.getDate());else start.setDate(start.getDate()-Number(value)+1);$('#adminStart').value=toYmd(start);$('#adminEnd').value=toYmd(end);}
  const download = (name,content,type) => {const blob=new Blob([content],{type});const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download=name;link.click();URL.revokeObjectURL(link.href);};
  async function refreshAdmin(){
    const selectedCategory=$('#adminCategory').value;
    const params=new URLSearchParams();for(const [id,key] of [['adminStart','start'],['adminEnd','end'],['adminCategory','category'],['adminRisk','risk'],['adminActivity','activity']]) if($('#'+id).value)params.set(key,$('#'+id).value);
    const status=$('#adminStatus');status.textContent='Loading…';
    try {
      adminData=await api('/admin/analytics?'+params.toString());
      const cats=[...new Set(adminData.categories.map(x=>x.category))];$('#adminCategory').innerHTML='<option value="">All categories</option>'+cats.map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join('');if(cats.includes(selectedCategory))$('#adminCategory').value=selectedCategory;
      const k=adminData.kpis;const metrics=[['Registered users',k.registered_users],['Active users',k.active_users],['User-submitted reports',k.scam_reports],['Text analyses',k.messages_analyzed],['Screenshot analyses',k.screenshots_analyzed],['Simulations attempted',k.simulations_attempted],['Simulations completed',k.simulations_completed],['Average safe decisions',`${k.average_safe_decision}%`],['Quiz participants',k.quiz_participants],['Average quiz score',`${k.average_quiz_score}%`],['Permission audits',k.permission_audits],['Learning modules accessed',k.learning_modules_accessed],['Top detected category',k.top_detected_category||'No data']];
      const max=Math.max(1,...adminData.categories.map(x=>x.n));const rmax=Math.max(1,...adminData.risk_distribution.map(x=>x.n));
      $('#adminMetrics').innerHTML=`<div class="admin-kpi-grid">${metrics.map(([label,value])=>`<article class="panel admin-kpi"><span>${esc(label)}</span><strong>${esc(value)}</strong></article>`).join('')}</div>
        <div class="admin-chart-grid"><article class="panel chart-card"><h3>Automated detections by category</h3>${adminData.categories.length?adminData.categories.map(x=>`<div class="admin-bar-row"><span>${esc(x.category)}</span><i><b style="width:${Math.max(2,x.n/max*100)}%"></b></i><strong>${x.n}</strong></div>`).join(''):'<p class="empty-state">No analysis records for this period.</p>'}<p class="fine">Rule based awareness indicators; not confirmed incidents.</p></article>
        <article class="panel chart-card"><h3>Risk indicator distribution</h3>${['Low','Medium','High','Critical'].map(level=>{const row=adminData.risk_distribution.find(x=>x.category===level);const n=row?.n||0;return `<div class="admin-bar-row"><span>${level}</span><i><b class="risk-${level}" style="width:${Math.max(n?2:0,n/rmax*100)}%"></b></i><strong>${n}</strong></div>`}).join('')}<h3 class="admin-subhead">Text vs screenshot analysis</h3><p>Text: ${k.messages_analyzed} · Screenshot: ${k.screenshots_analyzed}</p><h3 class="admin-subhead">User-submitted reports by category</h3>${adminData.reported_categories.length?adminData.reported_categories.map(x=>`<div class="admin-bar-row"><span>${esc(x.category)}</span><i><b style="width:${Math.max(2,x.n/Math.max(1,...adminData.reported_categories.map(y=>y.n))*100)}%"></b></i><strong>${x.n}</strong></div>`).join(''):'<p>No user reports in this period.</p>'}</article>
        <article class="panel chart-card"><h3>Detection trend · ${trendMode}</h3><div class="scenario-tools"><button class="btn ghost small" data-trend="daily">Daily</button><button class="btn ghost small" data-trend="weekly">Weekly</button><button class="btn ghost small" data-trend="monthly">Monthly</button></div>${(()=>{const rows=trendMode==='daily'?adminData.trends:trendMode==='weekly'?adminData.weekly_trends:adminData.monthly_trends; if(!rows.length)return '<p class="empty-state">No detection activity in this period.</p>';const maxValue=Math.max(1,...rows.map(x=>x.reports));const points=rows.map((x,i)=>`${rows.length===1?300:30+i*540/(rows.length-1)},${130-x.reports/maxValue*110}`).join(' ');return `<p class="fine">Automated analysis indicators recorded in this period.</p><svg viewBox="0 0 600 160" role="img" aria-label="${trendMode} scam detection indicator trend"><polyline fill="none" stroke="var(--cyan)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" points="${points}"/>${rows.map((x,i)=>{const px=rows.length===1?300:30+i*540/(rows.length-1),py=130-x.reports/maxValue*110;return `<circle cx="${px}" cy="${py}" r="4" fill="var(--blue)"/>`}).join('')}</svg><div class="admin-trend-labels"><span>${esc(rows[0].day||rows[0].week||rows[0].month)}</span><span>${esc(rows[rows.length-1].day||rows[rows.length-1].week||rows[rows.length-1].month)}</span></div>`})()}</article>
        <article class="panel chart-card"><h3>Learning and practice</h3><p>Quiz participants: ${k.quiz_participants}</p><div class="riskbar"><i style="width:${k.average_quiz_score}%"></i></div><p>Average quiz score: ${k.average_quiz_score}%</p><p>Simulation completion count: ${k.simulations_completed} of ${k.simulations_attempted} attempts</p><div class="riskbar"><i style="width:${k.average_safe_decision}%"></i></div><p>Average safe decisions: ${k.average_safe_decision}%</p><h3 class="admin-subhead">Most attempted and challenging scenarios</h3>${adminData.scenario_performance.length?adminData.scenario_performance.slice(0,8).map(x=>`<div class="admin-bar-row"><span>${esc(x.scenario)}</span><i><b style="width:${Math.max(2,(x.avg_safe_score||0))}%"></b></i><strong>${x.avg_safe_score||0}%</strong></div>`).join(''):'<p>No completed simulation data.</p>'}<h3 class="admin-subhead">Frequently detected warning signs</h3>${adminData.warning_signs.length?adminData.warning_signs.map(x=>`<div class="admin-bar-row"><span>${esc(x.name)}</span><i><b style="width:${Math.max(2,x.count/Math.max(1,...adminData.warning_signs.map(a=>a.count))*100)}%"></b></i><strong>${x.count}</strong></div>`).join(''):'<p>No warning signal data.</p>'}</article></div>
        ${adminData.empty?'<div class="panel empty-state">No activity is recorded for this date range. Metrics show actual database records only.</div>':''}`;
      $('#adminReports').innerHTML=adminData.reports.length?adminData.reports.map(r=>`<tr><td>${esc(r.category)}</td><td>${esc(r.channel)}</td><td>${esc(r.incident_date||'Not provided')}</td><td>${esc(r.description)}</td></tr>`).join(''):'<tr><td colspan="4">No user-submitted reports for this period.</td></tr>';
      $('#adminReportTrend').innerHTML=adminData.report_trends.length?adminData.report_trends.map(x=>`<div class="admin-bar-row"><span>${esc(x.day)}</span><i><b style="width:${Math.max(2,x.reports/Math.max(1,...adminData.report_trends.map(t=>t.reports))*100)}%"></b></i><strong>${x.reports}</strong></div>`).join(''):'<p class="empty-state">No submitted reports in this date range.</p>';
      $('#adminActivityRows').innerHTML=adminData.recent_activity.length?adminData.recent_activity.map(r=>`<tr><td>${esc(r.kind)}</td><td>${esc(r.scam_category||'Unclassified')}</td><td>${esc(r.category)} · ${r.score}/100</td><td>${esc(r.created_at)}</td></tr>`).join(''):'<tr><td colspan="4">No automated analysis activity for this period.</td></tr>';
      $('#adminConcepts').innerHTML=adminData.misunderstood_concepts.length?adminData.misunderstood_concepts.map(x=>`<div class="admin-bar-row"><span>${esc(x.topic)}</span><i><b style="width:${Math.max(2,x.misses/Math.max(1,...adminData.misunderstood_concepts.map(c=>c.misses))*100)}%"></b></i><strong>${x.misses}</strong></div>`).join(''):'<p class="empty-state">No quiz response detail is recorded for this period yet.</p>';
      $$('[data-trend]').forEach(b=>b.onclick=()=>{trendMode=b.dataset.trend;refreshAdmin();});
      status.textContent=`Updated ${new Date().toLocaleTimeString()}`;
    } catch(e){status.textContent=e.message;$('#adminMetrics').innerHTML=`<div class="panel empty-state">Analytics unavailable: ${esc(e.message)}</div>`;}
  }
  $('#adminRefresh').onclick=refreshAdmin;$('#adminCategory').onchange=refreshAdmin;$('#adminRisk').onchange=refreshAdmin;$('#adminActivity').onchange=refreshAdmin;$('#adminPeriod').onchange=()=>{applyAdminPeriod();refreshAdmin();};$('#adminStart').onchange=()=>{$('#adminPeriod').value='custom';};$('#adminEnd').onchange=()=>{$('#adminPeriod').value='custom';};
  $('#adminJson').onclick=()=>{if(adminData)download('cybershield-analytics.json',JSON.stringify(adminData,null,2),'application/json');};
  $('#adminCsv').onclick=()=>{if(!adminData)return;const rows=[['KPI','Value'],...Object.entries(adminData.kpis),[],['Automated category','count'],...adminData.categories.map(x=>[x.category,x.n]),[],['User-submitted report category','count'],...adminData.reported_categories.map(x=>[x.category,x.n]),[],['Risk indicator','count'],...adminData.risk_distribution.map(x=>[x.category,x.n]),[],['Daily detection date','detections'],...adminData.trends.map(x=>[x.day,x.reports]),[],['Daily report date','user reports'],...adminData.report_trends.map(x=>[x.day,x.reports]),[],['Weekly period','detections'],...adminData.weekly_trends.map(x=>[x.week,x.reports]),[],['Monthly period','detections'],...adminData.monthly_trends.map(x=>[x.month,x.reports]),[],['Warning signal','count'],...adminData.warning_signs.map(x=>[x.name,x.count]),[],['Scenario','attempts','average safe score'],...adminData.scenario_performance.map(x=>[x.scenario,x.attempts,x.avg_safe_score])];download('cybershield-analytics.csv',rows.map(r=>r.map(v=>`"${String(v??'').replaceAll('"','""')}"`).join(',')).join('\r\n'),'text/csv');};
  refreshAdmin();
}


/* ---------------- ATTACK CHAIN VISUALIZER PAGE ---------------- */

if ($('#chainNodes')) {
  let chain = [];
  let chainIndex = 0;
  let chainContext = '';
  let currentRiskStage = null;

  async function loadChain() {
    const type = $('#chainType').value;

    $$('.pill-tab[data-chain]').forEach(p => {
      p.classList.toggle('active', p.dataset.chain === type);
    });

    try {
      chain = await api(`/attack-chain?type=${encodeURIComponent(type)}`);
      chainIndex = 0;
      currentRiskStage = null;
      chainContext = $('#chainType').selectedOptions[0]?.textContent || type;
      $('#chainAssessment').textContent = '';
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
        <strong>${esc(t(x.title))}</strong>
      </div>
    `).join('');

    $$('.chain-node', nodes).forEach(n => {
      n.onclick = () => {
        chainIndex = Number(n.dataset.i);
        renderChain();
      };
    });

    const x = chain[chainIndex];

    $('#chainProgress').textContent =
      `${t('STAGE')} ${chainIndex + 1} / ${chain.length}`;

    $('#chainPrev').disabled = chainIndex === 0;
    $('#chainNext').disabled = chainIndex === chain.length - 1;
    const riskClass = x.risk_level === 'Critical' ? 'Critical' : x.risk_level === 'High' ? 'High' : x.risk_level === 'Medium' ? 'Medium' : 'Low';
    $('#chainDetail').innerHTML = `
      <div class="chain-detail-head">
        <h3>${esc(t('Stage'))} ${chainIndex + 1}: ${esc(t(x.title))}</h3>
        <span class="risk-pill risk-${riskClass}">
          ${esc(t(x.risk_level || 'Elevated'))} ${esc(t('Escalation'))}
        </span>
      </div>

      <p style="color:#d6e2f5;margin:0 0 10px">
        ${esc(t(x.explanation))}
      </p>

      ${x.example ? `
        <div class="chain-example">
          ${esc(t('Example tactic:'))} ${esc(t(x.example))}
        </div>
      ` : ''}

      <div class="chain-split">
        <div class="chain-box warn">
          <b>${esc(t('Warning sign:'))}</b><br>
          ${esc(t(x.warning))}
        </div>

        <div class="chain-box safe">
          <b>${esc(t('Prevention checkpoint:'))}</b><br>
          ${esc(t(x.prevention))}
        </div>
      </div>
    `;
    $('#practiceChain').href = `/simulator?scenario=${encodeURIComponent($('#chainType').value)}`;
    $('#analyzeMessageLink').href = `/detector?context=1`;
  }

  const requestedType = new URLSearchParams(location.search).get('type');

  if (requestedType && ['phishing', 'kyc', 'arrest'].includes(requestedType)) {
    $('#chainType').value = requestedType;
  }

  $$('.pill-tab[data-chain]').forEach(p => {
    p.onclick = () => {
      $('#chainType').value = p.dataset.chain;
      loadChain();
    };
  });

  $('#chainType').onchange = loadChain;

  $('#chainPrev').onclick = () => {
    chainIndex = Math.max(0, chainIndex - 1);
    renderChain();
  };

  $('#chainNext').onclick = () => {
    chainIndex = Math.min(chain.length - 1, chainIndex + 1);
    renderChain();
  };

  $('#chainReset').onclick = () => {
    chainIndex = 0;
    renderChain();
  };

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
          <strong>${esc(t(p.name))}</strong>
        </div>

        <span class="sev-tag sev-${esc(p.severity || 'Standard')}">
          ${esc(t(p.severity || 'Standard'))}
        </span>

        <small>${esc(t(p.allows))}</small>
      </label>
    `).join('');
  }).catch(e => toast(e.message));

  async function runPermissionAnalysis(btn = null) {
    const ids = $$('#permissionCards input:checked').map(x => x.value);

    busy(btn, true, 'Reviewing');

    try {
      const r = await api('/permissions/analyze', json({ permissions: ids }));

      const comboHtml = (r.combination_warnings && r.combination_warnings.length)
        ? r.combination_warnings.map(w => `
            <div class="combo-warn">
              <b>${esc(t('Combination alert:'))}</b> ${esc(t(w))}
            </div>
          `).join('')
        : '';

      $('#permissionResult').innerHTML = `
        <div class="perm-result">
          <div class="eyebrow">${esc(t('COMBINED AWARENESS INDICATOR'))}</div>

          <h3 style="margin:6px 0">
            ${r.risk} / 100 · ${esc(t(r.category))}
          </h3>

          <div class="riskbar"><i style="width:${r.risk}%"></i></div>

          <p style="font-size:11.5px;color:var(--muted)">
            ${esc(t(r.recommendation))}
          </p>

          ${comboHtml}

          ${r.permissions.map(p => `
            <article>
              <h4>${esc(t(p.name))}</h4>

              <p>
                <b>${esc(t('Allows:'))}</b> ${esc(t(p.allows))}
                <b>${esc(t('Legitimate use:'))}</b> ${esc(t(p.legit))}
              </p>

              <p>
                <b>${esc(t('Possible misuse:'))}</b> ${esc(t(p.risk))}
              </p>

              <p>
                <b>${esc(t('Safety:'))}</b> ${esc(t(p.tip))}
              </p>
            </article>
          `).join('') || `
            <p>${esc(t('No permissions selected. Select cards to see individual explanations.'))}</p>
          `}

          <div class="btn-row">
            <button type="button" class="btn ghost small" id="askAiPerm">
              ${esc(t('Ask AI about these permissions ↗'))}
            </button>
          </div>

          <p style="font-size:10.5px;color:var(--muted);margin-top:12px">
            ${esc(t(r.disclaimer))}
          </p>
        </div>
      `;

      window.cyberShieldChatContext = {
        kind: 'permission_analysis',
        risk: r.risk,
        category: r.category,
        permissions: r.permissions.map(x => x.name),
      };

      $('#askAiPerm')?.addEventListener('click', () => {
        openChatWithPrompt('Are these app permissions risky together?');
      });

    } catch (err) {
      toast(err.message);
    } finally {
      busy(btn, false);
    }
  }

  $$('[data-preset]').forEach(btn => {
    btn.addEventListener('click', () => {
      $$('[data-preset]').forEach(b => b.classList.toggle('active', b === btn));

      const list = PRESETS[btn.dataset.preset] || [];

      $$('#permissionCards input').forEach(cb => {
        cb.checked = list.includes(cb.value);
      });

      runPermissionAnalysis($('#analyzePermissions'));
    });
  });

  $('#resetPermissions').onclick = () => {
    $$('[data-preset]').forEach(b => b.classList.remove('active'));

    $$('#permissionCards input').forEach(x => {
      x.checked = false;
    });

    window.cyberShieldChatContext = null;

    $('#permissionResult').innerHTML = `
      <div class="empty-state">
        ${esc(t('Selection cleared. Choose permissions to review their consequences.'))}
      </div>
    `;
  };

  $('#analyzePermissions').onclick = e => {
    runPermissionAnalysis(e.currentTarget);
  };
}

/* ---------------- LEARN & QUIZ PAGE ---------------- */

if ($('#quiz')) {
  let quizQuestions = [];

  function syncLessons() {
    api('/dashboard').then(d => {
      const doneSet = new Set(d.completed_lessons || []);
      const badge = $('#lessonProgressBadge');

      if (badge) {
        badge.replaceChildren(
          document.createTextNode(`${doneSet.size} / ${d.lessons_total || 6} `),
          document.createTextNode(t('lessons completed'))
        );
      }

      $$('[data-status]').forEach(el => {
        const isDone = doneSet.has(el.dataset.status);

        el.textContent = isDone ? t('Completed ✓') : t('Open');
        el.classList.toggle('done', isDone);
      });
    }).catch(() => {});
  }

  syncLessons();

  $$('.lesson-visual-grid details').forEach(details => {
    details.addEventListener('toggle', async () => {
      if (!details.open) return;

      try {
        await api('/learning/progress', json({
          lesson: details.dataset.lesson
        }));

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
        ${q.topic ? `<span class="quiz-topic">${esc(t(q.topic))}</span>` : ''}

        <h4>${i + 1}. ${esc(t(q.q))}</h4>

        ${q.options.map((o, j) => `
          <label class="quiz-option">
            <input type="radio" name="q${i}" value="${j}">
            ${esc(t(o))}
          </label>
        `).join('')}
      </div>
    `).join('') + `
      <div class="btn-row">
        <button class="btn primary" id="submitQuiz">
          ${esc(t('Check answers →'))}
        </button>

        <button class="btn ghost small" id="resetQuiz" type="button">
          ${esc(t('Restart quiz ↺'))}
        </button>
      </div>

      <div id="quizResult" style="margin-top:16px"></div>
    `;

    $('#resetQuiz').onclick = renderQuiz;

    $$('.quiz-option input', root).forEach(input => {
      input.addEventListener('change', () => {
        const item = input.closest('.quiz-item');

        $$('.quiz-option', item).forEach(option => {
          option.classList.remove('answer-correct', 'answer-incorrect');
          option.querySelector('.answer-status')?.remove();
        });
      });
    });

    $('#submitQuiz').onclick = async e => {
      const answers = quizQuestions.map((_, i) => {
        const a = $(`input[name="q${i}"]:checked`);
        return a ? Number(a.value) : -1;
      });

      if (answers.includes(-1)) {
        toast('Please answer all four questions.');
        return;
      }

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
          status.textContent = correct ? t('✓ Correct') : t('✕ Incorrect');

          selected.append(status);
        });

        $('#quizResult').innerHTML = `
          <h3 style="margin:0 0 10px">
            ${r.score} / ${r.total} ${esc(t('correct'))} · ${r.percent}%
          </h3>

          ${r.feedback.map((f, i) => `
            <p class="quiz-feedback ${f.correct ? 'ok' : 'no'}">
              <strong>
                ${f.correct ? '✓ ' + esc(t('Correct')) : '✕ ' + esc(t('Incorrect'))}
                · ${esc(t('Question'))} ${i + 1}:
              </strong>
              ${esc(t(f.why))}
            </p>
          `).join('')}
        `;

      } catch (err) {
        toast(err.message);
      } finally {
        busy(e.currentTarget, false);
      }
    };
  }

  api('/quiz')
    .then(q => {
      quizQuestions = q;
      renderQuiz();
    })
    .catch(e => {
      $('#quiz').textContent = e.message;
    });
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

    const circles = total
      ? entries.map(([, val, color]) => {
          if (!val) return '';

          const len = (val / total) * c;

          const seg = `
            <circle cx="62" cy="62" r="${r}"
              fill="none"
              stroke="${color}"
              stroke-width="16"
              stroke-dasharray="${len} ${c}"
              stroke-dashoffset="${-offset}"
              transform="rotate(-90 62 62)"/>
          `;

          offset += len;
          return seg;
        }).join('')
      : `
        <circle cx="62" cy="62" r="${r}"
          fill="none" stroke="#22314f" stroke-width="16"/>
      `;

    return `
      <div class="donut-wrap">
        <svg width="124" height="124" viewBox="0 0 124 124" aria-label="${esc(t('Risk distribution chart'))}">
          <circle cx="62" cy="62" r="${r}" fill="none" stroke="#18253f" stroke-width="16"/>
          ${circles}

          <text x="62" y="59" text-anchor="middle" fill="#eef3ff" font-size="19" font-weight="800">${total}</text>
          <text x="62" y="75" text-anchor="middle" fill="#9aa8bd" font-size="9">${esc(t('SCANS'))}</text>
        </svg>

        <div class="donut-legend">
          ${entries.map(([name, val, color]) => `
            <div class="donut-legend-row">
              <span>
                <i class="dot" style="background:${color}"></i>
                ${esc(t(name))}
              </span>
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

          <circle cx="38" cy="38" r="${r}" fill="none"
            stroke="${color}" stroke-width="7" stroke-linecap="round"
            stroke-dasharray="${dash} ${c}"
            transform="rotate(-90 38 38)"/>

          <text x="38" y="42" text-anchor="middle" fill="#eef3ff" font-size="14" font-weight="800">${pct}%</text>
        </svg>

        <small>${esc(t(label))}</small>
      </div>
    `;
  }

  async function refreshDashboard() {
    try {
      const d = await api('/dashboard');

      latestDashboard = d;

      const lessonPct = d.lessons_total
        ? Math.round((d.lessons_completed / d.lessons_total) * 100)
        : 0;

      $('#dashboardContent').innerHTML = `
        <div class="kpi-grid">
          <div class="dash-card"><strong>${d.messages}</strong><span>Messages analyzed</span></div>
          <div class="dash-card"><strong>${d.screenshots}</strong><span>Screenshots OCR</span></div>
          <div class="dash-card"><strong>${d.scenarios_attempted || 0}</strong><span>Scenarios attempted</span></div>
          <div class="dash-card"><strong>${d.scenarios}</strong><span>Scenarios completed</span></div>
          <div class="dash-card"><strong>${d.quiz_average}%</strong><span>Quiz avg (${d.quizzes})</span></div>
          <div class="dash-card"><strong>${d.permission_reviews || 0}</strong><span>Permission audits</span></div>
          <div class="dash-card"><strong>${d.lessons_completed}/${d.lessons_total}</strong><span>Lessons opened</span></div>
        </div>

        <div class="charts-row">
          <div class="panel chart-card">
            <h3>${esc(t('Scam Risk Distribution'))}</h3>
            ${renderDonut(d.risk_breakdown || {})}
          </div>

          <div class="panel chart-card">
            <h3>${esc(t('Learning Readiness Rings'))}</h3>

            <div class="mastery-rings">
              ${renderRing(lessonPct, 'Lessons Opened', '#50e1e5')}
              ${renderRing(d.simulator_average || 0, 'Simulator Safe %', '#a78bfa')}
              ${renderRing(d.quiz_average || 0, 'Quiz Average', '#63e6a5')}
            </div>
          </div>
        </div>

        <div class="dash-history-grid">
          <div class="panel dash-history">
            <h3>${esc(t('Recent analysis history'))}</h3>

            ${d.history.length ? `
              <table>
                <thead>
                  <tr>
                    <th>${esc(t('TYPE'))}</th>
                    <th>${esc(t('EXCERPT'))}</th>
                    <th>${esc(t('LANG'))}</th>
                    <th>${esc(t('RISK'))}</th>
                    <th>${esc(t('WHEN'))}</th>
                  </tr>
                </thead>

                <tbody>
                  ${d.history.map(h => `
                    <tr>
                      <td>${esc(t(h.kind))}</td>
                      <td data-i18n-ignore>${esc(h.input.slice(0, 62))}${h.input.length > 62 ? '…' : ''}</td>
                      <td>${esc(h.language || '—')}</td>
                      <td>
                        <span class="risk-pill risk-${esc(h.category)}">
                          ${esc(t(h.category))} · ${h.score}
                        </span>
                      </td>
                      <td>${esc(h.created_at)}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            ` : `
              <p class="fine">
                ${esc(t('No scans recorded yet. Try analyzing a sample message on the Scam Detector page.'))}
              </p>
            `}
          </div>

          <div class="panel">
            <h3 style="margin:0 0 12px;font-size:15px">
              ${esc(t('Recent activities'))}
            </h3>

            <div class="timeline-list">
              ${d.activities.length ? d.activities.map(a => `
                <div class="timeline-item">
                  <b>${esc(t(a.kind))}</b>
                  <span>${esc(t(a.detail))}</span><br>
                  <small>${esc(a.created_at)}</small>
                </div>
              `).join('') : `
                <p class="fine">
                  ${esc(t('Quiz, simulator, permission, and lesson events appear here.'))}
                </p>
              `}
            </div>
          </div>
        </div>
      `;

    } catch (e) {
      $('#dashboardContent').innerHTML = `
        <div class="panel">
          ${esc(t('Dashboard unavailable:'))} ${esc(e.message)}
        </div>
      `;
    }
  }

  $('#refreshDashboard')?.addEventListener('click', refreshDashboard);

  $('#exportDashboard')?.addEventListener('click', () => {
    if (!latestDashboard) return;

    const blob = new Blob(
      [JSON.stringify(latestDashboard, null, 2)],
      { type: 'application/json' }
    );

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
