const input = document.querySelector("#q");
const statusLine = document.querySelector("#status");
const results = document.querySelector("#results");
const more = document.querySelector("#more");
const rows = [];
let visible = 30;
let missing = [];
input.value = new URLSearchParams(location.search).get("q") || "";

function record(name, kind, detail, source, keywords = []) {
  rows.push({name, kind, detail, source, text: [name, kind, detail, ...keywords].join(" ").toLowerCase()});
}

const sources = {
  catalog(data) {
    for (const lab of data.labs) {
      const route = lab.routes[0];
      const kind = lab.fields.includes("sourcing network") ? "Marketplace" : lab.fields.includes("directory") ? "Directory" : "Lab or operator";
      record(lab.name, kind, lab.capabilities.join(", "), route.sources[0], [lab.id, ...lab.fields, route.channel]);
      for (const site of lab.locations || []) {
        record(site.name, "Supplier site", [site.region, site.country].filter(Boolean).join(", "), route.sources[0], [lab.name, ...site.techniques]);
      }
    }
  },
  elap(data) {
    for (const lab of data.labs) record(lab.name, "Water testing registration", lab.location, data.source, [lab.lab_type, lab.certificate]);
  },
  jjm(data) {
    for (const lab of data.labs) {
      const detail = lab.location + " · " + lab.listed_parameters + " listed water parameters";
      record(lab.name, "Drinking water testing lab", detail, lab.source, [lab.id, lab.lab_type, "Jal Jeevan Mission"]);
    }
  },
  cpsc(data) {
    for (const lab of data.labs) record(lab.name, "Consumer product testing registration", lab.location, data.source, lab.scope_ids.map(i => data.scopes[i]));
  }
};

function render() {
  const query = input.value.trim().toLowerCase();
  const terms = query.split(/\s+/).filter(Boolean);
  const matches = rows.filter(row => terms.every(term => row.text.includes(term)));
  results.replaceChildren();
  const partial = missing.length ? ' Unavailable sources: ' + missing.join(', ') + '.' : '';
  statusLine.textContent = matches.length + ' matching records.' + partial;
  if (!matches.length && query === "science.com") {
    const suggestion = document.createElement("a");
    suggestion.href = "?q=Scientist.com";
    suggestion.textContent = "Did you mean Scientist.com?";
    statusLine.append(" ", suggestion);
  }
  if (!matches.length && query) {
    const web = document.createElement("a");
    const params = new URLSearchParams({q: input.value.trim() + " laboratory testing services"});
    web.href = "https://www.google.com/search?" + params;
    web.textContent = "Search the public web for this lab or test";
    statusLine.append(" ", web);
  }
  for (const row of matches.slice(0, visible)) {
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = row.source;
    link.textContent = row.name;
    const p = document.createElement("p");
    p.textContent = row.kind + " · " + row.detail;
    li.append(link, p);
    results.append(li);
  }
  more.hidden = matches.length <= visible;
}

async function load() {
  const names = Object.keys(sources);
  const batches = await Promise.allSettled(names.map(async name => {
    const response = await fetch("../lab-network/registry/" + name + ".json");
    if (!response.ok) throw new Error(name);
    return await response.json();
  }));
  batches.forEach((batch, i) => {
    if (batch.status === "fulfilled") sources[names[i]](batch.value);
    else missing.push(names[i]);
  });
  render();
}
input.addEventListener("input", () => { visible = 30; render(); });
more.addEventListener("click", () => { visible += 30; render(); });
load();
