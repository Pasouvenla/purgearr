// Purgearr — app.js

// ── Mobile nav ────────────────────────────────────────────────────────────────

function toggleMobileNav() {
  const menu = document.getElementById('mobile-nav');
  const hamburger = document.getElementById('hamburger-icon');
  const closeIco = document.getElementById('close-icon');
  if (!menu) return;
  const isHidden = menu.classList.toggle('hidden');
  if (hamburger) hamburger.classList.toggle('hidden', !isHidden);
  if (closeIco) closeIco.classList.toggle('hidden', isHidden);
}

function closeMobileNav() {
  const menu = document.getElementById('mobile-nav');
  const hamburger = document.getElementById('hamburger-icon');
  const closeIco = document.getElementById('close-icon');
  if (menu) menu.classList.add('hidden');
  if (hamburger) hamburger.classList.remove('hidden');
  if (closeIco) closeIco.classList.add('hidden');
}

// ── Library filters sidebar (mobile drawer) ───────────────────────────────────

function toggleFiltersSidebar() {
  const sidebar = document.getElementById('filters-sidebar');
  const overlay = document.getElementById('sidebar-overlay');
  if (!sidebar) return;
  const isOpen = sidebar.classList.contains('translate-x-0');
  if (isOpen) {
    sidebar.classList.remove('translate-x-0');
    sidebar.classList.add('-translate-x-full');
    if (overlay) overlay.classList.add('hidden');
  } else {
    sidebar.classList.add('translate-x-0');
    sidebar.classList.remove('-translate-x-full');
    if (overlay) overlay.classList.remove('hidden');
  }
}

function closeFiltersSidebar() {
  const sidebar = document.getElementById('filters-sidebar');
  const overlay = document.getElementById('sidebar-overlay');
  if (sidebar) {
    sidebar.classList.remove('translate-x-0');
    sidebar.classList.add('-translate-x-full');
  }
  if (overlay) overlay.classList.add('hidden');
}

// ── Saved filters ─────────────────────────────────────────────────────────────

function loadSavedFilter(queryString) {
  if (!queryString) return;
  window.location.href = '/library?' + queryString;
}

function toggleSaveFilterForm() {
  const form = document.getElementById('save-filter-form');
  if (!form) return;
  form.classList.toggle('hidden');
  if (!form.classList.contains('hidden')) {
    document.getElementById('save-filter-name')?.focus();
  }
}

function saveCurrentFilter() {
  const nameEl = document.getElementById('save-filter-name');
  const name = nameEl ? nameEl.value.trim() : '';
  if (!name) { showToast('Enter a preset name.', true); return; }
  const params = new URLSearchParams(window.location.search);
  params.delete('page');
  fetch('/library/filters/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, query_string: params.toString() }),
  })
    .then(r => r.json())
    .then(() => { showToast(`Preset "${name}" saved.`); location.reload(); })
    .catch(() => showToast('Save failed.', true));
}

function deleteSavedFilter() {
  const sel = document.getElementById('saved-filter-select');
  if (!sel || !sel.value) return;
  const name = sel.options[sel.selectedIndex]?.text;
  if (!name || !confirm(`Delete preset "${name}"?`)) return;
  fetch(`/library/filters/${encodeURIComponent(name)}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(() => { showToast(`Preset "${name}" deleted.`); location.reload(); })
    .catch(() => showToast('Delete failed.', true));
}

// ── XSS helper ───────────────────────────────────────────────────────────────

function _esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// ── Selection state ───────────────────────────────────────────────────────────

const selected = new Set();

function toggleSelect(id) {
  const cb = document.getElementById(`cb-${id}`);
  const wrap = document.getElementById(`cb-wrap-${id}`);
  if (selected.has(id)) {
    selected.delete(id);
    cb.checked = false;
    wrap.classList.remove('checked');
  } else {
    selected.add(id);
    cb.checked = true;
    wrap.classList.add('checked');
  }
  updateBulkBar();
}

function selectAll() {
  document.querySelectorAll('[id^="cb-"]').forEach(cb => {
    if (!cb.type) return;
    const id = parseInt(cb.id.replace('cb-', ''));
    if (!isNaN(id)) {
      selected.add(id);
      cb.checked = true;
      const wrap = document.getElementById(`cb-wrap-${id}`);
      if (wrap) wrap.classList.add('checked');
    }
  });
  updateBulkBar();
}

function clearSelection() {
  selected.forEach(id => {
    const cb = document.getElementById(`cb-${id}`);
    if (cb) cb.checked = false;
    const wrap = document.getElementById(`cb-wrap-${id}`);
    if (wrap) wrap.classList.remove('checked');
  });
  selected.clear();
  updateBulkBar();
}

function updateBulkBar() {
  const bar = document.getElementById('bulk-bar');
  const countEl = document.getElementById('bulk-count');
  if (!bar) return;
  if (selected.size > 0) {
    bar.classList.remove('translate-y-full', 'opacity-0');
    bar.classList.add('translate-y-0', 'opacity-100');
  } else {
    bar.classList.add('translate-y-full', 'opacity-0');
    bar.classList.remove('translate-y-0', 'opacity-100');
  }
  if (countEl) countEl.textContent = `${selected.size} selected`;
}

// ── Detail panel ──────────────────────────────────────────────────────────────

function openDetail(id, event) {
  if (event && event.target.type === 'checkbox') return;

  const panel = document.getElementById('detail-panel');
  const overlay = document.getElementById('detail-overlay');
  const content = document.getElementById('detail-content');

  if (!panel || !content) return;

  content.innerHTML = '<div class="p-8 text-center text-[var(--doux)]">Loading…</div>';
  panel.classList.remove('translate-x-full');
  if (overlay) overlay.classList.remove('hidden');

  fetch(`/library/item/${id}`)
    .then(r => r.text())
    .then(html => { content.innerHTML = html; })
    .catch(() => {
      content.innerHTML = '<div class="p-8 text-red-400">Failed to load item details.</div>';
    });
}

function closeDetail() {
  const panel = document.getElementById('detail-panel');
  const overlay = document.getElementById('detail-overlay');
  if (panel) panel.classList.add('translate-x-full');
  if (overlay) overlay.classList.add('hidden');
}

// ── Delete modal ──────────────────────────────────────────────────────────────

let _deleteSingleId = null;

function openDeleteModal() {
  _deleteSingleId = null;
  const modal = document.getElementById('delete-modal');
  const desc = document.getElementById('delete-modal-desc');
  if (!modal) return;
  if (desc) desc.textContent = `This will remove ${selected.size} selected item(s).`;
  _resetDeleteSteps();
  modal.classList.remove('hidden');
  modal.classList.add('flex');
}

function openDeleteModalSingle(id, title, hasSeasons) {
  _deleteSingleId = id;
  const modal = document.getElementById('delete-modal');
  const desc = document.getElementById('delete-modal-desc');
  if (!modal) return;
  if (desc) desc.textContent = `This will remove "${title}".`;
  _resetDeleteSteps();
  modal.classList.remove('hidden');
  modal.classList.add('flex');
  if (hasSeasons) _openSeasons(id, title);
}

function closeDeleteModal() {
  const modal = document.getElementById('delete-modal');
  if (modal) {
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }
  _deleteSingleId = null;
  _leaveSeasons();
}

function _resetDeleteSteps() {
  _leaveSeasons();
  backToOptions();
  _showReviewAgain();
  const result = document.getElementById('delete-result');
  if (result) { result.innerHTML = ''; result.classList.add('hidden'); }
}

function _hideReviewForResult() {
  document.getElementById('delete-review-list')?.classList.add('hidden');
  document.getElementById('delete-review-counts')?.classList.add('hidden');
  document.getElementById('delete-confirm-btn')?.classList.add('hidden');
  document.getElementById('delete-review-footnote')?.classList.add('hidden');
}

function _showReviewAgain() {
  document.getElementById('delete-review-list')?.classList.remove('hidden');
  document.getElementById('delete-review-counts')?.classList.remove('hidden');
  document.getElementById('delete-confirm-btn')?.classList.remove('hidden');
  document.getElementById('delete-review-footnote')?.classList.remove('hidden');
}

function backToOptions() {
  if (_seasonFlow) return _goToSeasonStep('delete-step-options', 2);
  document.getElementById('delete-step-options')?.classList.remove('hidden');
  document.getElementById('delete-step-review')?.classList.add('hidden');
}

function _deleteOptions() {
  return {
    delete_from_arr: document.getElementById('opt-arr')?.checked ?? true,
    delete_torrent: document.getElementById('opt-torrent')?.checked ?? false,
    delete_files: document.getElementById('opt-files')?.checked ?? false,
    delete_seerr_request: document.getElementById('opt-seerr')?.checked ?? false,
    delete_from_media_server: document.getElementById('opt-media-server')?.checked ?? false,
  };
}

function _humanSize(bytes) {
  if (!bytes) return '';
  const gb = bytes / 1073741824;
  return gb >= 1 ? `${gb.toFixed(1)} GB` : `${Math.round(bytes / 1048576)} MB`;
}

// Step 1 → 2. Asks the server what it would do, with nothing deleted, and
// lays the answer out item by item. The purge that cost us was a bulk one:
// its warnings only showed up once the items were already gone.
function goToReview() {
  if (_seasonFlow) return _seasonReview();
  const ids = _deleteSingleId ? [_deleteSingleId] : Array.from(selected);
  if (ids.length === 0) return;

  const btn = document.getElementById('delete-review-btn');
  if (btn) { btn.disabled = true; btn.textContent = 'Checking…'; }

  fetch('/actions/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item_ids: ids, dry_run: true, ..._deleteOptions() }),
  })
    .then(r => r.json())
    .then(data => _renderReview(data))
    .catch(err => {
      const result = document.getElementById('delete-result');
      if (result) {
        result.classList.remove('hidden');
        const div = document.createElement('div');
        div.className = 'px-3 py-2 rounded bg-red-900/40 border border-red-700/40 text-red-300 text-sm';
        div.textContent = `Preview failed: ${err.message}`;
        result.appendChild(div);
      }
    })
    .finally(() => { if (btn) { btn.disabled = false; btn.textContent = 'Review'; } });
}

// Each group gets ONE literal class string: the Tailwind CDN builds what it
// sees, so a class name assembled by concatenation is a coin toss.
const REVIEW_GROUPS = {
  warned: {
    label: 'Check these first',
    heading: 'text-[11px] font-semibold uppercase tracking-wider text-amber-400',
    button: 'border border-amber-400/50 bg-amber-400/10',
    figure: 'text-base font-bold text-amber-400',
  },
  clean: {
    label: 'No reservations',
    heading: 'text-[11px] font-semibold uppercase tracking-wider text-emerald-400',
    button: 'border border-emerald-400/40 bg-emerald-400/10',
    figure: 'text-base font-bold text-emerald-400',
  },
  all: {
    label: 'Tick all',
    heading: '',
    button: 'border border-[rgb(var(--sourd-rgb)/0.45)] bg-transparent',
    figure: 'text-base font-bold text-white',
  },
};

function _reviewCountButton(which, n, caption) {
  const g = REVIEW_GROUPS[which];
  const off = n === 0 ? ' opacity-40 cursor-not-allowed' : '';
  return `
    <button type="button" onclick="tickReview('${which}')" ${n === 0 ? 'disabled' : ''}
            class="rounded-md px-1.5 py-2 text-center transition ${g.button}${off}">
      <span class="block ${g.figure}">${n}</span>
      <span class="block text-[10px] text-[var(--doux)] mt-0.5">${caption}</span>
    </button>`;
}

function _reviewRow(p) {
  const warnings = p.warnings || [];
  // Anything carrying a warning starts unticked: it has to be looked at
  // before it goes, which is exactly what nobody could do before.
  const checked = warnings.length === 0 ? 'checked' : '';
  const edge = warnings.length ? ' border-l-[3px] border-amber-400' : '';
  const lines = (p.actions || []).map(a => _esc(a)).join('<br>');
  const warns = warnings.map(w =>
    `<span class="flex items-start gap-1.5 text-xs text-amber-400 leading-relaxed mt-1">
       <svg class="w-3.5 h-3.5 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>
       <span>${_esc(w)}</span>
     </span>`).join('');
  return `
    <div class="bg-[var(--surface-2)] rounded-lg px-3 py-2.5${edge}">
      <label for="rev-${p.id}" class="flex items-start gap-2.5 cursor-pointer">
        <input type="checkbox" id="rev-${p.id}" data-review-id="${p.id}"
               data-review-group="${warnings.length ? 'warned' : 'clean'}" ${checked}
               onchange="_updateReviewCount()" class="w-4 h-4 mt-0.5 shrink-0 accent-[var(--accent)]" />
        <span class="flex-1 min-w-0">
          <span class="flex items-baseline justify-between gap-2">
            <span class="text-[13px] font-semibold text-white">${_esc(p.title)}</span>
            <span class="text-[11px] text-[var(--doux)] shrink-0">${_humanSize(p.would_free_bytes)}</span>
          </span>
          ${lines ? `<span class="block text-xs text-[var(--doux)] leading-relaxed mt-0.5">${lines}</span>` : ''}
          ${warns}
        </span>
      </label>
    </div>`;
}

function tickReview(which) {
  document.querySelectorAll('#delete-review-list input[data-review-id]').forEach(cb => {
    if (which === 'all') cb.checked = true;
    else cb.checked = cb.dataset.reviewGroup === which;
  });
  _updateReviewCount();
}

let _reviewPlans = [];

function _renderReview(data) {
  const plans = Array.isArray(data) ? data : (data.plans || []);
  _reviewPlans = plans;
  const notes = Array.isArray(data) ? [] : (data.notes || []);
  const list = document.getElementById('delete-review-list');
  if (!list) return;

  const warned = plans.filter(p => (p.warnings || []).length);
  const clean = plans.filter(p => !(p.warnings || []).length);

  const counts = document.getElementById('delete-review-counts');
  if (counts) {
    counts.innerHTML =
      _reviewCountButton('clean', clean.length, 'no reservations') +
      _reviewCountButton('warned', warned.length, 'to check') +
      _reviewCountButton('all', plans.length, 'tick all');
  }

  // A note that holds for the whole batch is said ONCE here. Repeating the same
  // media-server refusal on eight rows is how a readable result became a wall.
  const noteBox = document.getElementById('delete-review-notes');
  if (noteBox) {
    noteBox.innerHTML = notes.map(n =>
      `<p class="flex items-start gap-1.5 text-[11px] text-amber-400 leading-relaxed">
         <svg class="w-3 h-3 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>
         <span>${_esc(n)}</span>
       </p>`).join('');
  }

  const bloc = (which, items) => items.length
    ? `<p class="${REVIEW_GROUPS[which].heading} mb-2">${REVIEW_GROUPS[which].label}</p>`
      + items.map(_reviewRow).join('')
    : '';
  // Warned first, deliberately: the group that needs a decision is the one you
  // land on, not the one you scroll past.
  list.innerHTML = bloc('warned', warned)
    + (warned.length && clean.length ? '<div class="h-2"></div>' : '')
    + bloc('clean', clean);

  document.getElementById('delete-step-options')?.classList.add('hidden');
  document.getElementById('delete-step-review')?.classList.remove('hidden');
  _updateReviewCount();
}

function _reviewSelectedIds() {
  return Array.from(document.querySelectorAll('#delete-review-list input[data-review-id]'))
    .filter(cb => cb.checked)
    .map(cb => parseInt(cb.dataset.reviewId, 10));
}

function _updateReviewCount() {
  const btn = document.getElementById('delete-confirm-btn');
  if (!btn) return;
  const n = _reviewSelectedIds().length;
  btn.textContent = n === 1 ? 'Delete 1 item' : `Delete ${n} items`;
  btn.disabled = n === 0;
  btn.classList.toggle('opacity-50', n === 0);
  btn.classList.toggle('cursor-not-allowed', n === 0);

  const note = document.getElementById('delete-review-footnote');
  if (note) {
    const ticked = new Set(_reviewSelectedIds());
    const bytes = _reviewPlans
      .filter(p => ticked.has(p.id))
      .reduce((sum, p) => sum + (p.would_free_bytes || 0), 0);
    note.textContent = n === 0
      ? 'Nothing ticked'
      : (bytes ? `frees up to ${_humanSize(bytes)}` : 'no files will be removed');
  }
}

function confirmDelete() {
  if (_seasonFlow) return _seasonConfirm();
  const ids = _reviewSelectedIds();
  if (ids.length === 0) return;

  const resultEl = document.getElementById('delete-result');

  fetch('/actions/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item_ids: ids, ..._deleteOptions() }),
  })
    .then(r => r.json())
    .then(data => {
      const succeeded = data.results.filter(r => r.success).length;
      const partial = data.results.filter(r => r.status === 'partial').length;
      const failed = data.results.filter(r => r.status === 'failed').length;

      if (resultEl) {
        resultEl.classList.remove('hidden');
        // The reviewed list is stale the moment a result exists: its rows have
        // already gone from the page behind. Hiding it hands its height to the
        // only text worth reading now, instead of squeezing both.
        _hideReviewForResult();
        if (failed === 0 && partial === 0) {
          resultEl.innerHTML = `<div class="px-3 py-2 rounded bg-green-900/40 border border-green-700/40 text-green-300 text-sm">${succeeded} item(s) deleted successfully.</div>`;
        } else {
          // A partial outcome is not a failure: the media is gone, something
          // around it is not. Saying so beats one red block for both.
          const msgs = data.results
            .filter(r => (r.errors || []).length)
            .map(r => `${_esc(r.title)}: ${(r.errors || []).map(_esc).join(', ')}`)
            .join('<br>');
          const tone = failed ? 'red' : 'amber';
          resultEl.innerHTML = `<div class="px-3 py-2 rounded bg-${tone}-900/40 border border-${tone}-700/40 text-${tone}-300 text-sm">${succeeded} done, ${partial} partial, ${failed} failed.<br><span class="text-xs opacity-80">${msgs}</span></div>`;
        }
      }

      data.results.filter(r => r.media_removed).forEach(r => {
        const card = document.querySelector(`[onclick*="openDetail(${r.id},"]`);
        if (card) card.remove();
        const row = document.querySelector(`tr[data-item-id="${r.id}"]`);
        if (row) row.remove();
        selected.delete(r.id);
      });

      updateBulkBar();
      closeDetail();
      if (failed === 0 && partial === 0) setTimeout(() => closeDeleteModal(), 2500);
    })
    .catch(err => {
      if (resultEl) {
        resultEl.classList.remove('hidden');
        const div = document.createElement('div');
        div.className = 'px-3 py-2 rounded bg-red-900/40 border border-red-700/40 text-red-300 text-sm';
        div.textContent = `Request failed: ${err.message}`;
        resultEl.appendChild(div);
      }
    });
}

// ── Bulk actions ──────────────────────────────────────────────────────────────

function bulkUnmonitor() {
  const ids = Array.from(selected);
  if (ids.length === 0) return;

  fetch('/actions/unmonitor', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item_ids: ids }),
  })
    .then(r => r.json())
    .then(data => {
      const succeeded = data.results.filter(r => r.success).length;
      const failed = data.results.filter(r => !r.success).length;
      showToast(
        failed > 0 ? `Unmonitored ${succeeded}, failed ${failed}.` : `Unmonitored ${succeeded} item(s).`,
        failed > 0
      );
    })
    .catch(() => showToast('Unmonitor request failed.', true));
}

function bulkSearch() {
  const ids = Array.from(selected);
  if (ids.length === 0) return;
  bulkSearchIds(ids);
}

function bulkSearchSingle(id) {
  bulkSearchIds([id]);
}

function bulkSearchIds(ids) {
  fetch('/actions/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item_ids: ids }),
  })
    .then(r => r.json())
    .then(data => {
      const succeeded = data.results.filter(r => r.success).length;
      showToast(`Search triggered for ${succeeded}/${ids.length} item(s).`);
    })
    .catch(() => showToast('Search request failed.', true));
}

// ── Deleting seasons ──────────────────────────────────────────────────────
// For a series Sonarr manages, the window opens on its seasons. The series
// itself is left alone, so the next season still gets grabbed.

let _seasonFlow = null;   // the deletion in progress, null on the usual path

const SEASON_STEPS = ['Seasons', 'Options', 'Review'];
const DELETE_OPTIONS = ['opt-arr', 'opt-torrent', 'opt-files', 'opt-media-server', 'opt-seerr'];
// These act on the whole series, so they have no place here.
const SERIES_ONLY_OPTIONS = ['opt-arr', 'opt-media-server', 'opt-seerr'];

function _seasonNames(numbers) {
  const sorted = [...numbers].sort((a, b) => a - b);
  const numbered = sorted.filter(n => n > 0);
  let text = '';
  if (numbered.length === 1) text = `Season ${numbered[0]}`;
  if (numbered.length > 1) text = `Seasons ${numbered.slice(0, -1).join(', ')} and ${numbered.at(-1)}`;
  if (sorted.includes(0)) text = text ? `${text} and the specials` : 'The specials';
  return text;
}

function _countSeasons(n) {
  return `${n} season${n === 1 ? '' : 's'}`;
}

function _warningHtml(text) {
  return `
    <span class="flex items-start gap-1.5 text-xs text-[var(--alerte)] leading-relaxed">
      <svg class="w-3.5 h-3.5 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/></svg>
      <span>${_esc(text)}</span>
    </span>`;
}

function _showSeasonSteps(current) {
  document.querySelectorAll('[data-season-steps]').forEach(el => {
    el.classList.toggle('hidden', !current);
    el.innerHTML = SEASON_STEPS.map((name, i) => i + 1 === current
      ? `<li aria-current="step" class="inline-block mr-3 font-semibold text-[var(--accent)]">${i + 1} ${name}</li>`
      : `<li class="inline-block mr-3">${i + 1} ${name}</li>`).join('');
  });
  document.getElementById('delete-review-progress')?.classList.toggle('hidden', !!current);
  document.getElementById('delete-options-back')?.classList.toggle('hidden', !current);
}

function _goToSeasonStep(id, current) {
  ['delete-step-seasons', 'delete-step-options', 'delete-step-review'].forEach(step =>
    document.getElementById(step)?.classList.toggle('hidden', step !== id));
  _showSeasonSteps(current);
  // The button that was clicked is now hidden: without this, the keyboard
  // is sent back to the top of the page.
  document.querySelector(`#${id} h3`)?.focus();
}

// Once seasons are gone there is nothing left to cancel or to step back to.
function _endSeasonReview(over) {
  document.getElementById('delete-review-back').classList.toggle('invisible', over);
  document.getElementById('delete-review-close').textContent = over ? 'Close' : 'Cancel';
}

// Puts the shared window back the way the usual path expects it. The boxes
// matter most: "Delete local files" is ticked for seasons, and must not stay
// ticked for the film opened next.
function _leaveSeasons() {
  const flow = _seasonFlow;
  _seasonFlow = null;
  document.getElementById('delete-step-seasons')?.classList.add('hidden');
  _showSeasonSteps(null);
  if (!flow) return;
  clearTimeout(flow.timer);
  _endSeasonReview(false);
  if (flow.savedOptions) {
    DELETE_OPTIONS.forEach(id => { document.getElementById(id).checked = flow.savedOptions[id]; });
    SERIES_ONLY_OPTIONS.forEach(id => document.getElementById(id).closest('label').classList.remove('hidden'));
  }
  if (flow.done) location.reload();
}

function _readSeasonAnswer(r) {
  return r.json().catch(() => ({})).then(data => {
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  });
}

function _postSeasons(flow, extra) {
  return fetch('/actions/delete-season', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      item_id: flow.itemId,
      season_numbers: [...flow.chosen],
      delete_files: document.getElementById('opt-files').checked,
      delete_torrent: document.getElementById('opt-torrent').checked,
      ...extra,
    }),
  }).then(_readSeasonAnswer);
}

// Step 1. Every answer below is dropped if the window was closed or reopened
// on something else in the meantime.
function _openSeasons(id, title) {
  const flow = { itemId: id, title, seasons: [], takesNew: null, chosen: new Set(), warnings: [] };
  _seasonFlow = flow;
  document.getElementById('delete-seasons-title').textContent = title;
  _renderSeasons('Loading the seasons…');
  _goToSeasonStep('delete-step-seasons', 1);

  fetch(`/actions/seasons/${id}`)
    .then(_readSeasonAnswer)
    .then(data => {
      if (_seasonFlow !== flow) return;
      // Specials last: they are season 0 and rarely what one came for.
      flow.seasons = (data.seasons || [])
        .sort((a, b) => (a.season_number || Infinity) - (b.season_number || Infinity));
      flow.takesNew = data.takes_new_seasons;
      _renderSeasons(flow.seasons.length ? '' : 'Sonarr did not list any season for this series.');
    })
    .catch(err => {
      if (_seasonFlow === flow) _renderSeasons(`The seasons could not be loaded: ${err.message}.`);
    });
}

function _renderSeasons(message) {
  const flow = _seasonFlow;
  let future = '';
  if (flow.takesNew === true) future = ' The series stays monitored, so future seasons are still grabbed.';
  if (flow.takesNew === false) future = ' Sonarr is not set to pick up new seasons of this series.';
  document.getElementById('delete-seasons-desc').textContent = `Pick what goes.${future}`;
  document.getElementById('delete-seasons-list').innerHTML = message
    ? `<p class="py-3 text-sm text-[var(--doux)]">${_esc(message)}</p>`
    : flow.seasons.map(_seasonRow).join('');
  _updateSeasonCount();
}

// A season without files cannot be ticked: there is nothing to delete, and it
// is usually the next one, which unmonitoring would stop from coming.
function _seasonRow(s) {
  const size = _humanSize(s.size_on_disk);
  const name = s.season_number === 0 ? 'Specials' : `Season ${s.season_number}`;
  return `
    <label class="flex items-center gap-3 min-h-[44px] py-2 border-t border-[var(--filet)] first:border-t-0 ${size ? 'cursor-pointer' : 'cursor-not-allowed'}">
      <input type="checkbox" ${size ? '' : 'disabled'} onchange="toggleSeason(${s.season_number}, this.checked)"
        class="w-4 h-4 shrink-0 accent-[var(--accent)]" />
      <span class="text-sm ${size ? 'font-semibold text-[var(--texte-fort)]' : 'text-[var(--sourd)]'}">${name}</span>
      <span class="text-sm tabular-nums text-[var(--${size ? 'doux' : 'sourd'})]">${s.episode_count} ep${s.episode_count === 1 ? '' : 's'} · ${size || 'no files'}</span>
      ${s.monitored ? '' : '<span class="ml-auto text-xs text-[var(--doux)]">Unmonitored</span>'}
    </label>`;
}

function toggleSeason(number, checked) {
  const flow = _seasonFlow;
  if (!flow) return;
  if (checked) flow.chosen.add(number);
  else flow.chosen.delete(number);
  _updateSeasonCount();
  _checkSharedTorrents(flow);
}

function _updateSeasonCount() {
  const flow = _seasonFlow;
  const chosen = flow.seasons.filter(s => flow.chosen.has(s.season_number));
  const bytes = chosen.reduce((sum, s) => sum + s.size_on_disk, 0);
  const total = flow.seasons.filter(s => s.size_on_disk).length;
  document.getElementById('delete-seasons-next').disabled = chosen.length === 0;
  document.getElementById('delete-seasons-count').textContent = chosen.length
    ? `${chosen.length} of ${_countSeasons(total)} · ${_humanSize(bytes)}`
    : 'Nothing selected yet';
}

// A pack covering a season that stays cannot go. Said while the choice is
// still open: ticking that season too is what would free it.
function _checkSharedTorrents(flow) {
  const box = document.getElementById('delete-seasons-shared');
  clearTimeout(flow.timer);
  box.innerHTML = '';
  if (flow.chosen.size === 0) return;
  flow.timer = setTimeout(() => {
    const asked = [...flow.chosen].join();
    _postSeasons(flow, { dry_run: true, delete_torrent: true })
      .then(({ plan }) => {
        if (_seasonFlow !== flow || asked !== [...flow.chosen].join()) return;
        box.innerHTML = plan.shared_note ? `<div class="mb-3">${_warningHtml(plan.shared_note)}</div>` : '';
      })
      .catch(() => {});   // the review asks again, and reports the failure
  }, 250);
}

function seasonsToOptions() {
  const flow = _seasonFlow;
  if (!flow || flow.chosen.size === 0) return;
  if (!flow.savedOptions) {
    flow.savedOptions = Object.fromEntries(
      DELETE_OPTIONS.map(id => [id, document.getElementById(id).checked]));
    SERIES_ONLY_OPTIONS.forEach(id => {
      const box = document.getElementById(id);
      box.checked = false;
      box.closest('label').classList.add('hidden');
    });
    document.getElementById('opt-files').checked = true;
  }
  document.getElementById('delete-modal-desc').textContent =
    `${_seasonNames(flow.chosen)} of "${flow.title}". The series itself stays in Sonarr.`;
  _goToSeasonStep('delete-step-options', 2);
}

function backToSeasons() {
  _goToSeasonStep('delete-step-seasons', 1);
}

function skipSeasons() {
  const title = _seasonFlow.title;
  _leaveSeasons();
  backToOptions();
  document.getElementById('delete-modal-desc').textContent = `This will remove the whole series "${title}".`;
  document.querySelector('#delete-step-options h3')?.focus();
}

// Step 2 → 3. Nothing is deleted yet: the server says what would go, what
// would stay, and why.
function _seasonReview() {
  const flow = _seasonFlow;
  const btn = document.getElementById('delete-review-btn');
  btn.disabled = true;
  btn.textContent = 'Checking…';
  _postSeasons(flow, { dry_run: true })
    .then(({ plan }) => { if (_seasonFlow === flow) _renderSeasonReview(flow, plan); })
    .catch(err => { if (_seasonFlow === flow) showToast(`Preview failed: ${err.message}`, true); })
    .finally(() => { btn.disabled = false; btn.textContent = 'Review'; });
}

function _renderSeasonReview(flow, plan) {
  const files = document.getElementById('opt-files').checked;
  _showReviewAgain();
  const result = document.getElementById('delete-result');
  result.innerHTML = '';
  result.classList.add('hidden');
  document.getElementById('delete-review-counts').innerHTML = '';
  flow.warnings = plan.warnings;
  _renderSeasonWarnings(flow.warnings);
  document.getElementById('delete-review-list').innerHTML = `
    <div class="bg-[var(--surface-2)] rounded-lg px-3 py-1">
      ${plan.seasons.map(s => `
        <div class="flex items-baseline gap-3 py-2 border-t border-[var(--filet)] first:border-t-0 text-sm">
          <span class="font-semibold text-[var(--texte-fort)]">${s.season_number === 0 ? 'Specials' : `Season ${s.season_number}`}</span>
          <span class="text-[var(--doux)]">${s.episode_count} ep${s.episode_count === 1 ? '' : 's'}</span>
          <span class="ml-auto tabular-nums text-[var(--accent)]">${_humanSize(s.size_on_disk)}</span>
        </div>`).join('')}
    </div>
    ${plan.actions.map(a => `<p class="text-xs text-[var(--doux)] leading-relaxed break-words">${_esc(a)}</p>`).join('')}`;

  const monitored = plan.takes_new_seasons ? ' · the series stays monitored' : '';
  document.getElementById('delete-review-footnote').textContent =
    (files ? `frees up to ${_humanSize(plan.size_bytes)}` : 'no files will be removed') + monitored;
  const btn = document.getElementById('delete-confirm-btn');
  btn.disabled = false;
  btn.classList.remove('opacity-50', 'cursor-not-allowed');
  btn.textContent = `${files ? 'Delete' : 'Unmonitor'} ${_countSeasons(plan.seasons.length)}`;
  _goToSeasonStep('delete-step-review', 3);
}

function _renderSeasonWarnings(warnings) {
  document.getElementById('delete-review-notes').innerHTML = warnings.map(_warningHtml).join('');
}

function _seasonConfirm() {
  const flow = _seasonFlow;
  const btn = document.getElementById('delete-confirm-btn');
  if (btn.disabled) return;
  btn.disabled = true;
  btn.classList.add('opacity-50', 'cursor-not-allowed');
  btn.textContent = 'Working…';
  _postSeasons(flow, {})
    .then(data => _seasonResult(flow, data))
    .catch(err => _seasonResult(flow, {
      errors: [`${err.message}. It may have gone through all the same: check the history before trying again`],
    }));
}

function _seasonResult(flow, data) {
  const errors = data.errors || [];
  const done = (data.seasons || []).filter(s => !s.error).map(s => s.season_number);
  let text = '';
  if (done.length && data.freed_bytes) {
    text = `${_seasonNames(done)} deleted, ${data.freed_is_estimate ? 'up to ' : ''}${_humanSize(data.freed_bytes)} freed.`;
  } else if (done.length) {
    text = `${_seasonNames(done)} no longer monitored, files kept.`;
  }

  // Closed while it was running: the outcome still has to be said.
  if (_seasonFlow !== flow) {
    showToast([`${flow.title}:`, text, ...errors].join(' ').trim(), errors.length > 0);
    return;
  }
  flow.done = done.length > 0;
  _endSeasonReview(flow.done);
  _hideReviewForResult();
  _renderSeasonWarnings(flow.warnings.filter(w => !errors.includes(w)));
  const tone = errors.length === 0 ? 'green' : (done.length ? 'amber' : 'red');
  const tones = {
    green: 'bg-green-900/40 border-green-700/40 text-green-300',
    amber: 'bg-amber-900/40 border-amber-700/40 text-amber-300',
    red: 'bg-red-900/40 border-red-700/40 text-red-300',
  };
  const box = document.getElementById('delete-result');
  box.classList.remove('hidden');
  box.innerHTML = `
    <div role="status" class="px-3 py-2 rounded border text-sm space-y-1 ${tones[tone]}">
      ${[text, ...errors].filter(Boolean).map(line => `<p>${_esc(line)}</p>`).join('')}
    </div>`;
  if (errors.length === 0) {
    setTimeout(() => { if (_seasonFlow === flow) closeDeleteModal(); }, 2500);
  }
}

// ── Season actions ────────────────────────────────────────────────────────────

function loadSeasons(itemId) {
  const btn = document.getElementById(`seasons-load-btn-${itemId}`);
  const container = document.getElementById(`seasons-list-${itemId}`);
  if (btn) btn.textContent = 'Loading…';

  fetch(`/actions/seasons/${itemId}`)
    .then(r => r.json())
    .then(data => {
      if (btn) btn.style.display = 'none';
      if (!data.seasons || data.seasons.length === 0) {
        if (container) container.innerHTML = '<p class="text-xs text-[var(--sourd)]">No season data available.</p>';
        return;
      }
      const rows = data.seasons.map(s => {
        const sizeGb = s.size_on_disk ? (s.size_on_disk / 1073741824).toFixed(1) : '—';
        return `
          <div class="flex items-center justify-between py-2 border-b border-[rgb(var(--filet-rgb)/0.30)] last:border-0">
            <div class="flex items-center gap-3">
              <span class="text-sm text-white font-medium">Season ${s.season_number}</span>
              <span class="text-xs text-[var(--doux)]">${s.episode_count} eps · ${sizeGb} GB</span>
              <span class="px-1.5 py-0.5 rounded text-xs ${s.monitored ? 'bg-green-900/30 text-green-400' : 'bg-[var(--filet)] text-[var(--doux)]'}">${s.monitored ? 'Monitored' : 'Unmonitored'}</span>
            </div>
          </div>`;
      }).join('');
      if (container) container.innerHTML = rows;
    })
    .catch(() => {
      if (container) container.innerHTML = '<p class="text-xs text-red-400">Failed to load seasons.</p>';
      if (btn) btn.textContent = 'Retry';
    });
}

function unmonitorSingle(itemId, title) {
  fetch('/actions/unmonitor', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ item_ids: [itemId] }),
  })
    .then(r => r.json())
    .then(data => {
      const ok = data.results && data.results[0] && data.results[0].success;
      showToast(ok ? `"${title}" unmonitored.` : `Unmonitor failed for "${title}".`, !ok);
    })
    .catch(() => showToast('Request failed.', true));
}

// ── Seerr ─────────────────────────────────────────────────────────────────────

function seerrDeleteRequest(itemId) {
  fetch(`/actions/seerr-delete/${itemId}`, { method: 'POST' })
    .then(r => r.json())
    .then(data => showToast(data.message || (data.success ? 'Done.' : 'Failed.'), !data.success))
    .catch(() => showToast('Request failed.', true));
}

// ── Rules ─────────────────────────────────────────────────────────────────────

function previewRule(id) {
  const modal = document.getElementById('preview-modal');
  const content = document.getElementById('preview-content');
  const summary = document.getElementById('preview-summary');
  if (!modal) return;
  modal.classList.remove('hidden');
  modal.classList.add('flex');
  content.innerHTML = '<div class="text-center text-[var(--doux)] py-8">Loading…</div>';
  summary.textContent = '';

  fetch(`/rules/${id}/preview`, { method: 'POST' })
    .then(r => r.json())
    .then(data => {
      if (data.error) {
        content.innerHTML = '';
        const div = document.createElement('div');
        div.className = 'text-red-400 text-sm p-4';
        div.textContent = data.error;
        content.appendChild(div);
        return;
      }
      summary.textContent = `${data.matched} item(s) would be affected by this rule.`;
      if (!data.items || data.items.length === 0) {
        content.innerHTML = '<div class="text-[var(--doux)] text-sm p-4">No items match this rule currently.</div>';
        return;
      }
      const rows = data.items.map(item => {
        const sizeGb = item.file_size_bytes ? (item.file_size_bytes / 1073741824).toFixed(1) + ' GB' : '—';
        const lw = item.last_watched ? item.last_watched.split('T')[0] : 'Never';
        return `<tr class="border-b border-[rgb(var(--filet-rgb)/0.30)] hover:bg-[rgb(var(--surface-2-rgb)/0.40)]">
          <td class="py-2 pr-4 text-white font-medium">${_esc(item.title)}</td>
          <td class="py-2 pr-4">
            <span class="px-1.5 py-0.5 rounded text-xs ${item.media_type === 'movie' ? 'bg-[rgb(var(--accent-rgb)/0.20)] text-[var(--accent)]' : 'bg-sky-900/40 text-sky-300'}">
              ${item.media_type === 'movie' ? 'Movie' : 'Series'}
            </span>
          </td>
          <td class="py-2 pr-4 text-[var(--doux)]">${_esc(sizeGb)}</td>
          <td class="py-2 text-[var(--doux)]">${_esc(lw)}</td>
        </tr>`;
      }).join('');
      content.innerHTML = `<table class="w-full text-sm">
        <thead><tr class="text-left border-b border-[rgb(var(--filet-rgb)/0.50)]">
          <th class="pb-2 text-xs text-[var(--sourd)] uppercase tracking-wider">Title</th>
          <th class="pb-2 text-xs text-[var(--sourd)] uppercase tracking-wider">Type</th>
          <th class="pb-2 text-xs text-[var(--sourd)] uppercase tracking-wider">Size</th>
          <th class="pb-2 text-xs text-[var(--sourd)] uppercase tracking-wider">Last Watched</th>
        </tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
    })
    .catch(err => {
      content.innerHTML = '';
      const div = document.createElement('div');
      div.className = 'text-red-400 text-sm p-4';
      div.textContent = `Request failed: ${err.message}`;
      content.appendChild(div);
    });
}

function closePreviewModal() {
  const modal = document.getElementById('preview-modal');
  if (modal) { modal.classList.add('hidden'); modal.classList.remove('flex'); }
}

function runRule(id) {
  if (!confirm('Run this rule now? All matching items will be processed immediately.')) return;
  fetch(`/rules/${id}/run`, { method: 'POST' })
    .then(r => r.json())
    .then(data => {
      const isErr = !!data.error;
      const msg = isErr
        ? `Error: ${data.error}`
        : `Rule executed: ${data.matched} matched, ${data.deleted} deleted${data.errors && data.errors.length ? ` (${data.errors.length} errors)` : ''}`;
      showToast(msg, isErr);
    })
    .catch(() => showToast('Rule execution failed.', true));
}

function toggleRule(id, enabled) {
  const formData = new FormData();
  formData.append('enabled', enabled ? 'true' : 'false');
  fetch(`/rules/${id}`, { method: 'PUT', body: formData })
    .then(r => r.text())
    .then(html => {
      const el = document.getElementById('rules-list');
      if (el) el.innerHTML = html;
    });
}

function deleteRule(id) {
  if (!confirm('Delete this rule? This cannot be undone.')) return;
  fetch(`/rules/${id}`, { method: 'DELETE' })
    .then(r => r.text())
    .then(html => {
      const el = document.getElementById('rules-list');
      if (el) el.innerHTML = html;
    });
}

function toggleRuleForm() {
  const container = document.getElementById('rule-form-container');
  const btn = document.getElementById('toggle-rule-form-btn');
  if (!container) return;
  const isHidden = container.classList.toggle('hidden');
  if (btn) btn.textContent = isHidden ? '+ New Rule' : '✕ Cancel';
}

// ── Toast ─────────────────────────────────────────────────────────────────────

function showToast(msg, isError) {
  const t = document.createElement('div');
  t.className = `fixed top-4 right-4 z-[70] bg-[var(--surface)] border ${isError ? 'border-red-700/40 text-red-300' : 'border-[rgb(var(--accent-rgb)/0.40)] text-white'} px-4 py-3 rounded-lg shadow-xl text-sm max-w-sm transition-opacity duration-300`;
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => {
    t.style.opacity = '0';
    setTimeout(() => t.remove(), 300);
  }, 4000);
}

// ── Keyboard shortcuts ────────────────────────────────────────────────────────

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    closeDetail();
    closeDeleteModal();
    closePreviewModal();
    closeMobileNav();
    closeFiltersSidebar();
  }
});

// ── HTMX: re-sync checkboxes + export button after grid swap ─────────────────

document.addEventListener('htmx:afterSwap', e => {
  if (e.detail.target && e.detail.target.id === 'media-grid') {
    selected.forEach(id => {
      const cb = document.getElementById(`cb-${id}`);
      if (cb) {
        cb.checked = true;
        const wrap = document.getElementById(`cb-wrap-${id}`);
        if (wrap) wrap.classList.add('checked');
      }
    });
    // Keep export CSV URL in sync with current filters
    const exportBtn = document.getElementById('export-btn');
    if (exportBtn) {
      const qs = window.location.search.slice(1);
      exportBtn.href = '/library/export' + (qs ? '?' + qs : '');
    }
  }
});

// ── Analytics charts ──────────────────────────────────────────────────────────

function initAnalyticsCharts() {
  fetch('/analytics/snapshots')
    .then(r => r.json())
    .then(snaps => {
      if (!snaps || snaps.length === 0) {
        document.getElementById('chart-no-data')?.classList.remove('hidden');
        return;
      }
      const labels = snaps.map(s => s.date);
      // Chart.js paints on a canvas and parses colours itself: it has no idea
      // what var(--accent) means and falls back to black, which on this
      // background is an invisible chart. The tokens stay the single source
      // of truth, they are just resolved to a real value before being handed
      // over. Reading them back as 6 digit hex also keeps `+ '20'` valid, an
      // 8 digit hex with alpha.
      const jeton = (nom) => getComputedStyle(document.documentElement)
        .getPropertyValue(nom).trim() || '#d5c69f';
      const primary = jeton('--accent');
      const sky = '#38bdf8';
      const slate = jeton('--filet-fort');
      const chartDefaults = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: jeton('--doux'), font: { size: 12 } } } },
        scales: {
          x: { ticks: { color: jeton('--sourd'), maxTicksLimit: 10 }, grid: { color: jeton('--filet') } },
          y: { ticks: { color: jeton('--sourd') }, grid: { color: jeton('--filet') } },
        },
      };

      const sizeCtx = document.getElementById('chart-size');
      if (sizeCtx) {
        new Chart(sizeCtx, {
          type: 'line',
          data: {
            labels,
            datasets: [
              { label: 'Total (GB)', data: snaps.map(s => s.size_gb), borderColor: primary, backgroundColor: primary + '20', tension: 0.3, fill: true },
              { label: 'Movies (GB)', data: snaps.map(s => s.movies_size_gb), borderColor: sky, backgroundColor: sky + '10', tension: 0.3 },
              { label: 'Series (GB)', data: snaps.map(s => s.series_size_gb), borderColor: slate, backgroundColor: slate + '10', tension: 0.3 },
            ],
          },
          options: { ...chartDefaults, plugins: { ...chartDefaults.plugins, title: { display: false } } },
        });
      }

      const itemsCtx = document.getElementById('chart-items');
      if (itemsCtx) {
        new Chart(itemsCtx, {
          type: 'line',
          data: {
            labels,
            datasets: [
              { label: 'Total', data: snaps.map(s => s.total), borderColor: primary, tension: 0.3 },
              { label: 'Watched', data: snaps.map(s => s.watched), borderColor: '#4ade80', tension: 0.3 },
              // Dashed, because green against red is the one pair colour
              // blindness collapses: the shape has to carry the difference too.
              { label: 'Unwatched', data: snaps.map(s => s.unwatched), borderColor: '#f87171', borderDash: [6, 4], tension: 0.3 },
            ],
          },
          options: chartDefaults,
        });
      }
    })
    .catch(err => console.error('Analytics data failed:', err));
}

// History: expand a clamped failure message. The reason a deletion failed is
// often the only actionable output of the run, so it must be fully readable.
function toggleErrorDetail(el) {
  const expanded = el.style.webkitLineClamp === 'unset';
  el.style.webkitLineClamp = expanded ? '2' : 'unset';
}
