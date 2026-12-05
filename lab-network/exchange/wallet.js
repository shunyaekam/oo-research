// All account requests go to the operator that served this page.
const $ = id => document.getElementById(id);
const endpoint = new URL('mcp', location.href);
let credential = '';
let protocol = '2025-03-26';
let messageId = 0;
let storageKey = '';
let funding = null;
let mode = '';
let busy = false;
const usd = cents => (cents / 100).toLocaleString('en-US', {style:'currency', currency:'USD'});

async function rpc(method, params, notify=false) {
  const packet = {jsonrpc:'2.0', method, params};
  if (!notify) packet.id = ++messageId;
  const response = await fetch(endpoint, {
    method:'POST', credentials:'omit', redirect:'error', cache:'no-store',
    headers:{'Content-Type':'application/json', Accept:'application/json, text/event-stream',
      Authorization:'Bearer ' + credential, 'MCP-Protocol-Version':protocol},
    body:JSON.stringify(packet)
  });
  if (!response.ok) throw new Error(response.status === 401 ? 'Buyer credential was rejected.' : 'The payment service is unavailable. Try again.');
  if (notify) return;
  const payload = await response.json();
  if (payload.error || payload.result?.isError) {
    const detail = payload.result?.content?.find(item => item.type === 'text')?.text;
    throw new Error(detail || 'The wallet could not complete this request.');
  }
  return payload.result;
}
async function tool(name, args={}) {
  const result = await rpc('tools/call', {name, arguments:args});
  return result.structuredContent ?? JSON.parse(result.content[0].text);
}
function showBalance(wallet) {
  if (!['test','live'].includes(wallet.mode) || wallet.currency !== 'USD' || !Number.isInteger(wallet.available_cents))
    throw new Error('The wallet returned an invalid balance.');
  mode = wallet.mode;
  $('mode').textContent = mode === 'test'
    ? 'Stripe test mode. Use test payment details. Credits have no cash value.'
    : 'Live USD credit for approved Rigetti jobs. Deposits range from $0.50 to $10.';
  $('balance').textContent = usd(wallet.available_cents) + ' available · ' + usd(wallet.held_cents) + ' held · ' + usd(wallet.spent_cents) + ' spent';
}
function setPending(item) {
  funding = item;
  if (item) sessionStorage.setItem(storageKey, JSON.stringify(item));
  else sessionStorage.removeItem(storageKey);
  $('new').hidden = Boolean(item);
  $('pending').hidden = !item;
  $('checkout').hidden = true;
  $('checkout').removeAttribute('href');
  $('recover').hidden = !item;
  if (item) $('deposit-label').textContent = 'Deposit of ' + usd(item.amount_cents) + ' · ' + item.funding_id;
}
async function guarded(action) {
  if (busy) return;
  busy = true;
  const buttons = [...document.querySelectorAll('button')];
  buttons.forEach(button => button.disabled = true);
  $('status').textContent = 'Checking…';
  try { await action(); }
  catch(error) { $('status').textContent = error.message || 'The request failed. Try again.'; }
  finally { busy = false; buttons.forEach(button => button.disabled = false); }
}
$('connect').addEventListener('submit', event => {
  event.preventDefault();
  guarded(async () => {
    credential = $('credential').value.trim();
    const ready = await rpc('initialize',{protocolVersion:protocol,clientInfo:{name:'toorus-wallet',version:'1'},capabilities:{}});
    protocol = ready.protocolVersion;
    await rpc('notifications/initialized',{},true);
    const wallet = await tool('research_balance');
    showBalance(wallet);
    const digest = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(credential));
    storageKey = 'toorus-funding:' + mode + ':' + [...new Uint8Array(digest)].map(x=>x.toString(16).padStart(2,'0')).join('');
    const previous = sessionStorage.getItem(storageKey);
    setPending(previous ? JSON.parse(previous) : null);
    $('credential').value = '';
    $('connect').hidden = true; $('account').hidden = false;
    $('status').textContent = funding ? 'Check your deposit, or reopen its checkout.' : '';
  });
});
async function checkout() {
  const order = await tool('fund_research',funding);
  if (order.funding_id !== funding.funding_id || order.mode !== mode || order.amount_cents !== funding.amount_cents)
    throw new Error('Checkout did not match the requested deposit.');
  if (order.status === 'expired') { setPending(null); $('status').textContent='Checkout expired. Create a new deposit.'; return; }
  if (order.status === 'complete') { await verify(); return; }
  const url = new URL(order.checkout_url);
  if (url.origin !== 'https://checkout.stripe.com' || url.username || url.password) throw new Error('Stripe checkout is unavailable.');
  $('checkout').href=url.href; $('checkout').hidden=false; $('recover').hidden=true;
  $('status').textContent='Open Stripe in a new tab. After checkout, return here and check payment.';
}
async function verify() {
  const result=await tool('confirm_research_funding',{funding_id:funding.funding_id});
  if (result.wallet.mode !== mode) throw new Error('Billing mode changed. Reconnect to the operator.');
  showBalance(result.wallet);
  if (result.payment_status === 'paid') { setPending(null); $('status').textContent='Stripe payment verified. Your balance is up to date.'; }
  else { $('status').textContent='Stripe has not confirmed payment. You can reopen the same checkout.'; $('recover').hidden=false; }
}
$('deposit').addEventListener('submit', event => {
  event.preventDefault();
  guarded(async () => {
    const amount = $('amount').value;
    if (!/^\d+(?:\.\d{1,2})?$/.test(amount)) throw new Error('Enter a dollar amount with up to two decimal places.');
    const cents = Math.round(Number(amount)*100);
    if (cents<50 || cents>1000) throw new Error('Choose $0.50 to $10.00.');
    setPending({funding_id:'web-'+crypto.randomUUID(), amount_cents:cents});
    await checkout();
  });
});
$('recover').onclick = () => guarded(checkout);
$('verify').onclick = () => guarded(verify);
$('signout').onclick = () => location.reload();
