import {byId, date, dollars, segment, status, words} from './pay.js';

const TOKEN_HEADER = 'X-Toorus-Approval-Token';

function readFragmentToken() {
  const raw = location.hash.startsWith('#') ? location.hash.slice(1) : location.hash;
  if (!raw) return '';
  const params = new URLSearchParams(raw);
  return params.get('token') || '';
}

function readApprovalId() {
  const match = /^\/approve\/([^/]+)$/.exec(location.pathname);
  if (!match) return '';
  try {
    return decodeURIComponent(match[1]);
  } catch {
    return '';
  }
}

function formatRemaining(seconds) {
  if (seconds <= 0) return 'Expired';
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  if (hrs > 0) return `${hrs}h ${String(mins).padStart(2, '0')}m ${String(secs).padStart(2, '0')}s`;
  return `${mins}m ${String(secs).padStart(2, '0')}s`;
}

function badgeMode(state) {
  if (state === 'pending') return 'metered';
  if (state === 'denied' || state === 'expired') return 'quote';
  return 'free';
}

function initApprovalPage() {
  const approvalId = readApprovalId();
  const storageKey = approvalId ? `toorus_apr_${approvalId}` : '';
  let token = readFragmentToken();
  if (token && storageKey) {
    try {
      sessionStorage.setItem(storageKey, token);
    } catch {
      // Ignore storage quota / privacy mode errors.
    }
  } else if (!token && storageKey) {
    try {
      token = sessionStorage.getItem(storageKey) || '';
    } catch {
      token = '';
    }
  }
  if (location.hash) {
    history.replaceState(null, '', location.pathname);
  }

  const sheet = byId('approval-sheet');
  const badge = byId('approval-status');
  const amountEl = byId('approval-amount');
  const capEl = byId('approval-cap');
  const eigEl = byId('approval-eig');
  const countdownEl = byId('approval-countdown');
  const endpointEl = byId('approval-endpoint');
  const supplierEl = byId('approval-supplier');
  const reasonEl = byId('approval-reason');
  const expiresAtEl = byId('approval-expires-at');
  const metaEl = byId('approval-meta');
  const decisionInfoEl = byId('approval-decision-info');
  const summaryEl = byId('approval-summary');
  const ownerTokenInput = byId('owner-token');
  const approveBtn = byId('btn-approve');
  const denyBtn = byId('btn-deny');

  if (ownerTokenInput) {
    try {
      const savedOwner = sessionStorage.getItem('toorus_token') || '';
      if (savedOwner && !ownerTokenInput.value) ownerTokenInput.value = savedOwner;
    } catch {
      // Ignore storage errors.
    }
  }

  let timerId = null;
  let current = null;

  function stopTimer() {
    if (timerId !== null) {
      clearInterval(timerId);
      timerId = null;
    }
  }

  function setButtonsDisabled(disabled) {
    approveBtn.disabled = disabled;
    denyBtn.disabled = disabled;
  }

  function updateCountdown() {
    if (!current) return;
    if (current.status !== 'pending') {
      countdownEl.textContent = current.status === 'expired' ? 'Expired' : 'Closed';
      stopTimer();
      return;
    }
    const remaining = current.expires_at - Math.floor(Date.now() / 1000);
    countdownEl.textContent = formatRemaining(remaining);
    if (remaining <= 0) {
      current.status = 'expired';
      badge.textContent = 'expired';
      badge.dataset.mode = badgeMode('expired');
      setButtonsDisabled(true);
      decisionInfoEl.textContent = 'This approval sheet has expired and can no longer be authorized.';
      decisionInfoEl.hidden = false;
      status('This approval request has expired.', true);
      stopTimer();
    }
  }

  function render(data) {
    current = data;
    badge.textContent = data.status;
    badge.dataset.mode = badgeMode(data.status);
    amountEl.textContent = dollars(data.amount_micro);
    capEl.textContent = data.cap_micro == null ? 'No cap set' : dollars(data.cap_micro);
    eigEl.textContent = data.eig_bits_per_usd == null
      ? '—'
      : Number(data.eig_bits_per_usd).toFixed(3);
    endpointEl.textContent = data.endpoint_id;
    supplierEl.textContent = data.supplier;
    reasonEl.textContent = words(data.reason);
    expiresAtEl.textContent = date(data.expires_at);
    metaEl.textContent = `Approval ${data.approval_id}` +
      (data.agent_token_id ? ` · Agent ${data.agent_token_id}` : '');
    summaryEl.textContent = JSON.stringify(data.request_summary || {}, null, 2);

    const actionable = data.status === 'pending' &&
      data.expires_at > Math.floor(Date.now() / 1000);
    setButtonsDisabled(!actionable);

    if (data.status === 'approved' || data.status === 'denied') {
      decisionInfoEl.textContent = `Decision recorded: ${data.status}` +
        (data.decided_by ? ` by ${data.decided_by}` : '') +
        (data.decided_at ? ` at ${date(data.decided_at)}` : '') + '.';
      decisionInfoEl.hidden = false;
      stopTimer();
    } else if (data.status === 'expired' || !actionable) {
      decisionInfoEl.textContent = 'This approval sheet has expired and can no longer be authorized.';
      decisionInfoEl.hidden = false;
      stopTimer();
    } else {
      decisionInfoEl.hidden = true;
      stopTimer();
      timerId = setInterval(updateCountdown, 1000);
    }

    updateCountdown();
    sheet.hidden = false;
  }

  async function requestJson(url, options = {}) {
    const headers = {
      [TOKEN_HEADER]: token,
      ...(options.body ? {'Content-Type': 'application/json'} : {}),
      ...(options.headers || {}),
    };
    const response = await fetch(url, {
      ...options,
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      credentials: 'omit',
      cache: 'no-store',
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(payload.message || payload.error || `Request failed (${response.status}).`);
      error.status = response.status;
      error.code = payload.error;
      throw error;
    }
    return payload;
  }

  async function submitDecision(decision) {
    if (!approvalId || !token) return;
    const ownerToken = ownerTokenInput ? ownerTokenInput.value.trim() : '';
    if (!ownerToken) {
      status('Enter your human owner bearer token before approving or denying.', true);
      if (ownerTokenInput) ownerTokenInput.focus();
      return;
    }
    setButtonsDisabled(true);
    status(decision === 'approve' ? 'Authorizing request…' : 'Denying request…');
    try {
      const updated = await requestJson(`/api/approvals/${segment(approvalId)}/decide`, {
        method: 'POST',
        headers: {Authorization: `Bearer ${ownerToken}`},
        body: {decision},
      });
      if (storageKey) {
        try {
          sessionStorage.removeItem(storageKey);
        } catch {
          // Ignore storage errors.
        }
      }
      render(updated);
      status(
        updated.status === 'approved'
          ? 'Request approved and authorized.'
          : 'Request denied.',
        false
      );
    } catch (error) {
      status(error.message, true);
      if (error.status === 409 || error.status === 410) {
        if (error.status === 410 && current) {
          current.status = 'expired';
          render(current);
        } else if (error.status === 409 && approvalId && token) {
          try {
            render(await requestJson(`/api/approvals/${segment(approvalId)}`));
          } catch {
            setButtonsDisabled(true);
          }
        }
      } else {
        setButtonsDisabled(false);
      }
    }
  }

  approveBtn.addEventListener('click', () => void submitDecision('approve'));
  denyBtn.addEventListener('click', () => void submitDecision('deny'));

  async function load() {
    if (!approvalId) {
      status('Missing approval ID in URL.', true);
      return;
    }
    if (!token) {
      status('Missing approval token fragment (#token=...). Open the full signed link.', true);
      return;
    }
    status('Loading approval request…');
    try {
      const data = await requestJson(`/api/approvals/${segment(approvalId)}`);
      render(data);
      if (data.status === 'pending') {
        status('Review the details below and approve or deny this spend request.');
      } else if (data.status === 'expired') {
        status('This approval request has expired.', true);
      } else {
        status(`This approval request is already ${data.status}.`);
      }
    } catch (error) {
      status(error.message, true);
    }
  }

  void load();
}

if (document.body.dataset.portal === 'approve') initApprovalPage();
