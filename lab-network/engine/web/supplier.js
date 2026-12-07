import {button, byId, cards, copy, date, dollars, el, inspect, micro, object, portal,
  segment, status, submit, template, words} from './pay.js';

const root = '/supplier/api/';
const latestOrders = new Map();
const query = new URLSearchParams(location.search);
const scopedRfq = query.get('rfq');
const linkToken = query.get('token');
if (linkToken) history.replaceState(null, '', '/supplier');

const session = portal('supplier', async api => {
  if (scopedRfq) {
    const {orders, ...rfq} = await api('/supplier/rfq/' + segment(scopedRfq));
    return {rfqs: [rfq], orders};
  }
  const [rfqs, orders] = await Promise.all([api(root + 'rfqs'), api(root + 'orders')]);
  return {rfqs, orders};
}, ({rfqs, orders}) => {
  byId('session-label').textContent = scopedRfq ? 'Access to request ' + scopedRfq : 'Supplier session';
  byId('slot-panel').hidden = Boolean(scopedRfq);
  cards(byId('rfqs'), rfqs.filter(rfq => !orders.some(order => order.rfq_id === rfq.rfq_id)),
    rfqCard, 'No open requests.');
  cards(byId('supplier-orders'), orders.sort((a, b) => b.created_at - a.created_at),
    orderCard, 'No orders yet.');
}, {persistToken: !scopedRfq});

const post = (path, body) => session.api(root + path, {method: 'POST', body});

function rfqCard(rfq) {
  const card = el('article');
  const quote = template('quote-template');
  const form = quote.querySelector('form');
  const output = quote.querySelector('[role=status]');
  let expiry;
  const request = inspect('Scientific request', rfq.request);
  if (scopedRfq) {
    request.open = quote.open = true;
    if (rfq.request.deliverables?.format) {
      form.elements.deliverables.value = JSON.stringify(rfq.request.deliverables, null, 2);
    }
  }
  card.append(el('h3', rfq.rfq_id), el('p', el('code', rfq.request_hash)), request, quote);
  submit(form, async fields => {
    const buyer = micro(fields.get('price'));
    const payout = micro(fields.get('payout'));
    if (payout > buyer) throw new Error('Supplier payout must fit within the buyer price.');
    const hours = Number(fields.get('hours'));
    const deliverables = object(fields.get('deliverables'), 'Deliverables');
    if (!deliverables.format || !['csv', 'json'].includes(deliverables.format)) {
      throw new Error('Set the deliverables format to csv or json.');
    }
    const intent = JSON.stringify([buyer, payout, hours, fields.get('policy'), deliverables]);
    if (expiry?.intent !== intent) {
      expiry = {intent, time: Math.floor(Date.now() / 1000 + hours * 3600)};
    }
    const result = await session.api('/supplier/rfq/' + segment(rfq.rfq_id) + '/quote', {method: 'POST', body: {
      request_hash: rfq.request_hash,
      price_micro: buyer,
      payout_micro: payout,
      expires_at: expiry.time,
      sample_policy: fields.get('policy'),
      deliverables
    }});
    expiry = undefined;
    status('Quote ' + result.quote_id + ' is binding until ' + date(result.expires_at) + '.', false, output);
  }, output);
  return card;
}

const nextStates = {
  reserved: ['dispatching'],
  dispatching: ['accepted'],
  sourcing_sample: ['in_transit', 'received'],
  awaiting_sample: ['in_transit'],
  in_transit: ['received'],
  received: ['running']
};
const acceptedStates = {
  digital: 'running',
  stocked: 'sourcing_sample',
  supplier_sourced: 'sourcing_sample',
  buyer_supplied: 'awaiting_sample'
};

function orderCard(order) {
  const card = el('article');
  const id = order.order_id;
  const details = latestOrders.get(id);
  const policy = order.terms?.sample_policy;
  const path = 'orders/' + segment(id);
  const states = order.state === 'accepted' ? [acceptedStates[policy]].filter(Boolean)
    : nextStates[order.state] || [];
  card.append(el('h3', id), el('p', words(order.state) + ' · ' + words(policy) +
    ' · Supplier payout ' + dollars(order.payout_micro), 'muted'));
  if (order.terms) card.append(inspect('Order terms', order.terms));
  if (details?.events) card.append(inspect('Custody history', details.events));
  if (order.artifact_sha256) card.append(el('p', 'SHA-256 ' + order.artifact_sha256));
  if (details?.payout) {
    const payout = details.payout;
    card.append(el('p', 'Paid ' + dollars(payout.paid_micro) + ' · Pending ' + dollars(payout.pending_micro)));
    if (payout.transfer) card.append(el('p', 'Transfer ' + payout.transfer, 'muted'));
  }
  if (states.length) {
    const form = template('custody-template');
    const {state, tracking, lot} = form.elements;
    state.replaceChildren(...states.map(value => new Option(words(value), value)));
    function fieldsForState() {
      for (const [field, required] of [[tracking, 'in_transit'], [lot, 'received']]) {
        const show = state.value === required;
        field.closest('label').hidden = !show;
        field.disabled = !show;
        field.required = show;
      }
    }
    state.addEventListener('change', fieldsForState);
    fieldsForState();
    submit(form, async fields => {
      const details = {};
      if (fields.has('tracking')) details.tracking_number = fields.get('tracking').trim();
      if (fields.has('lot')) details.lot_id = fields.get('lot').trim();
      const result = await post(path + '/state', {state: fields.get('state'), details});
      latestOrders.set(id, result);
      status('Order updated to ' + words(result.state) + '.');
      await session.refresh();
    });
    card.append(form);
  }
  if (order.state === 'running') {
    const form = template('deliver-template');
    submit(form, async fields => {
      const file = fields.get('file');
      if (!file.size || file.size > 32 * 1024 * 1024) throw new Error('Choose a file up to 32 MiB.');
      const data = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.addEventListener('load', () => resolve(reader.result.split(',', 2)[1]));
        reader.addEventListener('error', () => reject(new Error('Could not read the evidence file.')));
        reader.addEventListener('abort', () => reject(new Error('Evidence file read was interrupted.')));
        reader.readAsDataURL(file);
      });
      const result = await post(path + '/deliver', {filename: file.name, data_base64: data});
      latestOrders.set(id, {...result.order, payout: result.payout});
      const receipt = 'Evidence accepted. SHA-256 ' + result.artifact.sha256 +
        '. Payout pending ' + dollars(result.payout.pending_micro) + '.';
      status(receipt);
      await session.refresh();
    });
    card.append(form);
  }
  if (states.length || order.state === 'running') {
    const decline = template('decline-template');
    submit(decline.querySelector('form'), async fields => {
      if (!confirm('Decline this order and release the buyer’s funds where applicable?')) {
        status('Decline cancelled.');
        return;
      }
      await post(path + '/decline', {reason: fields.get('reason').trim()});
      status('Order declined.');
      await session.refresh();
    });
    card.append(decline);
  }
  return card;
}

const clearSlot = byId('clear-slot');
submit(byId('create-slot'), async fields => {
  const closes = Math.floor(new Date(fields.get('deadline')).getTime() / 1000);
  if (!Number.isFinite(closes) || closes <= Date.now() / 1000) {
    throw new Error('Select a bid deadline in the future.');
  }
  const result = await post('slots', {
    reserve_micro: micro(fields.get('reserve')),
    closes_at: closes,
    method: fields.get('method').trim(),
    allow_pooling: fields.has('pooling'),
    sample_policy: fields.get('policy'),
    deliverables: object(fields.get('deliverables'), 'Deliverables')
  });
  byId('create-slot').reset();
  clearSlot.elements.slot.value = result.slot_id;
  const receipt = el('article');
  receipt.append(el('h3', result.slot_id), el('p', 'Closes ' + date(result.closes_at), 'muted'),
    button('Copy slot ID', () => copy(result.slot_id)));
  byId('slots').prepend(receipt);
  status('Slot created. Save its ID to clear the auction after the deadline.');
});

submit(clearSlot, async fields => {
  const id = fields.get('slot').trim();
  if (!id) throw new Error('Enter a slot ID.');
  const result = await post('slots/' + segment(id) + '/clear');
  const receipt = inspect('Clearing receipt · ' + id, result);
  receipt.open = true;
  byId('slots').prepend(receipt);
  status('Auction ' + words(result.state) + ' · Clearing price ' + dollars(result.clearing_micro) + '.');
  await session.refresh();
});

if (scopedRfq && linkToken) void session.signIn(() => linkToken);
else session.restore();
