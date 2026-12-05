// All account requests go to the operator that served this page.
const $ = id => document.getElementById(id);
const endpoint = new URL('mcp', location.href);
let credential = '';
let protocol = '2025-03-26';
let messageId = 0;
let storageKey = '';
let funding = null;
let mode = '';
let minimumCents;
let maximumCents;
let fundingAvailable = false;
let pendingKey = '';
let hasServices = false;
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
  minimumCents = wallet.minimum_deposit_cents;
  maximumCents = wallet.maximum_deposit_cents;
  fundingAvailable = wallet.funding_available === true && Number.isSafeInteger(minimumCents) &&
    Number.isSafeInteger(maximumCents) && minimumCents > 0 && maximumCents >= minimumCents;
  $('mode').textContent = mode === 'test'
    ? 'Stripe test mode. Use test payment details. Credits have no cash value.'
    : 'Live account · US dollars.';
  $('funding-terms').textContent = fundingAvailable
    ? 'Deposits range from ' + usd(minimumCents) + ' to ' + usd(maximumCents) + '. Your agent can request a price before it orders.'
    : 'Deposits are unavailable for this operator. You can still check an earlier payment.';
  if (fundingAvailable) {
    $('amount').min=(minimumCents/100).toFixed(2);
    $('amount').max=(maximumCents/100).toFixed(2);
    $('amount').placeholder = usd(minimumCents) + '–' + usd(maximumCents);
  }
  $('balance').textContent = usd(wallet.available_cents) + ' available · ' + usd(wallet.held_cents) + ' held · ' + usd(wallet.spent_cents) + ' spent';
}
function setPending(item) {
  funding = item;
  if (item) sessionStorage.setItem(storageKey, JSON.stringify(item));
  else sessionStorage.removeItem(storageKey);
  $('new').hidden = Boolean(item) || !fundingAvailable;
  $('pending').hidden = !item;
  $('checkout').hidden = true;
  $('checkout').removeAttribute('href');
  $('recover').hidden = !item || !fundingAvailable;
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
async function connect(key) {
    credential = key;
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
    $('join').hidden = true;
    $('service-options').hidden = !hasServices;
    $('agent-endpoint').textContent = 'Agent MCP address · ' + endpoint.href;
    $('status').textContent = funding ? 'Check your deposit, or reopen its checkout.' : '';
}
$('connect').addEventListener('submit', event => {
  event.preventDefault();
  guarded(() => connect($('credential').value.trim()));
});
const accounts = new URL('accounts', location.href);
fetch(accounts,{credentials:'omit',cache:'no-store',redirect:'error'})
  .then(async response => {
    if (!response.ok) return;
    const status = await response.json();
    hasServices = true;
    $('service-options').hidden = $('account').hidden;
    if (status.self_service_enabled === true && $('account').hidden) $('join').hidden = false;
  }).catch(() => {});
$('create-account').onclick = () => guarded(async () => {
  if (!pendingKey) {
    const bytes=crypto.getRandomValues(new Uint8Array(32));
    pendingKey=Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
  }
  const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(pendingKey));
  const token_sha256=Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
  const response=await fetch(accounts,{method:'POST',credentials:'omit',cache:'no-store',redirect:'error',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({token_sha256})});
  const result=await response.json();
  if (!response.ok || !result.registered) throw new Error(result.error || 'Could not create an account.');
  $('account-key').value=pendingKey;
  $('new-key').hidden=false;
  await connect(pendingKey);
  pendingKey='';
  $('status').textContent='Account created. Save your key before you leave.';
});
$('show-key').onclick = () => {
  const reveal=$('account-key').type === 'password';
  $('account-key').type = reveal ? 'text' : 'password';
  $('show-key').textContent = reveal ? 'Hide key' : 'Show key';
};
$('copy-key').onclick = () => guarded(async () => {
  await navigator.clipboard.writeText($('account-key').value);
  $('status').textContent='Copied. Store your buyer key privately.';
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
  else { $('status').textContent='Stripe has not confirmed payment. You can reopen the same checkout.'; $('recover').hidden=!fundingAvailable; }
}
$('deposit').addEventListener('submit', event => {
  event.preventDefault();
  guarded(async () => {
    const amount = $('amount').value;
    if (!/^\d+(?:\.\d{1,2})?$/.test(amount)) throw new Error('Enter a dollar amount with up to two decimal places.');
    const cents = Math.round(Number(amount)*100);
    if (!fundingAvailable || cents<minimumCents || cents>maximumCents) throw new Error('Choose an amount within the listed deposit range.');
    setPending({funding_id:'web-'+crypto.randomUUID(), amount_cents:cents});
    await checkout();
  });
});
$('recover').onclick = () => guarded(checkout);
$('verify').onclick = () => guarded(verify);
$('signout').onclick = () => location.reload();

$('service-options').addEventListener('toggle', async () => {
  if (!$('service-options').open || !hasServices) return;
  $('service-list').replaceChildren();
  $('service-status').textContent = 'Checking services…';
  try {
    const listing = await tool('list_research_services');
    const ready = listing.services.filter(row => row.configured === true && Number.isInteger(row.price_cents));
    for (const row of ready) {
      const item = document.createElement('li');
      item.textContent = (row.description || row.id) + ' · ' + usd(row.price_cents);
      $('service-list').append(item);
    }
    $('service-status').textContent = ready.length ? 'Configured prices. Your agent requests a quote before booking.' : 'No service is currently configured.';
  } catch (error) {
    $('service-status').textContent = error.message || 'Prices could not be retrieved.';
  }
});
