// The three portals share these helpers through same-origin ES module imports.
export const byId = id => document.getElementById(id);
export const segment = encodeURIComponent;
export const words = value => String(value ?? '—').replaceAll('_', ' ');
export const splitList = value => value.split(/[,\n]/).map(item => item.trim()).filter(Boolean);
export const dollars = value => value == null ? '—' : new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', maximumFractionDigits: 6
}).format(value / 1e6);
export const date = value => value ? new Date(value * 1000).toLocaleString() : '—';

export function micro(value) {
  if (!/^\d*(?:\.\d{1,6})?$/.test(value) || !value) {
    throw new Error('Enter a USD amount with up to six decimal places.');
  }
  const [whole, fraction = ''] = value.split('.');
  const amount = Number(whole) * 1e6 + Number(fraction.padEnd(6, '0'));
  if (!Number.isSafeInteger(amount) || amount > 1e15) throw new Error('Amount is too large.');
  return amount;
}

export function object(value, label) {
  let parsed;
  try { parsed = JSON.parse(value); } catch { throw new Error(label + ' must be valid JSON.'); }
  if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error(label + ' must be a JSON object.');
  }
  return parsed;
}

export function el(tag, content, className) {
  const node = document.createElement(tag);
  if (content != null) node.append(content);
  if (className) node.className = className;
  return node;
}

export function inspect(label, value) {
  const details = el('details');
  details.append(el('summary', label), el('pre', JSON.stringify(value, null, 2)));
  return details;
}

export function status(message, error = false, node = byId('status')) {
  node.textContent = message;
  node.toggleAttribute('data-error', error);
}

export function button(label, action, className) {
  const control = el('button', label, className);
  control.type = 'button';
  control.addEventListener('click', async () => {
    control.disabled = true;
    try { await action(); } catch (error) { status(error.message, true); }
    finally { control.disabled = false; }
  });
  return control;
}

export async function copy(value, input) {
  try {
    await navigator.clipboard.writeText(value);
    status('Copied.');
  } catch {
    if (input) input.select();
    status('Select and copy the text manually.', true);
  }
}

export function submit(form, action, output = byId('status')) {
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (form.getAttribute('aria-busy') === 'true') return;
    const controls = [...form.querySelectorAll('button')].filter(control => !control.disabled);
    const fields = new FormData(form);
    controls.forEach(control => { control.disabled = true; });
    form.setAttribute('aria-busy', 'true');
    status('Working…', false, output);
    try { await action(fields, event.submitter); }
    catch (error) { status(error.message, true, output); }
    finally {
      form.removeAttribute('aria-busy');
      controls.forEach(control => { control.disabled = false; });
    }
  });
}

export function table(target, headers, rows, empty) {
  target.replaceChildren();
  if (!rows.length) {
    target.append(el('p', empty, 'muted'));
    return;
  }
  const grid = el('table');
  grid.setAttribute('aria-label', target.previousElementSibling?.textContent || headers.join(', '));
  const headings = grid.createTHead().insertRow();
  for (const heading of headers) {
    const cell = el('th', heading);
    cell.scope = 'col';
    headings.append(cell);
  }
  const body = grid.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    for (const cell of row) line.insertCell().append(cell ?? '—');
  }
  const region = el('div', grid, 'table');
  region.tabIndex = 0;
  target.append(region);
}

export function cards(target, rows, render, empty) {
  target.replaceChildren(...(rows.length ? rows.map(render) : [el('p', empty, 'muted')]));
}

export function template(id) {
  return byId(id).content.firstElementChild.cloneNode(true);
}

export function portal(role, read, render, {persistToken = true} = {}) {
  const storageKey = 'toorus.' + role + '.token';
  let token = '';
  let signingIn = false;
  let revision = 0;
  const pending = new Map();

  function tokenStorage(value) {
    if (!persistToken) return '';
    try {
      if (value === undefined) return sessionStorage.getItem(storageKey);
      if (value) sessionStorage.setItem(storageKey, value);
      else sessionStorage.removeItem(storageKey);
    } catch {
      // Restricted browser storage still permits an in-memory session.
    }
    return '';
  }

  async function api(path, {method = 'GET', body, credential = token} = {}) {
    const headers = {};
    if (credential) headers['X-Toorus-Token'] = credential;
    const serialized = body === undefined ? undefined : JSON.stringify(body);
    let fingerprint;
    if (method !== 'GET') {
      // Keep retry keys in memory. Retain the key when a gateway or network leaves the outcome unknown.
      const bytes = new TextEncoder().encode(method + '\n' + path + '\n' + (serialized ?? ''));
      const hash = await crypto.subtle.digest('SHA-256', bytes);
      fingerprint = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
      if (!pending.has(fingerprint)) pending.set(fingerprint, crypto.randomUUID());
      headers['Idempotency-Key'] = pending.get(fingerprint);
      if (serialized !== undefined) headers['Content-Type'] = 'application/json';
    }
    let response;
    try {
      response = await fetch(path, {
        method, headers, body: serialized, cache: 'no-store', credentials: 'omit',
        redirect: 'error', signal: AbortSignal.timeout(45000)
      });
    } catch {
      throw new Error('Could not reach Toorus. Retry the same action when the connection returns.');
    }
    const payload = await response.json().catch(() => null);
    if (response.status === 202 && payload?.error === 'safety_require_approval') {
      // Keep the same intent key while the operator reviews the request.
      throw new Error('Operator approval required. Review ID: ' + payload.review_id);
    }
    if (!response.ok || payload === null) {
      if (fingerprint && response.status < 500 && payload !== null) pending.delete(fingerprint);
      const error = new Error(payload?.error === 'unauthorized'
        ? 'Sign-in failed. Check your credentials.'
        : payload?.error
          ? words(payload.error) + (payload.field ? ' (' + words(payload.field) + ')' : '') + '.'
          : 'Toorus returned HTTP ' + response.status + '.');
      error.code = payload?.error;
      error.status = response.status;
      throw error;
    }
    if (fingerprint) pending.delete(fingerprint);
    return payload;
  }

  async function refresh() {
    if (!token) return false;
    const current = ++revision;
    try {
      const data = await read(api);
      if (current !== revision) return false;
      render(data);
      return true;
    } catch (error) {
      if (current !== revision) return false;
      if (error.status === 401) {
        tokenStorage('');
        token = '';
        location.reload();
      }
      status(error.message, true);
      return false;
    }
  }

  async function signIn(getToken) {
    if (signingIn || token) return;
    signingIn = true;
    try {
      const value = await getToken();
      const data = await read((path, options) => api(path, {...options, credential: value}));
      render(data);
      token = value;
      pending.clear();
      tokenStorage(value);
      byId('sign-in').hidden = true;
      byId('workspace').hidden = false;
      status('');
    } catch (error) {
      if (error.status === 401) tokenStorage('');
      status(error.message, true);
    } finally {
      signingIn = false;
    }
  }

  const connectForm = byId('connect');
  submit(connectForm, async fields => {
    const value = fields.get('token').trim();
    if (!value) throw new Error('Enter a token.');
    await signIn(() => value);
    connectForm.reset();
  });
  byId('refresh').addEventListener('click', async event => {
    const control = event.currentTarget;
    if (!token) return;
    control.disabled = true;
    if (await refresh()) status('Updated.');
    control.disabled = false;
  });
  byId('disconnect').addEventListener('click', () => {
    tokenStorage('');
    location.reload();
  });

  return {
    api,
    signIn,
    get active() { return Boolean(token); },
    refresh,
    restore() {
      const saved = tokenStorage();
      if (saved) void signIn(() => saved);
    }
  };
}

function buyerPortal() {
  const signedIn = portal('buyer', async api => {
    const identity = await api('/orgs/me');
    const [balance, calls, orders] = await Promise.all([
      api('/balance').catch(error => {
        if (identity.kind === 'agent' && error.status === 403) return null;
        throw error;
      }),
      api('/calls').catch(error => {
        if (error.status === 403) return [];
        throw error;
      }),
      api('/orders').catch(error => {
        if (error.status === 403) return [];
        throw error;
      })
    ]);
    const management = identity.kind === 'human'
      ? await Promise.all(['/orgs/agents', '/secrets', '/tools'].map(path => api(path)))
      : null;
    return {identity, balance, calls, orders, management};
  }, render);

  const api = signedIn.api;
  const issued = byId('issued-token');
  const hideIssued = () => {
    issued.value = '';
    byId('issued').hidden = true;
  };
  function showIssued(info) {
    issued.value = info.token;
    byId('issued').hidden = false;
    issued.focus();
    issued.select();
  }
  function showBalance(balance) {
    for (const item of document.querySelectorAll('[data-balance]')) {
      item.textContent = dollars(balance?.[item.dataset.balance]);
    }
  }
  function render({identity, balance, calls, orders, management}) {
    byId('session-label').textContent = identity.org_id + ' · ' +
      (management ? 'Buyer account' : 'Scoped agent session');
    showBalance(balance);
    byId('balance-scope').hidden = balance !== null;
    document.querySelectorAll('[data-human]').forEach(node => { node.hidden = !management; });
    table(byId('calls'), ['Time', 'Endpoint / call', 'State', 'Charged'], calls.slice(0, 20).map(call => [
      date(call.created_at), el('code', call.endpoint_id + ' · ' + call.call_id), words(call.state),
      dollars(call.charged_micro)
    ]), 'No calls yet.');
    table(byId('orders'), ['Time', 'Order', 'State', 'Order price'],
      orders.sort((a, b) => b.created_at - a.created_at).slice(0, 20).map(order => [
        date(order.created_at), el('code', order.order_id), words(order.state), dollars(order.price_micro)
      ]), 'No orders visible to this token.');
    if (!management) return;
    const [agents, secrets, bindings] = management;
    cards(byId('agents'), agents, agent => {
      const card = el('article');
      card.append(el('h3', agent.token_id), el('p', agent.allowed_tools.join(', ')),
        el('p', 'Daily ' + (agent.daily_cap_micro == null ? 'uncapped' : dollars(agent.daily_cap_micro)) +
          ' · Per order ' + (agent.per_order_cap_micro == null ? 'uncapped' : dollars(agent.per_order_cap_micro)), 'muted'));
      if (agent.revoked_at) {
        card.append(el('p', 'Revoked ' + date(agent.revoked_at), 'muted'));
      } else {
        const actions = el('div', null, 'actions');
        const path = '/orgs/agents/' + segment(agent.token_id);
        actions.append(button('Rotate', async () => {
          if (!confirm('Replace this agent token? The current token will stop working.')) return;
          showIssued(await api(path + '/rotate', {method: 'POST'}));
          status('Agent token rotated.');
        }), button('Revoke', async () => {
          if (!confirm('Revoke this agent token?')) return;
          await api(path, {method: 'DELETE'});
          hideIssued();
          status('Agent token revoked.');
          await signedIn.refresh();
        }, 'danger'));
        card.append(actions);
      }
      return card;
    }, 'No agent tokens yet.');
    const secretSelect = byId('binding').elements.secret;
    const chosen = secretSelect.value;
    secretSelect.replaceChildren(new Option('Select a secret', ''), ...secrets.map(secret =>
      new Option(secret.name, secret.secret_id)));
    secretSelect.value = secrets.some(secret => secret.secret_id === chosen) ? chosen : '';
    table(byId('secrets'), ['Secret', 'Type', 'Action'], secrets.map(secret => [
      secret.name, words(secret.kind),
      button('Delete', async () => {
        if (!confirm('Delete this secret and its endpoint bindings?')) return;
        await api('/secrets/' + segment(secret.secret_id), {method: 'DELETE'});
        status('Secret deleted.');
        await signedIn.refresh();
      }, 'danger')
    ]), 'No saved secrets.');
    const names = new Map(secrets.map(secret => [secret.secret_id, secret.name]));
    table(byId('bindings'), ['Endpoint', 'Secret', 'Action'], bindings.map(binding => [
      el('code', binding.endpoint_id + (binding.target_endpoint_id ? ' → ' + binding.target_endpoint_id : '')),
      names.get(binding.secret_id),
      button('Remove', async () => {
        if (!confirm('Remove this endpoint binding?')) return;
        await api('/tools/' + segment(binding.tool_id), {method: 'DELETE'});
        status('Binding removed.');
        await signedIn.refresh();
      })
    ]), 'No bound endpoints.');
  }

  for (const [id, path] of [['login', '/login'], ['register', '/orgs']]) {
    const form = byId(id);
    submit(form, async fields => {
      await signedIn.signIn(async () => {
        const auth = await api(path, {method: 'POST', body: Object.fromEntries(fields), credential: ''});
        form.reset();
        return auth.token;
      });
    });
  }

  const topup = byId('topup');
  const checkout = byId('checkout');
  const fundingStatus = byId('funding-status');
  window.addEventListener('focus', () => {
    if (signedIn.active && !checkout.hidden) void api('/balance').then(showBalance).catch(() => {});
  });
  // Open a same-origin blank tab before awaiting the request, so browser popup rules allow checkout.
  submit(topup, async fields => {
    const amount = micro(fields.get('amount'));
    checkout.hidden = true;
    checkout.removeAttribute('href');
    const tab = window.open('about:blank', '_blank');
    if (tab) tab.opener = null;
    try {
      const result = await api('/topup', {method: 'POST', body: {amount_micro: amount}});
      const url = new URL(result.checkout_url);
      if (url.protocol !== 'https:' || url.username || url.password) {
        throw new Error('Toorus returned an invalid Stripe Checkout address.');
      }
      checkout.href = url.href;
      checkout.hidden = false;
      if (tab && !tab.closed) tab.location.replace(url.href);
      const test = result.session_id?.startsWith('cs_test_') ? 'Stripe test mode. ' : '';
      status(test + 'Finish Checkout, then refresh the wallet to check the credit.', false, fundingStatus);
    } catch (error) {
      if (tab && !tab.closed) tab.close();
      if (error.code === 'stripe_unconfigured') {
        throw new Error('Stripe funding is unconfigured on this server. No payment was taken.');
      }
      throw error;
    }
  }, fundingStatus);
  for (const preset of topup.querySelectorAll('[data-amount]')) {
    preset.addEventListener('click', () => {
      topup.elements.amount.value = preset.dataset.amount;
      topup.requestSubmit();
    });
  }

  submit(byId('mint'), async fields => {
    const scopes = splitList(fields.get('tools'));
    if (!scopes.length) throw new Error('Enter at least one allowed tool ID.');
    if (scopes.includes('*') && !confirm('Allow this agent to access every tool?')) {
      status('Mint cancelled.');
      return;
    }
    showIssued(await api('/orgs/agents', {method: 'POST', body: {
      allowed_tools: scopes,
      daily_cap_micro: fields.get('daily') ? micro(fields.get('daily')) : null,
      per_order_cap_micro: fields.get('per_order') ? micro(fields.get('per_order')) : null
    }}));
    byId('mint').reset();
    status('Agent token issued.');
    await signedIn.refresh();
  });
  byId('copy-issued').addEventListener('click', () => void copy(issued.value, issued));
  byId('hide-issued').addEventListener('click', hideIssued);
  submit(byId('secret'), async fields => {
    await api('/secrets', {method: 'POST', body: Object.fromEntries(fields)});
    byId('secret').reset();
    status('Secret saved.');
    await signedIn.refresh();
  });
  submit(byId('binding'), async fields => {
    await api('/tools', {method: 'POST', body: {
      endpoint_id: fields.get('endpoint').trim(),
      secret_id: fields.get('secret'),
      target_endpoint_id: fields.get('target').trim() || null
    }});
    byId('binding').reset();
    status('Endpoint bound.');
    await signedIn.refresh();
  });
  const mcp = location.origin + '/mcp/';
  const cli = "TOORUS_URL='" + location.origin.replaceAll("'", "'\\''") +
    `' toorus login --token "$TOORUS_TOKEN"`;
  byId('mcp-url').textContent = mcp;
  byId('cli-command').textContent = cli;
  byId('copy-mcp').addEventListener('click', () => void copy(mcp));
  byId('copy-cli').addEventListener('click', () => void copy(cli));
  signedIn.restore();
}

if (document.body.dataset.portal === 'pay') buyerPortal();
