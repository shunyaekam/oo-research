import {byId, copy, date, el, segment, status, table} from './pay.js';

const SHA256_PATH_RE = /^\/r\/([0-9a-f]{64})$/;

function readReceiptSha() {
  const match = SHA256_PATH_RE.exec(location.pathname);
  return match ? match[1] : '';
}

function canonicalize(value) {
  if (value === null || typeof value !== 'object') {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return '[' + value.map(canonicalize).join(',') + ']';
  }
  const keys = Object.keys(value).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  return '{' + keys.map(k => JSON.stringify(k) + ':' + canonicalize(value[k])).join(',') + '}';
}

async function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
}

async function verifyInBrowser(receipt, urlSha) {
  if (!globalThis.crypto || !globalThis.crypto.subtle) {
    return {available: false, ok: false, detail: 'Web Crypto unavailable'};
  }
  try {
    const unsigned = {};
    for (const [k, v] of Object.entries(receipt)) {
      if (k !== 'receipt_sha256') unsigned[k] = v;
    }
    const [computedReceipt, computedInput, computedOutput] = await Promise.all([
      sha256Hex(canonicalize(unsigned)),
      sha256Hex(canonicalize(receipt.inputs)),
      sha256Hex(canonicalize(receipt.outputs)),
    ]);
    const receiptMatch =
      computedReceipt === receipt.receipt_sha256 && computedReceipt === urlSha;
    const inputMatch = computedInput === receipt.input_sha256;
    const outputMatch = computedOutput === receipt.output_sha256;
    return {
      available: true,
      ok: receiptMatch && inputMatch && outputMatch,
      computedReceipt,
      computedInput,
      computedOutput,
    };
  } catch (error) {
    return {available: true, ok: false, detail: String(error?.message || error)};
  }
}

function formatCellValue(value) {
  if (value == null) return '—';
  if (typeof value === 'string') return value;
  if (typeof value === 'boolean' || typeof value === 'number') return String(value);
  return JSON.stringify(value);
}

function renderNegativeControls(container, controls) {
  const list = Array.isArray(controls) ? controls : [];
  const rows = list.map((ctrl, idx) => {
    if (!ctrl || typeof ctrl !== 'object') {
      return [`Control #${idx + 1}`, 'unknown', formatCellValue(ctrl)];
    }
    const name = ctrl.name || ctrl.id || ctrl.control || `Control #${idx + 1}`;
    const outcome = ctrl.passed === true ? 'passed' : ctrl.passed === false ? 'failed' : 'unknown';
    const badge = el('span', outcome, 'console-badge');
    badge.dataset.mode = ctrl.passed === true ? 'free' : ctrl.passed === false ? 'quote' : 'metered';
    const extra = {};
    for (const [k, v] of Object.entries(ctrl)) {
      if (!['name', 'id', 'control', 'passed'].includes(k)) extra[k] = v;
    }
    const detail = ctrl.detail || ctrl.reason || ctrl.message || (
      Object.keys(extra).length ? JSON.stringify(extra) : '—'
    );
    return [String(name), badge, String(detail)];
  });
  table(container, ['Control', 'Result', 'Detail'], rows, 'No negative controls recorded.');
}

function renderProviderRefs(container, refs) {
  const list = Array.isArray(refs) ? refs : [];
  const rows = list.map((ref, idx) => {
    if (!ref || typeof ref !== 'object') {
      return [`Ref #${idx + 1}`, '—', formatCellValue(ref)];
    }
    const provider = ref.provider || ref.source || ref.system || `Ref #${idx + 1}`;
    const id = ref.ref || ref.id || ref.job_id || ref.call_id || ref.url || '—';
    const extra = {};
    for (const [k, v] of Object.entries(ref)) {
      if (!['provider', 'source', 'system', 'ref', 'id', 'job_id', 'call_id', 'url'].includes(k)) {
        extra[k] = v;
      }
    }
    const details = Object.keys(extra).length ? JSON.stringify(extra) : '—';
    return [String(provider), String(id), details];
  });
  table(container, ['Provider', 'Reference', 'Metadata'], rows, 'No provider references recorded.');
}

function initReceiptPage() {
  const urlSha = readReceiptSha();
  const view = byId('receipt-view');
  const titleEl = byId('receipt-title');
  const statusBadge = byId('receipt-status-badge');
  const browserBadge = byId('browser-verify-badge');
  const endpointEl = byId('receipt-endpoint');
  const evidenceKindEl = byId('receipt-evidence-kind');
  const createdAtEl = byId('receipt-created-at');
  const publishedAtEl = byId('receipt-published-at');
  const claimScopeEl = byId('receipt-claim-scope');
  const shaEl = byId('receipt-sha256');
  const inputShaEl = byId('receipt-input-sha256');
  const outputShaEl = byId('receipt-output-sha256');
  const boundaryVerifiedEl = byId('boundary-verified');
  const boundaryUnestablishedEl = byId('boundary-unestablished');
  const controlsEl = byId('negative-controls');
  const refsEl = byId('provider-refs');
  const inputsEl = byId('receipt-inputs');
  const outputsEl = byId('receipt-outputs');
  const checksEl = byId('receipt-checks');
  const copyVerifyBtn = byId('btn-copy-verify');
  const copyCurlBtn = byId('btn-copy-curl');
  const copyShaBtn = byId('btn-copy-sha');

  let activeApiUrl = '';
  let activeSha = urlSha;

  copyVerifyBtn.addEventListener('click', () => {
    if (!activeApiUrl) return;
    void copy(`curl -sf ${activeApiUrl} | toorus verify -`);
  });
  copyCurlBtn.addEventListener('click', () => {
    if (!activeApiUrl) return;
    void copy(`curl -sf ${activeApiUrl}`);
  });
  copyShaBtn.addEventListener('click', () => {
    if (!activeSha) return;
    void copy(activeSha);
  });

  async function load() {
    if (!urlSha) {
      status('Invalid receipt URL. Expected /r/<64-char sha256>.', true);
      return;
    }
    status('Loading and verifying proof receipt…');
    try {
      const response = await fetch(`/api/receipts/${segment(urlSha)}`, {
        credentials: 'omit',
        cache: 'no-store',
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload.message || payload.error || `Request failed (${response.status}).`);
      }

      const receipt = payload.receipt || {};
      const verification = payload.verification || {};
      const controlsPassed = payload.controls_passed !== false;
      activeSha = payload.receipt_sha256 || receipt.receipt_sha256 || urlSha;
      activeApiUrl = payload.api_url || `${location.origin}/api/receipts/${segment(activeSha)}`;

      const browserCheck = await verifyInBrowser(receipt, urlSha);
      const serverOk = verification.verified === true;
      const hashOk = serverOk && (!browserCheck.available || browserCheck.ok);

      titleEl.textContent = receipt.endpoint_id || payload.endpoint_id || 'Proof receipt';
      endpointEl.textContent = receipt.endpoint_id || payload.endpoint_id || '—';
      evidenceKindEl.textContent = receipt.evidence_kind || payload.evidence_kind || '—';
      createdAtEl.textContent = receipt.created_at
        ? String(receipt.created_at)
        : date(payload.created_at);
      publishedAtEl.textContent = date(payload.published_at);
      claimScopeEl.textContent = receipt.claim_scope || payload.claim_scope || '—';
      shaEl.textContent = activeSha;
      inputShaEl.textContent = receipt.input_sha256 || '—';
      outputShaEl.textContent = receipt.output_sha256 || '—';

      const boundary = receipt.claim_boundary && typeof receipt.claim_boundary === 'object'
        ? receipt.claim_boundary
        : {};
      boundaryVerifiedEl.textContent = boundary.verified || '—';
      boundaryUnestablishedEl.textContent = boundary.unestablished || '—';

      if (!hashOk) {
        statusBadge.textContent = 'INTEGRITY FAILED';
        statusBadge.dataset.mode = 'quote';
      } else if (controlsPassed) {
        statusBadge.textContent = 'VERIFIED';
        statusBadge.dataset.mode = 'free';
      } else {
        statusBadge.textContent = 'INTEGRITY_OK · NEGATIVE CONTROLS FAILED';
        statusBadge.dataset.mode = 'metered';
      }

      if (!browserCheck.available) {
        browserBadge.textContent = 'Browser Web Crypto unavailable';
        browserBadge.dataset.mode = 'byok';
      } else if (browserCheck.ok) {
        browserBadge.textContent = 'Verified in browser (SHA-256 match)';
        browserBadge.dataset.mode = 'free';
      } else {
        browserBadge.textContent = 'Browser SHA-256 mismatch';
        browserBadge.dataset.mode = 'quote';
      }

      renderNegativeControls(controlsEl, receipt.negative_controls);
      renderProviderRefs(refsEl, receipt.provider_refs);
      inputsEl.textContent = JSON.stringify(receipt.inputs ?? null, null, 2);
      outputsEl.textContent = JSON.stringify(receipt.outputs ?? null, null, 2);
      checksEl.textContent = JSON.stringify(verification.checks || [], null, 2);

      view.hidden = false;
      if (!hashOk) {
        status('Receipt integrity check failed.', true);
      } else if (!controlsPassed) {
        status('Receipt integrity verified, but one or more negative controls failed.');
      } else {
        status('Receipt verified server-side and in browser.');
      }
    } catch (error) {
      status(error.message, true);
    }
  }

  void load();
}

if (document.body.dataset.portal === 'receipt') initReceiptPage();
