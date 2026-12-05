const form = document.querySelector('#open-wallet');
form.hidden = false;
form.addEventListener('submit', event => {
  event.preventDefault();
  try {
    const address = new URL(document.querySelector('#operator').value);
    if (address.protocol !== 'https:' || address.username || address.password || address.search ||
        address.hash) throw new Error();
    const path = address.pathname.replace(/\/$/, '');
    if (path && !/\/(?:pay|mcp)$/.test(path)) throw new Error();
    address.pathname = (path ? path.replace(/\/(?:pay|mcp)$/, '') : '') + '/pay';
    location.assign(address.href);
  } catch {
    document.querySelector('#wallet-hint').textContent = 'Enter the HTTPS wallet or MCP address from your operator. Enter the buyer credential on the private wallet page.';
  }
});

async function showPublicWallet() {
  const response = await fetch('routes/payment.json');
  if (!response.ok) return;
  const locationFromOperator = (await response.json()).public_wallet_url;
  if (!locationFromOperator) return;
  const url = new URL(locationFromOperator);
  if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash ||
      !url.pathname.endsWith('/pay')) return;
  const entry = document.querySelector('#public-wallet');
  entry.href = url.href;
  entry.hidden = false;
  document.querySelector('#activation-status').textContent = 'Open the operator wallet to check current funding limits and availability.';
}
showPublicWallet().catch(() => {});
