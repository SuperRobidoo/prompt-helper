/* ── State ── */
let sessionId = null;
let currentQuestions = [];
let allAnswered = []; // [{round, question, answer, skipped}]
let roundNumber = 0;

/* ── DOM refs ── */
const $ = id => document.getElementById(id);

const descriptionInput  = $('description');
const generateBtn       = $('generateBtn');

const workspace         = $('workspace');
const draftSection      = $('draftSection');
const draftOutput       = $('draftOutput');
const promptLabel       = $('promptLabel');
const optimizeBtn       = $('optimizeBtn');

const questionsSection  = $('questionsSection');
const answeredLog       = $('answeredLog');
const questionList      = $('questionList');
const currentQuestions_ = $('currentQuestions');
const extraContextInput = $('extraContext');
const suggestionsSection = $('suggestionsSection');
const suggestionList    = $('suggestionList');
const updateBtn         = $('updateBtn');
const finishBtn         = $('finishBtn');
const applyOptBtn       = $('applyOptBtn');
const dismissOptBtn     = $('dismissOptBtn');

const finalSection      = $('finalSection');
const finalOutput       = $('finalOutput');
const copyBtn           = $('copyBtn');
const newBtn            = $('newBtn');

const errorBanner       = $('errorBanner');

/* ── Helpers ── */
function setLoading(btn, loading) {
  btn.disabled = loading;
  const spinner = btn.querySelector('.spinner');
  if (spinner) spinner.classList.toggle('hidden', !loading);
}

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.add('error');
  errorBanner.classList.remove('hidden');
}

function clearError() {
  errorBanner.classList.remove('error');
  errorBanner.classList.add('hidden');
}

async function apiFetch(path, body) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

function escapeHtml(str) {
  return (str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/* ── Render answered log ── */
function renderAnsweredLog() {
  if (!allAnswered.length) {
    answeredLog.classList.add('hidden');
    return;
  }

  answeredLog.classList.remove('hidden');
  answeredLog.innerHTML = '';

  // Group by round
  const rounds = {};
  allAnswered.forEach(item => {
    if (!rounds[item.round]) rounds[item.round] = [];
    rounds[item.round].push(item);
  });

  Object.keys(rounds).sort((a, b) => a - b).forEach(r => {
    const group = document.createElement('div');
    group.className = 'answered-round';

    const divider = document.createElement('div');
    divider.className = 'answered-round-divider';
    divider.textContent = `Round ${r}`;
    group.appendChild(divider);

    rounds[r].forEach(item => {
      if (item.question === '__extra__') {
        const el = document.createElement('div');
        el.className = 'answered-extra';
        el.innerHTML = `<span class="extra-label">💬 Extra context</span><span>${escapeHtml(item.answer)}</span>`;
        group.appendChild(el);
        return;
      }
      const el = document.createElement('div');
      el.className = 'answered-item' + (item.skipped ? ' skipped' : '');
      el.innerHTML = `
        <div class="q">${escapeHtml(item.question)}</div>
        <div class="a">${item.skipped ? '(skipped)' : escapeHtml(item.answer || '(no answer)')}</div>
      `;
      group.appendChild(el);
    });

    answeredLog.appendChild(group);
  });

  // Scroll to bottom so newest answers are visible
  answeredLog.scrollTop = answeredLog.scrollHeight;
}

/* ── Render current question cards ── */
function renderQuestions(questions) {
  currentQuestions = questions;
  questionList.innerHTML = '';

  if (!questions.length) {
    questionList.innerHTML = '<p style="color:var(--muted);font-size:0.9rem;">No further questions — click Finish to generate your final prompt.</p>';
    return;
  }

  questions.forEach((q, i) => {
    const card = document.createElement('div');
    card.className = 'question-card';
    card.innerHTML = `
      <label class="question-header">
        <input type="checkbox" data-index="${i}" />
        <span class="question-text">${escapeHtml(q)}</span>
      </label>
      <div class="question-answer">
        <textarea placeholder="Add context or answer…" data-index="${i}" rows="3"></textarea>
      </div>
    `;

    const checkbox = card.querySelector('input[type="checkbox"]');
    checkbox.addEventListener('change', () => {
      card.classList.toggle('selected', checkbox.checked);
    });

    questionList.appendChild(card);
  });
}

/* ── Collect all Q&A pairs from current cards and archive them ── */
function archiveCurrentRound(extraContext) {
  roundNumber++;
  currentQuestions.forEach((q, i) => {
    const card = questionList.querySelectorAll('.question-card')[i];
    if (!card) return;
    const checked = card.classList.contains('selected');
    const answer = checked ? (card.querySelector('textarea').value.trim()) : null;
    allAnswered.push({
      round: roundNumber,
      question: q,
      answer: answer || '',
      skipped: !checked,
    });
  });
  if (extraContext && extraContext.trim()) {
    allAnswered.push({ round: roundNumber, question: '__extra__', answer: extraContext.trim(), skipped: false });
  }
}

/* ── Collect selected pairs to send to API ── */
function collectSelectedPairs() {
  const pairs = [];
  questionList.querySelectorAll('.question-card.selected').forEach(card => {
    const idx = parseInt(card.querySelector('input[type="checkbox"]').dataset.index);
    const question = currentQuestions[idx];
    const answer = card.querySelector('textarea').value.trim();
    if (question) pairs.push({ question, answer });
  });
  return pairs;
}

/* ── Generate ── */
generateBtn.addEventListener('click', async () => {
  clearError();
  const description = descriptionInput.value.trim();
  if (!description) { showError('Please enter a description first.'); return; }

  setLoading(generateBtn, true);
  try {
    const data = await apiFetch('/api/session', { description });
    sessionId = data.session_id;
    allAnswered = [];
    roundNumber = 0;

    draftOutput.textContent = data.draft;
    promptLabel.textContent = 'Draft Prompt';
    draftSection.classList.remove('hidden');
    finalSection.classList.add('hidden');
    workspace.classList.remove('hidden');

    // Fetch first questions
    const qData = await apiFetch(`/api/session/${sessionId}/questions`, {});
    renderQuestions(qData.questions);
    renderAnsweredLog();
  } catch (e) {
    showError(e.message);
  } finally {
    setLoading(generateBtn, false);
  }
});

/* ── Update (refine) ── */
updateBtn.addEventListener('click', async () => {
  clearError();
  const pairs = collectSelectedPairs();
  const extraContext = extraContextInput.value.trim();

  if (!pairs.length && !extraContext) {
    showError('Select at least one question or add extra context before updating, or click Finish to finalize.');
    return;
  }

  // Archive the current round into the log before replacing
  archiveCurrentRound(extraContext);
  renderAnsweredLog();
  extraContextInput.value = '';

  setLoading(updateBtn, true);
  setLoading(finishBtn, true);
  try {
    const data = await apiFetch(`/api/session/${sessionId}/refine`, { pairs, extra_context: extraContext });
    draftOutput.textContent = data.draft;
    renderQuestions(data.questions);
  } catch (e) {
    showError(e.message);
  } finally {
    setLoading(updateBtn, false);
    setLoading(finishBtn, false);
  }
});

/* ── Finish (finalize) ── */
finishBtn.addEventListener('click', async () => {
  clearError();
  const pairs = collectSelectedPairs();
  const extraContext = extraContextInput.value.trim();

  // Archive the current round
  archiveCurrentRound(extraContext);
  renderAnsweredLog();
  extraContextInput.value = '';

  setLoading(updateBtn, true);
  setLoading(finishBtn, true);
  try {
    const data = await apiFetch(`/api/session/${sessionId}/finalize`, { pairs, extra_context: extraContext });
    finalOutput.textContent = data.final;
    draftSection.classList.add('hidden');
    finalSection.classList.remove('hidden');

    // Replace current questions with done state
    questionList.innerHTML = '<p style="color:var(--muted);font-size:0.9rem;">✓ Prompt finalized.</p>';
    updateBtn.disabled = true;
    finishBtn.disabled = true;
  } catch (e) {
    showError(e.message);
  } finally {
    setLoading(updateBtn, false);
    setLoading(finishBtn, false);
  }
});

/* ── Copy ── */
copyBtn.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(finalOutput.textContent);
    copyBtn.textContent = '✓ Copied!';
    setTimeout(() => { copyBtn.innerHTML = 'Copy'; }, 2000);
  } catch {
    copyBtn.textContent = 'Copy failed';
  }
});

/* ── Optimize helpers ── */
function typeBadgeClass(type) {
  const map = {
    'chain-of-thought': 'badge-cot',
    'persona': 'badge-persona',
    'output format': 'badge-format',
    'negative constraints': 'badge-negative',
    'audience': 'badge-audience',
    'few-shot': 'badge-few-shot',
  };
  return map[type.toLowerCase()] || 'badge-default';
}

function renderSuggestions(suggestions) {
  suggestionList.innerHTML = '';
  suggestions.forEach((s, i) => {
    const card = document.createElement('div');
    card.className = 'suggestion-card selected';
    card.dataset.index = i;
    card.innerHTML = `
      <input type="checkbox" checked data-index="${i}" />
      <div class="suggestion-body">
        <div class="suggestion-header">
          <span class="suggestion-type-badge ${typeBadgeClass(s.type)}">${escapeHtml(s.type)}</span>
          <span class="suggestion-title">${escapeHtml(s.title)}</span>
        </div>
        <div class="suggestion-desc">${escapeHtml(s.description)}</div>
      </div>
    `;
    const cb = card.querySelector('input[type="checkbox"]');
    cb.addEventListener('change', () => card.classList.toggle('selected', cb.checked));
    card.addEventListener('click', e => {
      if (e.target !== cb) { cb.checked = !cb.checked; card.classList.toggle('selected', cb.checked); }
    });
    suggestionList.appendChild(card);
  });
}

function enterOptimizeMode() {
  currentQuestions_.classList.add('hidden');
  suggestionsSection.classList.remove('hidden');
  updateBtn.classList.add('hidden');
  finishBtn.classList.add('hidden');
  applyOptBtn.classList.remove('hidden');
  dismissOptBtn.classList.remove('hidden');
}

function exitOptimizeMode() {
  suggestionsSection.classList.add('hidden');
  currentQuestions_.classList.remove('hidden');
  updateBtn.classList.remove('hidden');
  finishBtn.classList.remove('hidden');
  applyOptBtn.classList.add('hidden');
  dismissOptBtn.classList.add('hidden');
}

function collectSelectedSuggestions() {
  const selected = [];
  suggestionList.querySelectorAll('.suggestion-card.selected').forEach(card => {
    const idx = parseInt(card.dataset.index);
    selected.push(idx);
  });
  return selected;
}

/* ── Optimize button ── */
optimizeBtn.addEventListener('click', async () => {
  clearError();
  setLoading(optimizeBtn, true);
  try {
    const data = await apiFetch(`/api/session/${sessionId}/optimize`, {});
    if (!data.suggestions || !data.suggestions.length) {
      showError('No suggestions found — your prompt looks great already!');
      return;
    }
    // Store suggestions in app state so apply can reference them
    optimizeBtn._suggestions = data.suggestions;
    renderSuggestions(data.suggestions);
    enterOptimizeMode();
  } catch (e) {
    showError(e.message);
  } finally {
    setLoading(optimizeBtn, false);
  }
});

/* ── Dismiss optimize ── */
dismissOptBtn.addEventListener('click', () => {
  exitOptimizeMode();
});

/* ── Apply selected suggestions ── */
applyOptBtn.addEventListener('click', async () => {
  clearError();
  const selectedIndices = collectSelectedSuggestions();
  if (!selectedIndices.length) {
    showError('Select at least one suggestion to apply, or click Dismiss.');
    return;
  }
  const allSuggestions = optimizeBtn._suggestions || [];
  const selected = selectedIndices.map(i => allSuggestions[i]).filter(Boolean);

  setLoading(applyOptBtn, true);
  try {
    const data = await apiFetch(`/api/session/${sessionId}/apply-optimizations`, { suggestions: selected });
    draftOutput.textContent = data.draft;
    exitOptimizeMode();
  } catch (e) {
    showError(e.message);
  } finally {
    setLoading(applyOptBtn, false);
  }
});

/* ── New session ── */
newBtn.addEventListener('click', () => {
  sessionId = null;
  currentQuestions = [];
  allAnswered = [];
  roundNumber = 0;
  optimizeBtn._suggestions = null;

  descriptionInput.value = '';
  extraContextInput.value = '';
  workspace.classList.add('hidden');
  draftSection.classList.add('hidden');
  finalSection.classList.add('hidden');
  answeredLog.innerHTML = '';
  answeredLog.classList.add('hidden');
  questionList.innerHTML = '';
  updateBtn.disabled = false;
  finishBtn.disabled = false;
  exitOptimizeMode();

  clearError();
  descriptionInput.focus();
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

/* ── Allow Ctrl+Enter to generate ── */
descriptionInput.addEventListener('keydown', e => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) generateBtn.click();
});
