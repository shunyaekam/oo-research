import {button, byId, cards, copy, date, dollars, el, inspect, micro, object, portal,
  segment, splitList, status, submit, table, template, words} from './pay.js';

const root = '/admin/api/';
const queues = ['safety', 'suppliers', 'orders', 'calls', 'catalog-requests', 'ledger', 'payouts'];
const session = portal('admin', async api => {
  const [health, metrics, ...items] = await Promise.all([
    api('/health'), api('/metrics'), ...queues.map(queue => api(root + queue))
  ]);
  return {health, metrics, items};
}, render);
const post = (path, body) => session.api(root + path, {method: 'POST', body});

function render({health, metrics, items}) {
  const [reviews, suppliers, orders, calls, demand, ledger, payouts] = items;
  byId('session-label').textContent = 'Operator session';
  renderMetrics(health, metrics);
  const flagged = reviews.filter(review => review.decision !== 'allow');
  flagged.sort((a, b) => Number(canReview(b)) - Number(canReview(a)));
  cards(byId('safety'), flagged, reviewCard, 'No flagged requests.');
  table(byId('suppliers'), ['Lab / supplier ID', 'Connect account', 'Active'], suppliers.map(item => [
    item.name + ' · ' + item.supplier_id, item.stripe_account ?? 'Unconfigured', item.active ? 'Yes' : 'No'
  ]), 'No suppliers yet.');
  cards(byId('admin-orders'), orders, orderCard, 'No orders require review.');
  cards(byId('admin-calls'), calls, callCard, 'No calls need reconciliation.');
  table(byId('demand'), ['Request', 'Organization', 'Query and details'], demand.map(item => [
    item.request_id, item.org_id, inspect(item.query, item.details)
  ]), 'No catalog requests.');
  table(byId('ledger'), ['Time', 'Organization', 'Entry / reference', 'Amount'], ledger.slice(0, 100).map(item => [
    date(item.created_at), item.org_id, words(item.kind) + ' · ' + item.ref, dollars(item.amount_micro)
  ]), 'No ledger entries.');
  cards(byId('payouts'), payouts, payoutCard, 'No supplier payouts.');
}

function renderMetrics(health, metrics) {
  const values = [
    ['Health', words(health.status)],
    ['Version', health.version],
    ['Catalog entries', metrics.catalog_entries],
    ...metrics.calls.map(item => [words(item.state) + ' calls', item.count])
  ];
  byId('metrics').replaceChildren(...values.map(([label, value]) => {
    const node = el('div');
    node.append(el('dt', label), el('dd', String(value)));
    return node;
  }));
}

function canReview(review) {
  return review.decision === 'require_approval' && !review.operator_decision;
}

function reviewCard(review) {
  const card = el('article');
  card.append(el('h3', words(review.operator_decision || review.decision) + ' · ' + words(review.risk_level)),
    el('p', review.review_id + ' · ' + date(review.created_at), 'muted'),
    el('p', review.reasons.map(words).join(', ')),
    inspect('Inspect experiment request', review.request));
  if (review.reason) card.append(el('p', review.reason));
  if (canReview(review)) {
    const form = template('review-template');
    submit(form, async (fields, control) => {
      if (!control) throw new Error('Choose Approve or Deny.');
      const action = control.value;
      if (!confirm('Record the decision to ' + action + ' this experiment?')) {
        status('Decision cancelled.');
        return;
      }
      await post('safety/' + segment(review.review_id) + '/' + action, {
        reason: fields.get('reason').trim()
      });
      status('Safety decision recorded.');
      await session.refresh();
    });
    card.append(form);
  }
  return card;
}

function orderCard(order) {
  const card = el('article');
  const path = 'orders/' + segment(order.order_id);
  card.append(el('h3', order.order_id), el('p', words(order.state) + ' · ' + dollars(order.price_micro)),
    inspect('Order record', order));
  if (order.state === 'dispatching') {
    const detail = template('recover-template');
    submit(detail.querySelector('form'), async fields => {
      if (!confirm('Record this dispatch outcome?')) {
        status('Recovery cancelled.');
        return;
      }
      await post(path + '/recover', {state: fields.get('state'), reason: fields.get('reason').trim()});
      status('Order recovery recorded.');
      await session.refresh();
    });
    card.append(detail);
  }
  if (order.state === 'disputed') {
    const detail = template('refund-template');
    const form = detail.querySelector('form');
    form.elements.amount.max = (order.price_micro / 1e6).toFixed(6);
    submit(form, async fields => {
      const amount = micro(fields.get('amount'));
      if (!confirm('Refund ' + dollars(amount) + ' to this buyer’s wallet?')) {
        status('Refund cancelled.');
        return;
      }
      await post(path + '/refund', {amount_micro: amount, reason: fields.get('reason').trim()});
      status('Refund recorded.');
      await session.refresh();
    });
    card.append(detail);
  }
  return card;
}

function callCard(call) {
  const card = el('article');
  const detail = template('reconcile-template');
  card.append(el('h3', call.endpoint_id), el('p', call.call_id + ' · ' + words(call.state)),
    inspect('Call record', call), detail);
  submit(detail.querySelector('form'), async fields => {
    const result = object(fields.get('result'), 'Adapter result');
    if (!confirm('Apply this provider outcome to the call and its wallet hold?')) {
      status('Reconciliation cancelled.');
      return;
    }
    const receipt = await post('calls/' + segment(call.call_id) + '/reconcile', {
      result, reason: fields.get('reason').trim()
    });
    status('Call reconciled. Provider outcome HTTP ' + receipt.status + '.');
    await session.refresh();
  });
  return card;
}

function payoutCard(payout) {
  const card = el('article');
  const pending = payout.amount_micro - payout.paid_micro;
  card.append(el('h3', payout.ref), el('p', payout.supplier_id, 'muted'),
    el('p', 'Paid ' + dollars(payout.paid_micro) + ' · Pending ' + dollars(pending)));
  if (payout.transfer) card.append(el('p', 'Transfer ' + payout.transfer, 'muted'));
  if (pending > 0) {
    card.append(button('Retry payout', async () => {
      if (!confirm('Retry the supplier payout through Stripe Connect?')) return;
      const result = await post('payouts/' + segment(payout.ref) + '/retry');
      status(result.transfer_id ? 'Stripe transfer ' + result.transfer_id + ' recorded.'
        : 'Payout pending · ' + dollars(result.pending_micro) + '.');
      await session.refresh();
    }));
  }
  return card;
}

const supplierSecret = byId('supplier-secret');
const supplierIssued = byId('supplier-issued');
submit(byId('onboard'), async fields => {
  const stripe = fields.get('stripe').trim() || null;
  const capabilities = splitList(fields.get('capabilities'));
  if (!capabilities.length) throw new Error('Enter at least one lab capability.');
  const result = await post('suppliers', {
    name: fields.get('name').trim(), capabilities, stripe_account: stripe, email: fields.get('email').trim() || null
  });
  byId('supplier-account').textContent = result.supplier_id + ' · Stripe Connect ' +
    (result.stripe_account ?? stripe ?? 'unconfigured');
  supplierSecret.value = result.token;
  supplierIssued.hidden = false;
  byId('onboard').reset();
  supplierSecret.focus();
  supplierSecret.select();
  status('Supplier created.');
  await session.refresh();
});
byId('copy-supplier').addEventListener('click', () => void copy(supplierSecret.value, supplierSecret));
byId('hide-supplier').addEventListener('click', () => {
  supplierSecret.value = '';
  byId('supplier-account').textContent = '';
  supplierIssued.hidden = true;
});

session.restore();
window.setInterval(async () => {
  if (!session.active || document.hidden) return;
  try {
    const [health, metrics] = await Promise.all([session.api('/health'), session.api('/metrics')]);
    if (session.active) renderMetrics(health, metrics);
  } catch {
    byId('metrics').replaceChildren(el('dt', 'Metrics unavailable'));
  }
}, 30000);
