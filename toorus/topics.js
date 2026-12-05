// Fetch a single catalog for this view. The landing page never downloads the station index.
const rootPath = '../lab-network/registry/';
const search = document.querySelector('#q');
const statusText = document.querySelector('#status');
const results = document.querySelector('#results');
const more = document.querySelector('#more');
const number = new Intl.NumberFormat('en-US');
const format = n => number.format(n);
const norm = text => String(text).toLocaleLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const dateText = value => value.slice(0,4) + '-' + value.slice(4,6) + '-' + value.slice(6);
const noaa = 'https://www.ncei.noaa.gov/access/services/data/v1?';
const worldBank = 'https://api.worldbank.org/v2/';
const scales = {TMIN:['minimum temperature',10,'°C'], TMAX:['maximum temperature',10,'°C'],
  PRCP:['precipitation',10,'mm'], SNOW:['snowfall',1,'mm'], SNWD:['snow depth',1,'mm']};
const definitions = {
  topics: {
    file:'research-topics.json', label:'Research topic, field or keyword', hint:'Try solar physics',
    scope: data => {
      const active = data.topics.filter(row => row.datasets > 0);
      const count = active.reduce((sum, row) => sum + row.datasets,0);
      return `OpenAlex lists ${format(data.topics.length)} research topics. It assigns ${format(count)} dataset records to ${format(active.length)} of them. Each record describes a dataset and can link to its files.`;
    },
    rows: data => data.topics.map(row => {
      const family = data.subfields[row.subfield];
      return {name:row.name, id:row.id, keywords:[family.field, family.subfield, ...row.keywords],
        detail:`${family.field} · ${family.subfield} · ${format(row.datasets)} dataset records`,
        link:row.datasets ? 'https://api.openalex.org/works?' + new URLSearchParams({filter:'type:dataset,primary_topic.id:'+row.id,per_page:'5'}) : 'https://openalex.org/'+row.id,
        linkLabel:row.datasets ? 'Dataset records' : 'Topic record'};
    })
  },
  stations: {
    file:'measurement-stations.json', label:'Station, country or station ID', hint:'Try Boston or Japan',
    scope: data => `The NOAA daily archive contains ${format(data.observation_rows)} qualifying readings from ${format(data.station_count)} stations in ${data.year}. Each station includes a sample reading from that archive.`,
    rows: data => data.stations.map(([id,name,country,lat,lon,count,sample]) => {
      const place = data.countries[country] || country;
      const [rawDate, element, raw, measurementFlag] = sample;
      const [measurement,divisor,unit] = scales[element];
      const date = dateText(rawDate);
      const reading = measurementFlag === 'T' ? 'trace' : (Number(raw)/divisor) + ' ' + unit;
      const qualifier = measurementFlag && measurementFlag !== 'T' ? ' (flag ' + measurementFlag + ')' : '';
      return {name, id:'ghcn:'+id, keywords:[place,country],
        detail:`${place} · ${format(count)} readings · ${date} ${measurement} ${reading}${qualifier}`,
        get link() {return noaa + new URLSearchParams({dataset:'daily-summaries',stations:id,startDate:date,endDate:date,dataTypes:element,format:'json',units:'metric',includeAttributes:'true'});},
        linkLabel:'Station reading'};
    })
  },
  repositories: {
    file:'dataset-repositories.json', label:'Repository name or account ID', hint:'Try NASA or Zenodo',
    scope: data => `These ${format(data.repositories.length)} DataCite repository accounts each returned a dataset DOI. Open the sample record to see the publisher and its access terms.`,
    rows: data => data.repositories.map(row => ({name:row.name, id:'datacite:'+row.client_id,
      keywords:[row.sample_doi], detail:'Sample dataset · '+row.sample_doi,
      link:'https://doi.org/'+row.sample_doi.split('/').map(encodeURIComponent).join('/'),linkLabel:'Dataset record'}))
  },
  indicators: {
    file:'world-development-indicators.json', label:'Indicator name, subject or code', hint:'Try electric power consumption',
    scope: data => {
      const count = data.series.filter(row => row.example).length;
      const values = data.series.reduce((sum,row) => sum + row.values,0);
      return `The World Bank lists ${format(data.series.length)} development indicators. ${format(count)} contain annual data, with ${format(values)} published values across ${format(data.economies_with_values)} economies. Series include counts, compiled statistics and estimates.`;
    },
    rows: data => data.series.map(row => {
      const sample = row.example;
      return {name:row.name, id:row.id, keywords:[...row.topics, sample?.country || ''],
        detail:sample ? `${sample.country} · ${sample.year} · ${sample.value} ${row.unit || ''}` : 'No published annual value in this snapshot.',
        link:sample ? worldBank+'country/'+encodeURIComponent(sample.country)+'/indicator/'+encodeURIComponent(row.id)+'?'+new URLSearchParams({source:'2',date:String(sample.year),format:'json'}) : 'https://data.worldbank.org/indicator/'+encodeURIComponent(row.id),
        linkLabel:sample ? 'Published observation' : 'Series definition'};
    })
  }
};
const params = new URLSearchParams(location.search);
const chosen = params.get('kind');
const kind = Object.hasOwn(definitions,chosen) ? chosen : 'topics';
const catalog = definitions[kind];
let records = [], matches = [], limit = 25;
function render() {
  statusText.textContent = format(matches.length) + ' matching entries.';
  const fragment = document.createDocumentFragment();
  for (const row of matches.slice(0,limit)) {
    const li = document.createElement('li');
    const title = document.createElement('strong');
    title.textContent = row.name;
    const p = document.createElement('p');
    p.textContent = row.detail;
    const id = document.createElement('code');
    id.textContent = row.id;
    const link = document.createElement('a');
    link.textContent = row.linkLabel;
    link.href = row.link;
    li.append(title,p,id,' · ',link);
    fragment.append(li);
  }
  results.replaceChildren(fragment);
  more.hidden = matches.length <= limit;
}
function filter() {
  const words = norm(search.value).trim().split(/\s+/).filter(Boolean);
  matches = words.length ? records.filter(r => words.every(w => r.searchText.includes(w))) : records;
  limit = 25;
  render();
}
async function load() {
  document.querySelector('[data-kind="' + kind + '"]').setAttribute('aria-current','page');
  document.querySelector('#search-tools').hidden = false;
  document.querySelector('#query-label').textContent = catalog.label;
  search.placeholder = catalog.hint;
  search.value = params.get('q') || '';
  search.disabled = true;
  try {
    const response = await fetch(rootPath+catalog.file);
    if (!response.ok) throw new Error();
    const data = await response.json();
    records = catalog.rows(data);
    for (const record of records) record.searchText=norm([record.name,record.id,...record.keywords].join(' '));
    document.querySelector('#scope').textContent = catalog.scope(data);
    search.disabled = false;
    search.addEventListener('input',filter);
    more.addEventListener('click',() => {limit += 25;render();});
    filter();
  } catch {
    statusText.textContent = 'This catalog is unavailable. Choose another catalog or open the provider directly.';
    const providers = {topics:'https://openalex.org/',stations:'https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily',repositories:'https://commons.datacite.org/',indicators:'https://data.worldbank.org/indicator'};
    const link = document.createElement('a');
    link.href=providers[kind];link.textContent='Open provider';
    statusText.append(' ',link);
  }
}
load();
