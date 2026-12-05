const formQuery = document.querySelector('#q');
const network = document.querySelector('#network');
const verified = document.querySelector('#checked');
const statusLine = document.querySelector('#status');
const more = document.querySelector('#more');
const results = document.querySelector('#results');
const names = {gbif: 'GBIF', cmr: 'NASA Earthdata', dataone: 'DataONE', dataverse: 'Dataverse'};
let sources = [];
let availability = {};
let visible = 25;

function render() {
  const terms = formQuery.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches = sources.filter(row => {
    const searchable = [row.id, row.name, row.country].join(' ').toLowerCase();
    return (!network.value || row.id.startsWith(network.value + ':')) &&
      (!verified.checked || availability[row.id] === 'ok') &&
      terms.every(term => searchable.includes(term));
  });
  statusLine.textContent = matches.length.toLocaleString() + ' matching sources.';
  results.replaceChildren();
  for (const row of matches.slice(0, visible)) {
    const item = document.createElement('li');
    const title = document.createElement('strong');
    title.textContent = row.name;
    const detail = document.createElement('p');
    const state = availability[row.id];
    const outcome = state === 'ok' ? 'Returned a record' : state === 'empty' ? 'Returned no records' :
      state && /^\d+$/.test(state) ? 'HTTP ' + state : 'Unavailable in the test';
    detail.textContent = [names[row.id.split(':')[0]], row.country, outcome].filter(Boolean).join(' · ');
    const id = document.createElement('code');
    id.textContent = row.id;
    item.append(title, detail, id);
    results.append(item);
  }
  more.hidden = matches.length <= visible;
}

async function load() {
  const read = async file => {
    const response = await fetch('../lab-network/registry/' + file);
    if (!response.ok) throw new Error(response.statusText);
    return response.json();
  };
  try {
    const [catalog, audit] = await Promise.all([read('data-networks.json'), read('data-network-status.json')]);
    sources = catalog.sources;
    availability = audit.sources;
    for (const control of [formQuery, network, verified]) {
      control.addEventListener('input', () => { visible = 25; render(); });
    }
    more.addEventListener('click', () => { visible += 25; render(); });
    render();
  } catch {
    statusLine.textContent = 'Could not load the source list. The agent search instructions are available below.';
  }
}
load();
