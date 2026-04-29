'use strict';

// ── State ────────────────────────────────────────────────────────────────────
let currentBet = 10;
let gameState  = null;

// ── Boot ────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  fetch('/api/state').then(r => r.json()).then(applyState);
});

// ── API helpers ──────────────────────────────────────────────────────────────
function post(url, body) {
  return fetch(url, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body),
  }).then(r => r.json()).then(applyState);
}

function newGame() {
  const br = parseFloat(prompt('Starting bankroll ($):', '1000') || '1000');
  if (!isNaN(br) && br > 0) post('/api/new', {bankroll: br});
}

function setBet(amount) {
  currentBet = amount;
  document.getElementById('bet-display').textContent = '$' + amount;
}

function deal()    { post('/api/deal',   {bet: currentBet}); }
function act(code) { post('/api/action', {action: code});    }

// ── Apply state ──────────────────────────────────────────────────────────────
function applyState(s) {
  if (!s || s.error) return;
  gameState = s;

  // Bankroll / bet
  document.getElementById('bankroll').textContent = '$' + s.bankroll.toLocaleString(undefined, {minimumFractionDigits:2, maximumFractionDigits:2});
  document.getElementById('bet-display').textContent = '$' + s.bet;
  currentBet = s.bet;

  // Message / feedback
  document.getElementById('message').textContent = s.msg || '';
  const fb = document.getElementById('feedback');
  fb.textContent = s.fb || '';
  fb.className = 'feedback' + (s.fb ? (s.fb_ok ? ' ok' : ' wrong') : '');

  // Header stats
  document.getElementById('stat-hands').textContent = 'Hands: ' + s.hands_played;
  document.getElementById('stat-edge').textContent  = s.edge !== null
    ? 'Edge: ' + (s.edge >= 0 ? '+' : '') + s.edge.toFixed(2) + '%' : 'Edge: —';
  document.getElementById('stat-acc').textContent   = s.accuracy !== null
    ? 'Accuracy: ' + s.accuracy.toFixed(0) + '% (' + s.correct_count + '/' + s.decisions + ')' : 'Accuracy: —';

  // Cards
  renderDealer(s);
  renderPlayer(s);

  // Count
  renderCount(s);

  // Buttons
  renderButtons(s);

  // History
  renderHistory(s.history);
}

// ── Dealer rendering ─────────────────────────────────────────────────────────
function renderDealer(s) {
  const row = document.getElementById('dealer-cards');
  row.innerHTML = '';
  if (!s.dealer) return;

  document.getElementById('dealer-total').textContent = s.dealer.total_str;
  s.dealer.cards.forEach(c => row.appendChild(makeCard(c)));
}

// ── Player rendering ─────────────────────────────────────────────────────────
function renderPlayer(s) {
  const area = document.getElementById('player-area');
  area.innerHTML = '';

  s.hands.forEach((hand, i) => {
    const group = document.createElement('div');
    group.className = 'player-hand-group'
      + (hand.active ? ' active' : '')
      + (hand.is_bust ? ' busted' : '');

    // Info row
    const info = document.createElement('div');
    info.className = 'hand-info';
    const betTxt = '$' + hand.bet + (hand.doubled ? ' ×2' : '');
    const totalTxt = hand.is_bust ? 'BUST' : hand.total_str;
    info.innerHTML = `<span>${betTxt}</span> <span class="hand-total">[${totalTxt}]</span>`
      + (hand.is_bust ? ' <span class="bust-label">BUST</span>' : '');
    group.appendChild(info);

    // Cards row
    const cards = document.createElement('div');
    cards.className = 'hand-row';
    hand.cards.forEach(c => cards.appendChild(makeCard(c)));
    group.appendChild(cards);

    // Result badge
    if (hand.result) {
      const badge = document.createElement('div');
      const R = hand.result.outcome;
      const labels = {win:'WIN',loss:'LOSS',push:'PUSH',blackjack:'BLACKJACK',surrender:'SURRENDER'};
      badge.className = 'result-badge result-' + R;
      const sign = hand.result.net > 0 ? '+' : '';
      badge.textContent = (labels[R] || R.toUpperCase()) + '  ' + sign + '$' + Math.abs(hand.result.net).toFixed(0);
      group.appendChild(badge);
    }

    area.appendChild(group);
  });
}

// ── Card element ─────────────────────────────────────────────────────────────
function makeCard(c) {
  const el = document.createElement('div');
  if (c.hidden) {
    el.className = 'card face-down';
    return el;
  }
  el.className = 'card ' + (c.red ? 'red' : 'black');
  el.innerHTML =
    `<div class="card-tl"><div class="card-rank">${c.rank}</div><div class="card-suit-sm">${c.symbol}</div></div>` +
    `<div class="card-center">${c.symbol}</div>` +
    `<div class="card-br"><div class="card-rank">${c.rank}</div><div class="card-suit-sm">${c.symbol}</div></div>`;
  return el;
}

// ── Count display ────────────────────────────────────────────────────────────
function renderCount(s) {
  const tc = s.tc;
  const cls = tc >= 3 ? 'count-pos3' : tc >= 2 ? 'count-pos2' : tc >= 1 ? 'count-pos1' :
              tc <=-3 ? 'count-neg3' : tc <=-2 ? 'count-neg2' : tc <=-1 ? 'count-neg1' : '';

  const rcEl = document.getElementById('rc');
  const tcEl = document.getElementById('tc');
  rcEl.textContent = (s.rc >= 0 ? '+' : '') + s.rc;
  tcEl.textContent = (tc >= 0 ? '+' : '') + tc.toFixed(1);
  rcEl.className = 'count-val ' + cls;
  tcEl.className = 'count-val ' + cls;

  document.getElementById('decks-left').textContent = s.decks_left.toFixed(1);
  document.getElementById('cards-left').textContent = s.cards_left;

  const pct = s.cards_left / 312;
  const bar = document.getElementById('shoe-bar');
  bar.style.width = (pct * 100).toFixed(1) + '%';
  bar.style.background = pct > 0.4 ? '#22cc44' : pct > 0.2 ? '#ffaa22' : '#ff4444';
}

// ── Buttons ──────────────────────────────────────────────────────────────────
function renderButtons(s) {
  const idle   = s.state === 'idle';
  const player = s.state === 'player';
  const acts   = s.actions || {};

  setBtn('btn-deal', idle);
  setBtn('btn-H',    player && acts.H);
  setBtn('btn-S',    player && acts.S);
  setBtn('btn-D',    player && acts.D);
  setBtn('btn-P',    player && acts.P);
  setBtn('btn-R',    player && acts.R);
}

function setBtn(id, enabled) {
  const btn = document.getElementById(id);
  if (!btn) return;
  btn.disabled = !enabled;
  if (id !== 'btn-deal') {
    btn.style.background = enabled ? '#1b5e20' : '#2a2a2a';
    btn.style.color      = enabled ? 'white'   : '#555';
  }
}

// ── Decision history ─────────────────────────────────────────────────────────
function renderHistory(history) {
  const list = document.getElementById('history-list');
  const wasAtBottom = list.scrollHeight - list.scrollTop <= list.clientHeight + 10;

  list.innerHTML = '';
  history.forEach(h => {
    const line = document.createElement('div');
    line.className = h.ok ? 'h-ok' : 'h-wrong';
    const mark = h.ok ? '✓' : '✗';
    const cards = h.cards.padEnd(10);
    const note  = h.ok ? h.chosen : `${h.chosen}  (${h.correct})`;
    line.textContent = `${mark}  ${cards} vs ${h.up.padEnd(2)}  →  ${note}`;
    list.appendChild(line);
  });

  if (wasAtBottom) list.scrollTop = list.scrollHeight;

  // Accuracy badge
  const badge = document.getElementById('acc-badge');
  if (gameState && gameState.decisions > 0) {
    const acc = gameState.accuracy;
    badge.textContent = acc.toFixed(0) + '%  (' + gameState.correct_count + '/' + gameState.decisions + ')';
    badge.style.color = acc >= 80 ? '#22dd77' : acc >= 60 ? '#ffaa33' : '#ff5555';
  } else {
    badge.textContent = '—';
  }
}
