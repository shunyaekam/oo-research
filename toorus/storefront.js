const publicBase = 'https://research.shunyaekam.com/toorus';

function hostedOrigin(value) {
  if (!value) return null;
  try {
    const url = new URL(value);
    const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
    if (!(url.protocol === 'https:' || (local && url.protocol === 'http:')) ||
        url.username || url.password || url.search || url.hash || url.pathname !== '/') return null;
    return url.origin;
  } catch {
    return null;
  }
}

const requestedApi = new URLSearchParams(location.search).get('api') ?? window.TOORUS_API_BASE;
const apiBase = hostedOrigin(requestedApi);
window.TOORUS_API_BASE = apiBase || '';
const portalLinks = document.querySelectorAll('[data-host-links]');
const liveCatalog = document.querySelector('#live-catalog');

if (apiBase) {
  const consoleLink = document.querySelector('#console-link');
  if (consoleLink) consoleLink.href = apiBase + '/console';
  for (const link of document.querySelectorAll('[data-api-path]')) {
    link.href = apiBase + link.dataset.apiPath;
    link.hidden = false;
  }
  for (const nav of portalLinks) nav.hidden = false;
  for (const link of document.querySelectorAll('[data-store-page]')) {
    const url = new URL(link.href);
    url.searchParams.set('api', apiBase);
    link.href = url.href;
  }
  for (const label of document.querySelectorAll('[data-host-mode]')) {
    label.textContent = 'Hosted server · ' + apiBase;
  }
  if (liveCatalog) liveCatalog.hidden = false;
} else if (requestedApi) {
  for (const label of document.querySelectorAll('[data-host-mode]')) {
    label.textContent = 'Public directory. Enter the server’s HTTPS origin to enable hosted access.';
  }
}

const wallet = document.querySelector('#open-wallet');
if (wallet && !apiBase) {
  wallet.hidden = false;
  wallet.addEventListener('submit', event => {
    event.preventDefault();
    const address = wallet.querySelector('#operator').value.trim().replace(/\/(?:pay|mcp)\/?$/, '');
    const base = hostedOrigin(address);
    const hint = wallet.querySelector('#wallet-hint');
    if (base) location.assign(base + '/pay');
    else hint.textContent = 'Enter the HTTPS server, wallet or MCP address supplied by your operator.';
  });
}

const tablist = document.querySelector('#connection-tabs');
if (tablist) {
  const tabs = [...tablist.querySelectorAll('[role=tab]')];
  const instruction = document.querySelector('#instruction');
  const panel = document.querySelector('#connection');
  const copyButton = document.querySelector('#copy');
  const copyStatus = document.querySelector('#copy-status');
  const instructionsLink = document.querySelector('#agent-link');
  const base = apiBase || publicBase;
  const originArgument = apiBase ? " -s -- --url '" + apiBase.replaceAll("'", "'\\''") + "'" : '';
  const guidance = {
    mcp: {
      text: apiBase ? apiBase + '/mcp/' : 'Use the MCP URL from your hosted Toorus server.',
      copyLabel: 'Copy MCP URL',
      href: apiBase ? apiBase + '/pay' : 'pricing.html',
      linkLabel: apiBase ? 'Open wallet for a key' : 'Connect a hosted wallet'
    },
    install: {
      text: 'curl -fsSL ' + publicBase + '/install.sh | sh' + originArgument,
      copyLabel: 'Copy install command',
      href: publicBase + '/install.sh',
      linkLabel: 'View installer'
    },
    prompt: {
      text: 'Read ' + base + '/start.txt and find real measurements for my question. Return the values and their sources.',
      copyLabel: 'Copy instruction',
      href: base + '/start.txt',
      linkLabel: 'Open agent instructions'
    }
  };
  function selectTab(tab) {
    const config = guidance[tab.dataset.tab];
    for (const item of tabs) {
      item.setAttribute('aria-selected', String(item === tab));
      item.tabIndex = item === tab ? 0 : -1;
    }
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', tab.id);
    instruction.textContent = config.text;
    copyButton.textContent = config.copyLabel;
    copyButton.hidden = tab.dataset.tab === 'mcp' && !apiBase;
    instructionsLink.href = config.href;
    instructionsLink.textContent = config.linkLabel;
    copyStatus.textContent = '';
  }
  for (const tab of tabs) {
    tab.addEventListener('click', () => selectTab(tab));
    tab.addEventListener('keydown', event => {
      const index = tabs.indexOf(tab);
      const next = {
        ArrowLeft: tabs.at((index - 1 + tabs.length) % tabs.length),
        ArrowRight: tabs.at((index + 1) % tabs.length), Home: tabs[0], End: tabs.at(-1)
      }[event.key];
      if (!next) return;
      event.preventDefault();
      selectTab(next);
      next.focus();
    });
  }
  copyButton.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(instruction.textContent);
      copyStatus.textContent = 'Copied.';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(instruction);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      copyStatus.textContent = 'Text selected. Use your keyboard to copy.';
    }
  });
  tablist.hidden = false;
  selectTab(tabs[apiBase ? 0 : 2]);
}

if (apiBase && liveCatalog) {
  const form = document.querySelector('#catalog-search');
  const message = document.querySelector('#catalog-status');
  const results = document.querySelector('#catalog-results');
  const raw = document.querySelector('#catalog-api');
  form.action = apiBase + '/catalog/search';
  let search;
  form.addEventListener('submit', async event => {
    event.preventDefault();
    search?.abort();
    const current = new AbortController();
    search = current;
    const url = new URL(form.action);
    url.searchParams.set('query', form.elements.query.value.trim());
    url.searchParams.set('limit', '10');
    raw.href = url.href;
    results.replaceChildren();
    message.textContent = 'Searching…';
    try {
      const response = await fetch(url, {
        credentials: 'omit', redirect: 'error',
        signal: AbortSignal.any([current.signal, AbortSignal.timeout(12000)])
      });
      if (!response.ok) throw new Error();
      const {options} = await response.json();
      if (current.signal.aborted) return;
      const usd = new Intl.NumberFormat('en-US', {
        style: 'currency', currency: 'USD', maximumFractionDigits: 6
      });
      for (const option of options) {
        const item = document.createElement('li');
        const link = document.createElement('a');
        link.href = apiBase + '/catalog/' + encodeURIComponent(option.id);
        link.textContent = option.id;
        const summary = document.createElement('p');
        const price = option.kind === 'routed' ? 'See route prices' : {quote: 'Request a quote', byok: 'Bring your own key', free: 'Free'}[option.mode]
          || usd.format(option.price_micro / 1e6);
        summary.textContent = [option.capability, option.provider, price].filter(Boolean).join(' · ');
        item.append(link, summary);
        results.append(item);
      }
      message.textContent = options.length ? options.length + ' results' : 'No matching endpoints.';
    } catch {
      if (!current.signal.aborted) message.textContent = 'Could not load results here. Open the catalog API to try the server directly.';
    }
  });
}

// Arctic Data Center, arctic-data.14653.1. June 8, 2015, local time UTC−4.
const readings = [-14.06,-13.34,-13.63,-13.2,-13.38,-13.53,-13.82,-14.15,-13.99,-14.14,-14.66,-14.92,-15.12,-15.97,-16.23,-17.65,-16.85,-18.33,-21.74,-20.62,-19.44,-18.31,-17.64,-17.24,-17.39,-18.57,-23.06,-25.62];
const slider = document.querySelector('#time-index');
const canvas = document.querySelector('#trace');
const ctx = canvas?.getContext('2d');
function drawReading() {
  const {width, height} = canvas.getBoundingClientRect();
  if (!width || !ctx) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  const left = 38, right = width - 12, top = 17, bottom = height - 20;
  const x = i => left + i * (right-left)/(readings.length-1);
  const y = degrees => top + (-10-degrees)*(bottom-top)/16;
  ctx.font = '12px Play, sans-serif';
  ctx.textAlign = 'right';
  for (const degree of [-10, -15, -20, -25]) {
    ctx.fillStyle = '#5c6368';
    ctx.fillText('−' + Math.abs(degree), left-8, y(degree)+4);
    ctx.strokeStyle = '#e0e5e6';
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(left,y(degree)); ctx.lineTo(right,y(degree)); ctx.stroke();
  }
  ctx.strokeStyle = '#3d6872';
  ctx.lineWidth = 2;
  ctx.beginPath();
  readings.forEach((v,i) => i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v)));
  ctx.stroke();
  const index = Number(slider.value);
  ctx.fillStyle = '#244f5b';
  ctx.beginPath(); ctx.arc(x(index),y(readings[index]),4.5,0,Math.PI*2); ctx.fill();
  const time = String(10 + Math.floor(index/2)) + (index%2 ? ':30' : ':00');
  const value = '−' + Math.abs(readings[index]).toFixed(2) + ' °C';
  document.querySelector('#local-time').textContent = time;
  document.querySelector('#temperature').textContent = value;
  slider.setAttribute('aria-valuetext', time + ', ' + value);
}
if (ctx) {
  canvas.hidden = false;
  slider.parentElement.hidden = false;
  slider.addEventListener('input', drawReading);
  window.addEventListener('resize', drawReading);
  document.fonts.ready.then(drawReading);
  drawReading();
}
