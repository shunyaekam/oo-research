// Render the same dated receipts that an agent can inspect or replay.
async function showReceipts() {
  const response = await fetch('experiments/cross-field/receipts.json');
  if (!response.ok) return;
  const {receipts} = await response.json();
  const container = document.getElementById('receipts');
  const fields = {
    'earthquake.usgs.gov': 'Earthquake magnitude',
    'api.tidesandcurrents.noaa.gov': 'Boston Harbor water level',
    'exoplanetarchive.ipac.caltech.edu': 'Exoplanet orbital period',
    'raw.githubusercontent.com': 'Adélie penguin mass'
  };
  for (const receipt of receipts) {
    const source = new URL(receipt.source);
    const field = fields[source.hostname];
    if (!field || source.protocol !== 'https:' || receipt.status !== 'checked') continue;
    const detail = document.createElement('details');
    const label = document.createElement('summary');
    label.textContent = field + ' · ' + Number(receipt.recorded_value) + ' ' + receipt.unit;
    const question = document.createElement('p');
    question.textContent = receipt.question + ' ' + (receipt.comparison_holds ? 'Yes.' : 'No.');
    const link = document.createElement('a');
    link.href = source.href;
    link.textContent = 'Open the source data';
    detail.append(label, question, link);
    container.append(detail);
  }
}
showReceipts().catch(() => {}); // The static evidence link also works without JavaScript.
