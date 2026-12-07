import {byId, button, cards, copy, date, dollars, el, inspect, micro, object, segment, splitList, status, submit, table, words} from './pay.js';

const storageKey = 'toorus.console.token';
const catalogPageSize = 20;
const sourceLabels = {labs: 'Bundled labs', stations: 'NOAA stations', ror: 'ROR facilities'};
const pending = new Map();
const selectedFacilities = new Map();
let token = '';
let catalogPage;
let catalogSearch = 0;
let endpoint;
let endpointSelection = 0;
let currentCall;
let staged;
let facilitySearch;

function session(value) {
  try {
    if (value === undefined) return sessionStorage.getItem(storageKey) || '';
    if (value) sessionStorage.setItem(storageKey, value);
    else sessionStorage.removeItem(storageKey);
  } catch {
    // The account can still be used in memory when storage is restricted.
  }
  return '';
}

async function request(path, {method = 'GET', body, headers = {}, mutation = false, credential = token} = {}) {
  const options = {...headers};
  if (credential) options.Authorization = 'Bearer ' + credential;
  const serialized = body === undefined ? undefined : JSON.stringify(body);
  if (serialized !== undefined) options['Content-Type'] = 'application/json';
  let intent;
  if (mutation) {
    const bytes = new TextEncoder().encode(JSON.stringify([method, path, headers, serialized]));
    const hash = await crypto.subtle.digest('SHA-256', bytes);
    intent = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
    if (!pending.has(intent)) pending.set(intent, crypto.randomUUID());
    options['Idempotency-Key'] = pending.get(intent);
  }
  let response, raw, data;
  try {
    response = await fetch(path, {
      method, headers: options, body: serialized, credentials: 'omit',
      cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(45000)
    });
    raw = await response.text();
  } catch {
    throw new Error('Connection interrupted. Retry the same action to recover its result.');
  }
  try { data = JSON.parse(raw); } catch { throw new Error('Toorus returned HTTP ' + response.status + ' without JSON.'); }
  const approval = response.status === 202 && data?.error === 'safety_require_approval';
  const unresolved = response.status === 409
    && ['call_running', 'call_reconciliation', 'reconciliation_required'].includes(data?.error);
  if (intent && !approval && !unresolved && response.status < 500) pending.delete(intent);
  if (response.status === 401 && token && credential === token) {
    session('');
    location.reload();
  }
  if (!response.ok || approval) {
    let message = data?.error ? words(data.error) + '.' : 'Toorus returned HTTP ' + response.status + '.';
    if (approval) message = 'Operator approval required. Review ID ' + data.review_id + '. Retry this request after approval.';
    if (data?.field) message += ' Field: ' + data.field + '.';
    if (data?.required_micro != null) message += ' Required: ' + dollars(data.required_micro) + '.';
    if (data?.call_id) message += ' Call: ' + data.call_id + '.';
    const error = new Error(message);
    error.code = data?.error;
    error.httpStatus = response.status;
    error.callId = response.headers.get('X-Toorus-Call-Id') ?? data?.call_id;
    throw error;
  }
  return {data, raw, response};
}

const get = async path => (await request(path)).data;
const post = (path, body, headers) => request(path, {method: 'POST', body, headers, mutation: true});
const remove = path => request(path, {method: 'DELETE', mutation: true});
const fieldsText = (fields, key) => fields.get(key)?.trim() ?? '';
const pretty = value => JSON.stringify(value, null, 2);

function secureLink(label, value, {newTab = false, sameOrigin = false} = {}) {
  const url = new URL(value);
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
  if (url.username || url.password || !(url.protocol === 'https:' || (local && url.protocol === 'http:'))) {
    throw new Error('Toorus returned an invalid link.');
  }
  const link = el('a', label, 'button');
  link.href = sameOrigin ? location.origin + url.pathname + url.search : url.href;
  link.rel = 'noopener noreferrer';
  if (newTab) link.target = '_blank';
  return link;
}

function clearIssued() {
  byId('issued').hidden = true;
  for (const id of ['agent-token', 'mcp-config', 'cli-setup']) byId(id).value = '';
}

function setupConfig() {
  const authorization = 'Bearer ' + byId('agent-token').value;
  const server = {url: location.origin + '/mcp/', headers: {Authorization: authorization}};
  const client = byId('mcp-client').value;
  const codex = client === 'codex';
  byId('mcp-label').textContent = {
    claude: 'Claude Code MCP config (.mcp.json)',
    cursor: 'Cursor MCP config (.cursor/mcp.json)',
    codex: 'Codex MCP config (~/.codex/config.toml)'
  }[client];
  byId('mcp-config').value = codex
    ? '[mcp_servers.toorus]\nurl = ' + JSON.stringify(server.url)
      + '\nhttp_headers = { Authorization = ' + JSON.stringify(authorization) + ' }'
    : pretty({mcpServers: {toorus: client === 'claude' ? {type: 'http', ...server} : server}});
}

async function refreshAgents() {
  table(byId('agent-list'), ['Token ID', 'Scope', 'Daily / per order', 'Action'],
    (await get('/orgs/agents')).map(agent => [
      el('code', agent.token_id), agent.allowed_tools.join(', '),
      [agent.daily_cap_micro, agent.per_order_cap_micro].map(cap => cap == null ? 'Unlimited' : dollars(cap)).join(' / '),
      agent.revoked_at ? 'Revoked' : button('Revoke', async () => {
        await remove('/orgs/agents/' + segment(agent.token_id));
        clearIssued();
        await refreshAgents();
        status('Agent token revoked.');
      }, 'danger')
    ]), 'No agent tokens yet.');
}

submit(byId('mint'), async fields => {
  const allowed = [...new Set(splitList(fields.get('tools')))];
  if (!allowed.length) throw new Error('Enter at least one endpoint or operation ID.');
  const cap = name => fields.get(name) === '' ? null : micro(fields.get(name));
  const {data} = await post('/orgs/agents', {
    allowed_tools: allowed, daily_cap_micro: cap('daily'), per_order_cap_micro: cap('per_order')
  });
  byId('agent-token').value = data.token;
  const shell = value => "'" + value.replaceAll("'", "'\\''") + "'";
  byId('cli-setup').value = [
    'curl -fsSL ' + shell(location.origin + '/install.sh') + ' | sh -s -- --url ' + shell(location.origin),
    'toorus config set-url ' + shell(location.origin),
    'toorus login --token ' + shell(data.token)
  ].join('\n');
  setupConfig();
  byId('issued').hidden = false;
  byId('mint').reset();
  await refreshAgents();
  status('Agent token created.');
});

byId('mcp-client').addEventListener('change', setupConfig);
byId('hide-issued').addEventListener('click', clearIssued);
for (const [control, input] of [['copy-token', 'agent-token'], ['copy-mcp', 'mcp-config'], ['copy-cli', 'cli-setup']]) {
  byId(control).addEventListener('click', () => copy(byId(input).value, byId(input)));
}

async function refreshWallet() {
  const wallet = await get('/wallet');
  for (const cell of byId('balance').querySelectorAll('[data-balance]')) {
    cell.textContent = dollars(wallet[cell.dataset.balance]);
  }
  table(byId('ledger'), ['Time', 'Entry', 'Amount', 'Reference'], wallet.entries.map(entry => [
    date(entry.created_at), words(entry.kind), dollars(entry.amount_micro), el('code', entry.ref)
  ]), 'No wallet entries yet.');
  return wallet;
}

submit(byId('topup'), async fields => {
  const checkout = byId('checkout');
  checkout.hidden = true;
  checkout.removeAttribute('href');
  const {data} = await post('/topup', {amount_micro: micro(fields.get('amount')), return_to: '/console'});
  checkout.href = secureLink('Checkout', data.checkout_url).href;
  checkout.hidden = false;
  status('Checkout is ready. Use the Stripe link to finish funding.', false, byId('funding-status'));
  location.assign(checkout.href);
}, byId('funding-status'));

async function refreshVault() {
  const [secrets, bindings] = await Promise.all([get('/secrets'), get('/tools')]);
  const select = byId('binding').elements.secret;
  const previous = select.value;
  select.replaceChildren(new Option('Choose a saved key', ''), ...secrets.map(key => new Option(key.name, key.secret_id)));
  if (secrets.some(key => key.secret_id === previous)) select.value = previous;
  table(byId('secrets'), ['Name', 'Type', 'Action'], secrets.map(key => [
    key.name, words(key.kind), button('Delete key', async () => {
      await remove('/secrets/' + segment(key.secret_id));
      await refreshVault();
      status('Provider key deleted.');
    }, 'danger')
  ]), 'No provider keys saved.');
  table(byId('bindings'), ['Bound endpoint', 'Key', 'Action'], bindings.map(binding => [
    el('code', binding.endpoint_id), secrets.find(key => key.secret_id === binding.secret_id)?.name,
    button('Unbind', async () => {
      await remove('/tools/' + segment(binding.tool_id));
      await refreshVault();
      status('Endpoint unbound.');
    })
  ]), 'No endpoints bound.');
}

const secretForm = byId('secret');
function secretKindChanged() {
  const isFile = secretForm.elements.kind.value === 'secret_file';
  for (const [name, visible] of [['key', !isFile], ['file', isFile]]) {
    const control = secretForm.elements[name];
    control.disabled = !visible;
    control.required = visible;
    control.parentElement.hidden = !visible;
    if (!visible) control.value = '';
  }
}
secretForm.elements.kind.addEventListener('change', secretKindChanged);
submit(secretForm, async fields => {
  await post('/secrets', {
    name: fieldsText(fields, 'name'), kind: fields.get('kind'), value: fields.get('key') ?? fields.get('file')
  });
  secretForm.reset();
  secretKindChanged();
  await refreshVault();
  status('Provider key saved.');
});
submit(byId('binding'), async fields => {
  await post('/tools', {endpoint_id: fieldsText(fields, 'endpoint'), secret_id: fields.get('secret')});
  byId('binding').reset();
  await refreshVault();
  status('Endpoint bound. Search the catalog again to see its BYOK badge.');
});

function badge(entry) {
  const mode = entry.kind === 'routed' ? 'routed' : entry.mode;
  const label = {free: 'Live Free', metered: 'Live Metered', byok: 'BYOK', quote: 'Lab RFQ', routed: 'Routed'}[mode];
  const tag = el('span', label || words(mode), 'console-badge');
  tag.dataset.mode = mode;
  return tag;
}

async function searchCatalog(query, offset = 0) {
  const search = ++catalogSearch;
  const params = new URLSearchParams({query, offset, limit: catalogPageSize});
  const {options, total_matches: total, next_offset: next} = await get('/catalog/search?' + params);
  if (search !== catalogSearch) return;
  catalogPage = {query, offset, next};
  byId('catalog-prev').disabled = offset === 0;
  byId('catalog-next').disabled = next == null;
  cards(byId('catalog-results'), options, entry => {
    const row = el('article', button(entry.id, () => selectEndpoint(entry.id)), 'console-result');
    row.append(badge(entry), el('p', [entry.provider, entry.capability].join(' · '), 'muted'));
    return row;
  }, 'No matching endpoints.');
  byId('catalog-results').scrollTop = 0;
  status(total ? `${offset + 1}–${offset + options.length} of ${total} endpoints` : '0 endpoints', false, byId('catalog-summary'));
}

submit(byId('catalog'), fields => searchCatalog(fieldsText(fields, 'query')), byId('catalog-summary'));
for (const [id, next] of [['catalog-prev', false], ['catalog-next', true]]) {
  byId(id).addEventListener('click', async () => {
    byId('catalog-prev').disabled = byId('catalog-next').disabled = true;
    try {
      await searchCatalog(catalogPage.query, next ? catalogPage.next : catalogPage.offset - catalogPageSize);
    } catch (error) {
      status(error.message, true, byId('catalog-summary'));
    } finally {
      byId('catalog-prev').disabled = catalogPage.offset === 0;
      byId('catalog-next').disabled = catalogPage.next == null;
    }
  });
}

async function selectEndpoint(id) {
  const selection = ++endpointSelection;
  const entry = await get('/catalog/' + segment(id));
  if (selection !== endpointSelection) return;
  endpoint = entry;
  byId('runner-title').textContent = entry.id;
  byId('runner-title').focus();
  const price = entry.kind === 'routed' ? 'Price depends on selected route'
    : entry.mode === 'quote' ? 'Supplier quote required'
    : entry.mode === 'byok' ? 'Provider billing applies'
    : dollars(entry.price_micro) + (entry.price_unit ? ' / ' + entry.price_unit : ' listed price');
  byId('endpoint-summary').replaceChildren(badge(entry), ' ' + price, el('p', entry.description));
  byId('input-schema').textContent = pretty(entry.input_schema);
  const schema = entry.input_schema;
  const defaults = Object.fromEntries(Object.entries(schema.properties ?? {})
    .filter(([key, field]) => Object.hasOwn(field, 'default') || schema.required?.includes(key))
    .map(([key, field]) => [key, field.default ?? field.examples?.[0] ?? null]));
  byId('run').elements.params.value = pretty(schema.examples?.[0] ?? defaults);
  byId('run').elements.cap.value = '0';
  byId('run').hidden = entry.mode === 'quote';
  byId('endpoint-rfq').hidden = entry.mode !== 'quote';
  byId('endpoint-details').hidden = false;
}

byId('endpoint-rfq').addEventListener('click', () => {
  const field = byId('rfq').elements.capability;
  if (!field.value) field.value = endpoint.capability;
});

function renderReceipt(run, record, raw) {
  if (run !== currentCall) return;
  const rows = [
    ['Call ID', record.call_id], ['State', words(record.state)], ['Served by', record.served_by],
    ['Latency', record.latency_ms == null ? null : record.latency_ms + ' ms'],
    ['Charge', dollars(record.charged_micro)], ['SHA-256', record.artifact_sha256]
  ];
  byId('call-receipt').replaceChildren(...rows.map(([label, value]) => {
    const field = el('div', el('dt', label));
    field.append(el('dd', value ?? '—'));
    return field;
  }));
  byId('response-json').textContent = raw ?? pretty(record.result ?? {
    state: record.state, provider_ref: record.provider_ref
  });
  byId('call-result').hidden = false;
  byId('review').hidden = record.state !== 'completed';
}

async function finishCall(run, reply) {
  if (run !== currentCall) return;
  const path = '/calls/' + segment(run.id);
  const record = await get(path);
  const raw = record.state !== 'completed' ? undefined
    : reply?.response.status === 200 ? reply.raw
    : (await request(path + '/result')).raw;
  if (run !== currentCall) return;
  renderReceipt(run, record, raw);
  status('Call ' + words(record.state) + '.', !['completed', 'pending', 'polling'].includes(record.state), byId('run-status'));
  const updates = await Promise.allSettled([refreshWallet(), refreshCalls()]);
  if (updates.some(update => update.status === 'rejected')) {
    status('Could not refresh wallet or call history. Use Refresh account to retry.', true);
  }
}

async function poll(run, reply) {
  await finishCall(run, reply);
  if (run !== currentCall) return;
  const descriptor = JSON.parse(reply?.response.headers.get('X-Toorus-Async') || '{}');
  const interval = Math.max(3, Number(descriptor.interval) || 0) * 1000;
  const deadline = Date.now() + 90000;
  status('Job pending. Checking for results…', false, byId('run-status'));
  while (run === currentCall && Date.now() + interval <= deadline) {
    await new Promise(resolve => setTimeout(resolve, interval));
    if (run !== currentCall) return;
    let result;
    try {
      result = await request('/calls/' + segment(run.id) + '/poll', {method: 'POST'});
    } catch (error) {
      if (error.code === 'poll_retry' || !error.httpStatus) continue;
      await finishCall(run);
      throw error;
    }
    if (result.response.status === 202) continue;
    await finishCall(run, result);
    return;
  }
  if (run === currentCall) status('Job still pending. Open it in Recent calls to resume polling.', false, byId('run-status'));
}

function pollInBackground(run, reply) {
  void poll(run, reply).catch(error => {
    if (run === currentCall) status(error.message, true, byId('run-status'));
  });
}

submit(byId('run'), async fields => {
  const body = object(fields.get('params'), 'Request body');
  const cap = micro(fields.get('cap'));
  const run = {id: null};
  currentCall = run;
  byId('call-result').hidden = true;
  let reply;
  try {
    reply = await post('/call/' + segment(endpoint.id), body, {'X-Toorus-Route-Max-Cost': String(cap)});
  } catch (error) {
    if (error.callId && run === currentCall) {
      run.id = error.callId;
      await finishCall(run);
    }
    throw error;
  }
  run.id = reply.response.headers.get('X-Toorus-Call-Id') ?? reply.data?.call_id;
  if (!run.id) throw new Error('The server did not return a call receipt.');
  if (reply.response.status === 202) pollInBackground(run, reply);
  else await finishCall(run, reply);
}, byId('run-status'));

async function refreshCalls() {
  table(byId('calls'), ['Endpoint', 'State', 'Charge', 'Call'], (await get('/calls')).slice(0, 20).map(call => [
    el('code', call.endpoint_id), words(call.state), dollars(call.charged_micro),
    button(['pending', 'polling'].includes(call.state) ? 'Resume polling' : 'View receipt', async () => {
      const run = {id: call.call_id};
      currentCall = run;
      byId('call-result').hidden = true;
      byId('run-status').scrollIntoView({block: 'nearest'});
      const response = await get('/calls/' + segment(run.id));
      if (run !== currentCall) return;
      if (['pending', 'polling'].includes(response.state)) pollInBackground(run);
      else await finishCall(run);
    })
  ]), 'No calls yet.');
}

submit(byId('review'), async fields => {
  await post('/calls/' + segment(currentCall.id) + '/review', {
    usefulness: fields.get('usefulness') === 'yes', reason: fields.get('reason')
  });
  byId('review').reset();
  status('Review saved.');
});

function syncRfqDraft() {
  byId('staged-rfq').replaceChildren();
  staged = null;
  const selected = [...selectedFacilities.values()];
  const list = el('ul', null, 'console-selection');
  for (const row of selected) {
    const item = el('li', row.name);
    item.append(button('Remove', () => {
      selectedFacilities.delete(row.id);
      syncRfqDraft();
    }));
    list.append(item);
  }
  byId('facility-selection').replaceChildren(...(selected.length ? [list] : []));
  byId('stage-rfq').disabled = !selected.length;
  byId('send-rfq').disabled = Boolean(selected.length);
}

function renderFacilityPage(source, page, offset, search) {
  const section = el('section');
  const title = el('h3', sourceLabels[source]);
  const provenance = page.execution_mode === 'live_api' ? 'Live API' : page.live_fallback ? 'Snapshot fallback' : 'Bundled snapshot';
  section.append(title, el('p', page.total_matches + ' matches · ' + provenance, 'muted'));
  if (!page.results.length) section.append(el('p', 'No matches in this source.', 'muted'));
  for (const row of page.results) {
    const item = el('article', el('strong', row.name), 'console-result');
    if (row.access === 'archive_only') {
      item.append(el('span', 'Archive only', 'console-badge'));
    } else {
      item.append(button('Select facility', () => {
        if (selectedFacilities.has(row.id)) return;
        if (selectedFacilities.size >= 100) throw new Error('Select up to 100 facilities.');
        selectedFacilities.set(row.id, {...row, liveRor: page.execution_mode === 'live_api'});
        syncRfqDraft();
        status(row.name + ' added to the RFQ draft.', false, byId('facility-status'));
      }));
    }
    item.append(el('p', [row.country, row.id].filter(Boolean).join(' · '), 'muted'), inspect('Directory record', row));
    section.append(item);
  }
  const go = next => async () => {
    const replacement = await facilityPages(search, [source], next);
    if (search !== facilitySearch) return;
    section.replaceWith(renderFacilityPage(source, replacement[source], next, search));
  };
  const controls = el('div', null, 'actions console-controls');
  if (offset) controls.append(button('Previous ' + sourceLabels[source] + ' page', go(Math.max(0, offset - 8))));
  if (page.next_offset != null) controls.append(button('Next ' + sourceLabels[source] + ' page', go(page.next_offset)));
  section.append(controls);
  return section;
}

async function facilityPages(search, sources, offset) {
  const {data} = await post('/call/toorus.facilities.search', {
    query: search.query, sources, offset, limit: 8, ror_mode: search.rorMode
  }, {'X-Toorus-Route-Max-Cost': '0'});
  return data.sources;
}

submit(byId('facility-search'), async fields => {
  const search = {
    query: fieldsText(fields, 'query'),
    rorMode: fields.get('snapshot') ? 'snapshot' : 'live_api'
  };
  const sources = fields.get('source') ? [fields.get('source')] : Object.keys(sourceLabels);
  const pages = await facilityPages(search, sources, 0);
  facilitySearch = search;
  byId('facilities').replaceChildren(...sources.map(source => renderFacilityPage(source, pages[source], 0, search)));
  status('Facility search complete.', false, byId('facility-status'));
  await refreshCalls();
}, byId('facility-status'));

const rfqForm = byId('rfq');
function rfqRequest(fields) {
  const request = {};
  for (const key of ['capability', 'description', 'sample', 'deliverables', 'timeline']) {
    const value = fieldsText(fields, key);
    if (value) request[key] = value;
  }
  if (!request.capability || !request.description) throw new Error('Enter a capability and measurement description.');
  return request;
}

rfqForm.addEventListener('input', event => {
  if (staged && ['capability', 'description', 'sample', 'deliverables', 'timeline'].includes(event.target.name)) syncRfqDraft();
});
rfqForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (rfqForm.getAttribute('aria-busy') === 'true') return;
  const output = byId('rfq-status');
  const fields = new FormData(rfqForm);
  const stage = event.submitter?.value === 'stage';
  rfqForm.setAttribute('aria-busy', 'true');
  byId('stage-rfq').disabled = byId('send-rfq').disabled = true;
  status(stage ? 'Staging request…' : 'Sending RFQ…', false, output);
  try {
    const request = rfqRequest(fields);
    if (stage) {
      const facilityIds = [...selectedFacilities.keys()];
      const liveRor = [...selectedFacilities.values()].some(row => row.liveRor);
      if (!facilityIds.length) throw new Error('Select one or more facilities first.');
      const {data} = await post('/call/toorus.facilities.rfq', {
        facility_ids: facilityIds, request, ror_mode: liveRor ? 'live_api' : 'snapshot'
      }, {'X-Toorus-Route-Max-Cost': '0'});
      if (pretty(facilityIds) !== pretty([...selectedFacilities.keys()]) ||
          pretty(request) !== pretty(rfqRequest(new FormData(rfqForm)))) {
        throw new Error('The draft changed while staging. Stage the current draft again.');
      }
      staged = data;
      byId('staged-rfq').replaceChildren(inspect('Staged request receipt', data));
      status('Request staged. Enter the supplier IDs or lab email, then select Send RFQ.', false, output);
      await refreshCalls();
    } else {
      const suppliers = [...new Set(splitList(fields.get('suppliers')))];
      const email = fieldsText(fields, 'lab_email');
      if (!suppliers.length && !email) throw new Error('Enter a supplier ID or lab email.');
      if (email && suppliers.length > 1) throw new Error('Use one supplier ID when specifying a lab email.');
      if (selectedFacilities.size && !staged) throw new Error('Stage the selected facilities before sending.');
      const body = staged ? {staged_call_id: staged.call_id} : {request};
      if (suppliers.length) body.supplier_id = suppliers.length === 1 ? suppliers[0] : suppliers;
      if (email) body.lab_email = email;
      const {data} = await post('/rfqs', body);
      const ids = (data.rfqs ?? [data]).map(row => row.rfq_id);
      rfqForm.reset();
      selectedFacilities.clear();
      syncRfqDraft();
      status(ids.length === 1 ? 'RFQ recorded. Check its delivery status below.' : ids.length + ' RFQs recorded. Check their delivery status below.', false, output);
      await refreshFulfillment(ids);
    }
  } catch (error) {
    status(error.message, true, output);
  } finally {
    rfqForm.removeAttribute('aria-busy');
    byId('stage-rfq').disabled = !selectedFacilities.size;
    byId('send-rfq').disabled = Boolean(selectedFacilities.size && !staged);
  }
});

function recordDetails(summary, load, open = false) {
  const details = el('details');
  const body = el('div');
  details.append(el('summary', summary), body);
  details.addEventListener('toggle', async () => {
    if (!details.open || body.dataset.loading) return;
    body.dataset.loading = 'true';
    body.replaceChildren(el('p', 'Loading…', 'muted'));
    try {
      body.replaceChildren(...await load());
    } catch (error) {
      status(error.message, true, body);
    } finally {
      delete body.dataset.loading;
    }
  });
  details.open = open;
  return details;
}

function rfqOutbox(outbox) {
  if (!outbox) return el('p', 'No supplier email is in the outbox for this RFQ.', 'muted');
  const output = el('div', el('p', 'Email delivery · ' + words(outbox.delivery_status), 'muted'), 'receipt');
  const url = new URL(outbox.magic_link);
  const expiry = Number(url.searchParams.get('token')?.split('.')[1]);
  if (expiry > Date.now() / 1000) {
    output.append(el('p', 'Private supplier access expires ' + date(expiry) + '.', 'muted'));
    const link = secureLink('Open Supplier Magic Link ↗', url.href, {newTab: true});
    const input = el('input');
    input.readOnly = true;
    input.value = link.href;
    input.setAttribute('aria-label', 'Supplier Magic Link');
    const actions = el('div', link, 'actions');
    actions.append(button('Copy Supplier Magic Link', () => copy(link.href, input)));
    output.append(input, actions);
  } else {
    output.append(el('p', 'The Supplier Magic Link has expired.', 'muted'));
  }
  return output;
}

async function loadRfq(rfq, booked) {
  const detail = await get('/rfqs/' + segment(rfq.rfq_id));
  const nodes = [el('p', 'Specification SHA-256 ' + detail.request_hash, 'muted'), inspect('Request details', detail.request), rfqOutbox(detail.outbox)];
  if (!detail.quotes.length) nodes.push(el('p', 'Awaiting a supplier quote.', 'muted'));
  for (const quote of detail.quotes) {
    const item = el('article', el('h3', dollars(quote.price_micro) + ' · ' + words(quote.sample_policy)));
    const expired = quote.expires_at <= Date.now() / 1000;
    item.append(el('p', (expired ? 'Expired ' : 'Expires ') + date(quote.expires_at), 'muted'), inspect('Quote and deliverables', quote));
    if (booked) item.append(el('p', 'An order has been placed for this request.', 'muted'));
    else if (!expired) item.append(button('Book for ' + dollars(quote.price_micro), async () => {
      await post('/quotes/' + segment(quote.quote_id) + '/accept', {max_total_micro: quote.price_micro});
      await Promise.all([refreshWallet(), refreshFulfillment([detail.rfq_id])]);
      status('Order booked.');
    }, 'primary'));
    nodes.push(item);
  }
  return nodes;
}

async function loadOrder(order) {
  const path = '/orders/' + segment(order.order_id);
  const detail = await get(path);
  const nodes = [inspect('Order terms and custody history', detail)];
  if (detail.artifact_sha256) {
    const {artifact} = await get(path + '/result');
    nodes.push(
      el('p', 'SHA-256 ' + artifact.sha256, 'muted'),
      secureLink('Download ' + artifact.filename, artifact.url, {sameOrigin: true}),
      el('p', 'Download link expires after 5 minutes. Reopen this order to generate a fresh link.', 'muted')
    );
  } else {
    nodes.push(el('p', 'Awaiting uploaded evidence.', 'muted'));
  }
  return nodes;
}

async function refreshFulfillment(openIds = []) {
  const [rfqs, orders] = await Promise.all([get('/rfqs'), get('/orders')]);
  const orderedRfqs = new Set(orders.map(order => order.rfq_id));
  const orderedGroups = new Set(rfqs.filter(rfq => orderedRfqs.has(rfq.rfq_id)).map(rfq => rfq.request_id));
  cards(byId('rfqs'), rfqs.reverse(), rfq => {
    const target = rfq.request.lab_email || rfq.supplier_id;
    const label = [rfq.request.capability || rfq.rfq_id, target].filter(Boolean).join(' · ');
    return recordDetails(label, () => loadRfq(rfq, orderedGroups.has(rfq.request_id)), openIds.includes(rfq.rfq_id));
  }, 'No RFQs yet.');
  cards(byId('orders'), orders.reverse(), order => recordDetails(
    words(order.state) + ' · ' + order.order_id, () => loadOrder(order)
  ), 'No orders yet.');
}

async function refreshAccount() {
  const results = await Promise.allSettled([
    refreshWallet(), refreshAgents(), refreshVault(), refreshCalls(), refreshFulfillment()
  ]);
  const wallet = results[0];
  if (wallet.status === 'fulfilled') {
    byId('session-label').textContent = byId('session-label').textContent.split(' · ')[0] +
      (wallet.value.mode === 'test' ? ' · Test mode' : ' · Live billing');
  }
  const failure = results.find(result => result.status === 'rejected');
  if (failure) throw failure.reason;
}

async function openSession(value) {
  let identity;
  try {
    ({data: identity} = await request('/orgs/me', {credential: value}));
  } catch (error) {
    if (error.httpStatus === 401) session('');
    throw error;
  }
  if (identity.kind !== 'human') {
    session('');
    throw new Error('Sign in with your organization email and password.');
  }
  token = value;
  session(value);
  byId('session-label').textContent = identity.org_id;
  pending.clear();
  byId('sign-in').hidden = true;
  byId('workspace').hidden = false;
  status('');
  const results = await Promise.allSettled([refreshAccount(), searchCatalog('')]);
  const failure = results.find(result => result.status === 'rejected');
  if (failure) throw failure.reason;
}

let signingIn = false;
for (const [id, path] of [['login', '/login'], ['register', '/orgs']]) {
  submit(byId(id), async fields => {
    if (signingIn) return;
    signingIn = true;
    try {
      const body = {email: fieldsText(fields, 'email'), password: fields.get('password')};
      if (id === 'register') body.name = fieldsText(fields, 'name');
      const {data} = await post(path, body);
      byId(id).reset();
      await openSession(data.token);
    } finally {
      signingIn = false;
    }
  });
}

byId('refresh').addEventListener('click', async () => {
  const control = byId('refresh');
  control.disabled = true;
  try { await refreshAccount(); status('Account updated.'); }
  catch (error) { status(error.message, true); }
  finally { control.disabled = false; }
});
byId('disconnect').addEventListener('click', () => {
  clearIssued();
  session('');
  location.reload();
});

const saved = session();
if (saved) {
  signingIn = true;
  openSession(saved).catch(error => status(error.message, true)).finally(() => { signingIn = false; });
}
