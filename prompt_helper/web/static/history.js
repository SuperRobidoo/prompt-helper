const historyList = document.getElementById('historyList');
const errorBanner = document.getElementById('errorBanner');
const clearAllBtn = document.getElementById('clearAllBtn');

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.add('error');
  errorBanner.classList.remove('hidden');
}

function escapeHtml(str) {
  return (str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatDate(iso) {
  try {
    return new Date(iso).toLocaleString();
  } catch { return iso || ''; }
}

async function loadHistory() {
  try {
    const res = await fetch('/api/history');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const entries = await res.json();

    if (!entries.length) {
      historyList.innerHTML = `
        <div class="empty-state">
          <p>No prompts yet.</p>
          <p style="margin-top:0.5rem"><a href="/">Create your first prompt →</a></p>
        </div>`;
      clearAllBtn.disabled = true;
      return;
    }

    clearAllBtn.disabled = false;
    historyList.innerHTML = '';
    entries.forEach((e) => {
      const card = document.createElement('div');
      card.className = 'history-card';
      card.dataset.id = e.id;
      card.innerHTML = `
        <div class="history-header">
          <div class="history-title-group">
            <div class="history-description">${escapeHtml(e.name || e.description)}</div>
            ${e.name && e.name !== e.description ? `<div class="history-subdescription">${escapeHtml(e.description)}</div>` : ''}
          </div>
          <div class="history-meta">
            <span class="badge badge-${e.source}">${escapeHtml(e.source)}</span>
            <span class="history-date">${formatDate(e.created_at)}</span>
          </div>
          <span class="chevron">▼</span>
        </div>
        <div class="history-body">
          ${buildQA(e.qa_history)}
          <div class="card-title" style="margin-top:0.75rem;">Final Prompt</div>
          <div class="prompt-output">${escapeHtml(e.final)}</div>
          <div class="btn-row" style="margin-top:0.75rem;">
            <button class="btn-primary copy-btn" data-text="${escapeHtml(e.final)}">Copy</button>
            <button class="btn-secondary delete-btn">Delete</button>
          </div>
        </div>
      `;

      card.querySelector('.history-header').addEventListener('click', () => {
        card.classList.toggle('open');
      });

      card.querySelector('.copy-btn').addEventListener('click', async (ev) => {
        ev.stopPropagation();
        const btn = ev.currentTarget;
        try {
          await navigator.clipboard.writeText(btn.dataset.text);
          btn.textContent = '✓ Copied!';
          setTimeout(() => { btn.textContent = 'Copy'; }, 2000);
        } catch {
          btn.textContent = 'Copy failed';
        }
      });

      card.querySelector('.delete-btn').addEventListener('click', async (ev) => {
        ev.stopPropagation();
        const btn = ev.currentTarget;
        btn.disabled = true;
        btn.textContent = 'Deleting…';
        try {
          const res = await fetch(`/api/history/${e.id}`, { method: 'DELETE' });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          card.remove();
          if (!historyList.querySelector('.history-card')) {
            historyList.innerHTML = `
              <div class="empty-state">
                <p>No prompts yet.</p>
                <p style="margin-top:0.5rem"><a href="/">Create your first prompt →</a></p>
              </div>`;
            clearAllBtn.disabled = true;
          }
        } catch (err) {
          btn.disabled = false;
          btn.textContent = 'Delete';
          showError('Could not delete entry: ' + err.message);
        }
      });

      historyList.appendChild(card);
    });
  } catch (e) {
    showError('Could not load history: ' + e.message);
  }
}

function buildQA(qaHistory) {
  if (!qaHistory || !qaHistory.length) return '';
  const items = qaHistory.map(qa => `
    <div class="qa-item">
      <div class="q">Q: ${escapeHtml(qa.question)}</div>
      <div class="a">A: ${escapeHtml(qa.answer)}</div>
    </div>
  `).join('');
  return `<div class="card-title">Q&amp;A</div><div class="qa-list">${items}</div>`;
}

clearAllBtn.addEventListener('click', async () => {
  if (!confirm('Delete all prompt history? This cannot be undone.')) return;
  clearAllBtn.disabled = true;
  try {
    const res = await fetch('/api/history', { method: 'DELETE' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    historyList.innerHTML = `
      <div class="empty-state">
        <p>No prompts yet.</p>
        <p style="margin-top:0.5rem"><a href="/">Create your first prompt →</a></p>
      </div>`;
  } catch (err) {
    clearAllBtn.disabled = false;
    showError('Could not clear history: ' + err.message);
  }
});

loadHistory();
