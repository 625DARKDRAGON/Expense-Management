/* Shared front-end helpers used by every page template. */

// ── Formatting ──────────────────────────────────────────────
function formatINR(n) {
    return '₹' + Number(n || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatDate(d) {
    return new Date(d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function formatMonth(month, style = 'short') {
    return new Date(month + '-01').toLocaleDateString('en-IN', { month: style, year: style === 'long' ? 'numeric' : undefined });
}

function todayISO() {
    return new Date().toISOString().split('T')[0];
}

function pluralise(count, word) {
    return `${count} ${word}${count !== 1 ? 's' : ''}`;
}

// ── HTTP ────────────────────────────────────────────────────
async function apiGet(url) {
    const res = await fetch(url);
    return res.json();
}

async function apiGetAll(urls) {
    return Promise.all(urls.map(apiGet));
}

async function apiSend(url, method, body) {
    const res = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body)
    });
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, data };
}

const apiPost = (url, body) => apiSend(url, 'POST', body);
const apiDelete = (url) => apiSend(url, 'DELETE');

// ── Feedback ────────────────────────────────────────────────
function showAlert(msg, type = 'success', containerId = 'alertBox') {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.innerHTML = `<div class="alert alert-${type}">${type === 'success' ? '✓' : '✕'} ${msg}</div>`;
    setTimeout(() => { if (el) el.innerHTML = ''; }, 4000);
}

async function handleLogout() {
    if (!confirm('Logout?')) return;
    await apiPost('/api/logout');
    window.location.href = '/';
}

// ── Markup building blocks ──────────────────────────────────
function emptyState(icon, message) {
    const iconHtml = icon ? `<div class="empty-state-icon">${icon}</div>` : '';
    return `<div class="empty-state">${iconHtml}<p>${message}</p></div>`;
}

function emptyRow(colspan, icon, message) {
    return `<tr><td colspan="${colspan}">${emptyState(icon, message)}</td></tr>`;
}

function progressClass(pct) {
    return pct < 70 ? 'safe' : pct < 90 ? 'warn' : 'danger';
}

const TYPE_STYLES = {
    debit: { colorVar: 'var(--red)', barClass: 'danger', sign: '-', tint: 'rgba(240,79,106,0.12)' },
    credit: { colorVar: 'var(--green)', barClass: 'safe', sign: '+', tint: 'rgba(34,201,122,0.12)' }
};

// ── Renderers shared across pages ───────────────────────────
function renderCategoryBars(containerId, cats, type, emptyIcon, emptyMessage) {
    const el = document.getElementById(containerId);
    if (!el) return;
    if (cats.length === 0) {
        el.innerHTML = emptyState(emptyIcon, emptyMessage);
        return;
    }
    const { colorVar, barClass } = TYPE_STYLES[type];
    const max = cats[0].total;
    el.innerHTML = cats.map(c => `
        <div style="margin-bottom:14px;">
            <div style="display:flex;justify-content:space-between;margin-bottom:5px;font-size:13px;">
                <span>${c.category}</span>
                <span style="font-family:var(--mono);color:${colorVar};">${formatINR(c.total)}</span>
            </div>
            <div class="progress-bar-wrap">
                <div class="progress-bar ${barClass}" style="width:${(c.total / max * 100).toFixed(1)}%"></div>
            </div>
            <div style="font-size:11px;color:var(--text-dim);margin-top:3px;">${pluralise(c.count, 'transaction')}</div>
        </div>
    `).join('');
}

function renderTopCategories(containerId, cats, type, limit = 5) {
    const el = document.getElementById(containerId);
    if (!el) return;
    if (cats.length === 0) {
        el.innerHTML = emptyState(null, 'No data yet');
        return;
    }
    const { colorVar, tint } = TYPE_STYLES[type];
    el.innerHTML = cats.slice(0, limit).map((c, i) => `
        <div style="display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--border);">
            <div style="width:28px;height:28px;border-radius:6px;background:${tint};display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:${colorVar};font-family:var(--mono);">${i + 1}</div>
            <div style="flex:1;font-size:14px;">${c.category}</div>
            <div style="font-family:var(--mono);font-weight:700;color:${colorVar};font-size:14px;">${formatINR(c.total)}</div>
        </div>
    `).join('');
}

/**
 * Render transaction rows. When `showType` is true a type badge column is
 * included (all-transactions view); otherwise the amount sign follows the
 * single type of the page (debited / credited views).
 */
function renderTransactionRows(containerId, txns, { showType = false, emptyIcon, emptyMessage } = {}) {
    const body = document.getElementById(containerId);
    if (!body) return;
    const colspan = showType ? 7 : 6;
    if (txns.length === 0) {
        body.innerHTML = emptyRow(colspan, emptyIcon, emptyMessage);
        return;
    }
    body.innerHTML = txns.map((t, i) => {
        const { colorVar, sign } = TYPE_STYLES[t.type];
        const typeCell = showType
            ? `<td><span class="badge badge-${t.type}">${t.type === 'debit' ? '↓ Debit' : '↑ Credit'}</span></td>`
            : '';
        return `
            <tr>
                <td style="color:var(--text-dim);font-family:var(--mono);font-size:12px;">${i + 1}</td>
                <td style="font-family:var(--mono);font-size:12px;">${formatDate(t.date)}</td>
                ${typeCell}
                <td><span class="cat-badge">${t.category}</span></td>
                <td>${t.description}</td>
                <td style="font-family:var(--mono);font-weight:700;color:${colorVar};">${sign}${formatINR(t.amount)}</td>
                <td><button class="btn btn-danger" onclick="deleteTx(${t.id})">Delete</button></td>
            </tr>
        `;
    }).join('');
}

/** Compact limit progress card (dashboard). */
function limitProgressCard(label, spent, cap) {
    const pct = Math.min((spent / cap) * 100, 100);
    return `<div class="card">
        <div class="stat-label">${label}</div>
        <div style="display:flex;justify-content:space-between;margin:8px 0;font-size:13px;">
            <span style="color:var(--text-dim)">Spent: ${formatINR(spent)}</span>
            <span>Limit: ${formatINR(cap)}</span>
        </div>
        <div class="progress-bar-wrap"><div class="progress-bar ${progressClass(pct)}" style="width:${pct}%"></div></div>
        <div style="font-size:12px;color:var(--text-dim);margin-top:6px;">${pct.toFixed(1)}% used</div>
    </div>`;
}

/** Detailed limit status panel (limits page). */
function renderLimitStatus(containerId, spent, cap, spentLabel, capLabel) {
    const el = document.getElementById(containerId);
    if (!el) return;
    if (!cap) {
        el.innerHTML = emptyState('🔓', `No ${capLabel} set`);
        return;
    }
    const pct = Math.min((spent / cap) * 100, 100);
    const remaining = Math.max(cap - spent, 0);
    el.innerHTML = `
        <div style="display:flex;justify-content:space-between;margin-bottom:12px;">
            <div>
                <div style="font-size:22px;font-weight:800;font-family:var(--mono);color:var(--red);">${formatINR(spent)}</div>
                <div style="font-size:12px;color:var(--text-dim);font-family:var(--mono);">${spentLabel}</div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:22px;font-weight:800;font-family:var(--mono);">${formatINR(cap)}</div>
                <div style="font-size:12px;color:var(--text-dim);font-family:var(--mono);">${capLabel}</div>
            </div>
        </div>
        <div class="progress-bar-wrap" style="height:12px;">
            <div class="progress-bar ${progressClass(pct)}" style="width:${pct}%"></div>
        </div>
        <div style="display:flex;justify-content:space-between;margin-top:8px;font-size:12px;font-family:var(--mono);">
            <span style="color:var(--text-dim);">${pct.toFixed(1)}% used</span>
            <span style="color:${remaining > 0 ? 'var(--green)' : 'var(--red)'};">${remaining > 0 ? formatINR(remaining) + ' left' : 'LIMIT REACHED'}</span>
        </div>
    `;
}

/** Set a stat value and colour it green/red based on its sign. */
function setSignedStat(elementId, value) {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.textContent = formatINR(value);
    el.className = 'stat-value ' + (value >= 0 ? 'green' : 'red');
}

function setStat(elementId, value, format = true) {
    const el = document.getElementById(elementId);
    if (el) el.textContent = format ? formatINR(value) : value;
}

/** Delete a transaction after confirmation, then run `reload`. */
async function deleteTransaction(id, reload, confirmMessage = 'Delete this transaction?') {
    if (!confirm(confirmMessage)) return;
    const { ok } = await apiDelete('/api/transactions/' + id);
    if (ok) {
        showAlert('Deleted!', 'success');
        reload();
    }
}

// ── Sidebar avatar initials ─────────────────────────────────
(function initAvatar() {
    const nameEl = document.getElementById('sidebarUserName');
    const avatarEl = document.getElementById('userAvatar');
    if (!nameEl || !avatarEl) return;
    const n = nameEl.textContent.trim();
    avatarEl.textContent = n ? n[0].toUpperCase() : 'U';
})();
