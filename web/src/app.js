"use strict";

const ui = Object.fromEntries([...document.querySelectorAll("[id]")].map(e => [e.id, e]));
const method = {bm25:"BM25", dense:"MiniLM", hybrid:"Hybrid", reranked:"Hybrid + reranker"};
const percent = n => (100 * n).toFixed(1) + "%";
const node = (tag, value, className) => {
  const el = document.createElement(tag);
  if (value != null) el.textContent = value;
  if (className) el.className = className;
  return el;
};
let corpus;
let reading = 0;

function message(text, failed = false) {
  ui.status.textContent = text;
  ui.status.className = failed ? "error" : "";
}
async function api(path, options = {}) {
  const res = await fetch(path, {...options, signal:AbortSignal.timeout(35000)});
  const data = await res.json();
  if (!res.ok) throw Error(data.error?.message || "Request failed. Try again.");
  return data;
}
async function inspect(span, citation) {
  const token = ++reading;
  try {
    const paper = await api("/v1/evidence/" + encodeURIComponent(span));
    if (token !== reading) return;
    const points = Array.from(paper.text);
    const start = paper.sections[1].start;
    ui.paperId.textContent = "Document " + paper.document_id;
    ui.paperTitle.textContent = paper.title;
    ui.origin.textContent = paper.source_uri + " · SHA-256 " + paper.sha256;
    if (citation) {
      const quote = points.slice(citation.start, citation.end).join("");
      if (quote !== citation.quote || citation.document_id !== paper.document_id ||
          citation.span_id !== paper.span_id) throw Error("Source mismatch. Citation withheld.");
      ui.abstract.replaceChildren(points.slice(start,citation.start).join(""),
        node("mark", quote), points.slice(citation.end).join(""));
    } else ui.abstract.textContent = points.slice(start).join("");
    ui.reader.showModal();
    ui.reader.scrollTop = 0;
    ui.abstract.querySelector("mark")?.scrollIntoView({block:"center"});
  } catch (err) {
    message(err.message, true);
  }
}
function ratingControl(citation, ratings) {
  const label = node("label", "Your reading", "reading");
  const choice = node("select");
  choice.setAttribute("aria-label", "Rate evidence from paper " + citation.document_id +
    ", sentence " + (citation.sentence + 1));
  for (const [key, text] of [["", "Unrated"], ["support", "Supports"],
    ["contradiction", "Contradicts"], ["insufficient", "Insufficient"]]) {
    choice.add(new Option(text, key));
  }
  choice.onchange = () => {
    if (choice.value) ratings.set(citation.citation_id, choice.value);
    else ratings.delete(citation.citation_id);
    ui.annotations.hidden = ratings.size === 0;
    ui.annotationCount.textContent = ratings.size === 1 ? "1 rating" : ratings.size + " ratings";
  };
  label.append(choice);
  return label;
}

function exportRatings(report, ratings) {
  if (!ratings.size) return;
  const payload = {schema:"evidencerag.ratings.v1", report_id:report.report_id,
    dataset_manifest_id:report.dataset_manifest_id, verification_id:report.verification_id,
    ratings:[...ratings].map(([citation_id, stance])=>({citation_id, stance}))};
  const link = node("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], {type:"application/json"}));
  link.download = "ratings-" + report.report_id.slice(0,12) + ".json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href), 1000);
}

let lastReport;
async function describeRisk(result) {
  lastReport = result;
  const trace = result.trace;
  if (trace.route === "lookup") {
    ui.methodNote.textContent = "Ranked documents only. No verdict was requested.";
    return;
  }
  const version = result.verification_id === corpus.v2_verification_id ? "v2" : "v1";
  const label = version === "v2" ? "V2 · Experimental" : "V1 · Baseline";
  const note = label + ". Read each quote in context. Scores are uncalibrated.";
  ui.methodNote.textContent = note;
  if (corpus.corpus_id !== "scifact") return;
  if (trace.route !== "claim" || trace.strategy !== "hybrid" || trace.budget !== 20 ||
      result.claims.length !== 1 || result.dataset_manifest_id !== corpus.dataset_manifest_id ||
      result.retrieval_id !== corpus.retrieval_id ||
      (version === "v1" && result.verification_id !== corpus.verification_id)) {
    ui.methodNote.textContent = note + " The internal audit did not cover this setup.";
    return;
  }
  try {
    const data = await api("/v1/experiments");
    if (lastReport !== result) return;
    const row = data.audit?.[version];
    if (!row?.answered) throw Error();
    ui.methodNote.textContent = note + " In the internal audit, " + row.joint + " of " +
      row.answered + " support or contradiction answers had both the right verdict and a complete rationale. " +
      "This historical rate cannot predict an individual result.";
  } catch {
    if (lastReport === result) ui.methodNote.textContent = note + " Audit measurements unavailable.";
  }
}

function render(result) {
  const ratings = new Map();
  ui.annotations.hidden = true;
  ui.saveReviews.onclick = () => exportRatings(result, ratings);
  describeRisk(result);
  const trace = result.trace;
  ui.guide.hidden = true;
  ui.output.hidden = false;
  ui.cards.replaceChildren();
  ui.papers.replaceChildren();
  ui.trace.replaceChildren();
  ui.download.href = "/v1/reports/" + encodeURIComponent(result.report_id) + "?download=true";
  ui.resultTitle.textContent = trace.route === "lookup" ? "Search results" : "Evidence report";
  const seen = new Set();
  for (const [i, card] of result.claims.entries()) {
    const block = node("section", null, "card");
    const meta = node("div", null, "meta");
    const lookup = card.reason === "retrieval_only";
    meta.append(node("span", (lookup ? "Lookup " : "Claim ") + (i+1)),
      node("span", lookup ? "Retrieval only" : card.verdict, "tag "+card.verdict));
    block.append(meta, node("h3", card.claim), node("p", lookup ?
      "Inspect the ranked papers or enter a full statement to check a claim." : card.summary));
    for (const cite of card.citations) {
      const link = node("button", null, "cite");
      const label = result.verification_policy.version.startsWith("sentence-v2") ? "V2 ranking score" : "NLI score";
      link.append(node("small", cite.stance.toUpperCase() + " · " + label + " " + cite.confidence.toFixed(3)),
        node("span", "“" + cite.quote + "”"),
        node("small", "Open paper " + cite.document_id + " · Characters " + cite.start + "–" + cite.end + " ↗"));
      link.addEventListener("click", () => inspect(cite.span_id,cite));
      block.append(link, ratingControl(cite, ratings));
      if (corpus.review_model) {
        const read = node("button", "Review quote with " + corpus.review_model, "paper");
        const note = node("p", "");
        note.setAttribute("role", "status");
        read.onclick = async () => {
          read.disabled = true;
          note.textContent = "Reading this claim and quote locally…";
          try {
            const vote = await api("/v2/review", {method:"POST",headers:{"Content-Type":"application/json"},
              body:JSON.stringify({report_id:result.report_id,citation_id:cite.citation_id})});
            note.textContent = vote.model + " · " + vote.stance + " · " +
              (vote.outcome === "agrees" ? "Agrees with this citation." : "Inspect this citation carefully.") +
              " The original report is unchanged.";
          } catch (err) {
            note.textContent = err.message;
          } finally {
            read.disabled = false;
          }
        };
        block.append(read, note);
      }
    }
    ui.cards.append(block);
    const step = trace.steps[i];
    ui.trace.append(node("p", "Search " + (i+1) + " · " + step.search + " · Budget " + step.budget));
    if (step.bridge_source) ui.trace.append(node("p", "Bridge source · " + step.bridge_source));
    for (const [rank, hit] of step.hits.entries()) {
      if (seen.has(hit.span_id)) continue;
      seen.add(hit.span_id);
      const button = node("button",null,"paper");
      button.append(node("small", "Step " + (i+1) + " · Rank " + (rank+1) + " · Score " + hit.score.toFixed(4)),
        node("span",hit.title),node("small", "Paper " + hit.document_id + " ↗"));
      button.addEventListener("click",()=>inspect(hit.span_id));
      ui.papers.append(button);
    }
  }
  if (!seen.size) ui.papers.append(node("p","No matching papers."));
  ui.trace.prepend(node("p", trace.route.replace("_"," ") + " · " + trace.reason + " · " + method[trace.strategy]));
  ui.trace.append(node("p","Index · " + result.retrieval_id),node("p","Verification · "+result.verification_id),
    ...Object.values(result.models).map(m=>node("p",m.model+" @ "+m.revision)));
  message(seen.size + " distinct papers · " + result.claims.reduce((n,c)=>n+c.checked,0) + " sentences checked");
  ui.resultTitle.focus();
}
function syncVersion() {
  const experimental = ui.verifier.value === "v2";
  if (experimental) ui.strategy.value = "hybrid";
  ui.strategy.disabled = experimental;
}
ui.verifier.onchange = syncVersion;
ui.form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!corpus || ui.submit.disabled) return;
  ++reading;
  ui.submit.disabled = true;
  ui.query.readOnly = ui.verifier.disabled = ui.strategy.disabled = ui.budget.disabled = true;
  ui.output.hidden = true;
  message("Retrieving papers and checking evidence…");
  try {
    render(await api("/v1/answers", {method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({query:ui.query.value.trim(), corpus_id:corpus.corpus_id,
        evidence_budget:Number(ui.budget.value),strategy:ui.strategy.value,verifier:ui.verifier.value})}));
  } catch (err) { message(err.message,true); }
  finally {
    ui.submit.disabled = ui.query.readOnly = ui.verifier.disabled = ui.budget.disabled = false;
    syncVersion();
  }
});

function navigate(showMetrics) {
  ui.workspace.hidden = showMetrics;
  ui.dashboard.hidden = !showMetrics;
  ui.metrics.setAttribute("aria-pressed",String(showMetrics));
  ui.explore.setAttribute("aria-pressed",String(!showMetrics));
}
ui.explore.onclick = () => navigate(false);
function showOutcomes(audit, version) {
  const row = audit[version];
  ui.auditV1.setAttribute("aria-pressed", String(version === "v1"));
  ui.auditV2.setAttribute("aria-pressed", String(version === "v2"));
  ui.breakdown.replaceChildren(node("h3", row.answered + " answers out of " + row.n +
    " claims · " + row.abstained + " abstentions · " + row.conflicts + " conflicts"));
  for (const [key, text] of [["joint","Correct with a complete rationale"],
    ["label_only","Correct without a complete rationale"],["wrong","Incorrect verdict"]]) {
    const line = node("div", null, "outcome " + key);
    const bar = node("progress");
    bar.setAttribute("aria-hidden", "true");
    bar.max = row.answered || 1;
    bar.value = row[key];
    const value = row.answered ? row[key] + " · " + percent(row[key]/row.answered) : "No answers";
    line.append(node("span",text),bar,node("strong",value));
    ui.breakdown.append(line);
  }
  ui.breakdown.append(node("p", row.joint + " of " + row.n + " total claims (" +
    percent(row.joint/row.n) + ") met both conditions. " + row.complete_in_conflicts +
    " of the " + row.complete + " complete rationales appeared in conflicting reports."));
}

function showAudit(data) {
  const {audit,accuracy_interval:interval} = data;
  ui.auditV1.onclick = () => showOutcomes(audit,"v1");
  ui.auditV2.onclick = () => showOutcomes(audit,"v2");
  showOutcomes(audit,"v2");
  const points = n => (n > 0 ? "+" : "") + (100*n).toFixed(1);
  ui.decision.textContent = "V2 remains experimental. The accuracy change was " +
    points(interval.delta) + " percentage points (95% grouped interval " +
    points(interval.p025) + " to " + points(interval.p975) + "). Always abstaining would match " +
    data.always_abstain_correct + " of " + audit.v1.n + " labels.";
  ui.comparisonRows.replaceChildren();
  for (const [version, row] of Object.entries(audit)) {
    const line = ui.comparisonRows.insertRow();
    for (const cell of [version.toUpperCase(),percent(row.accuracy),percent(row.citation_precision),
      percent(row.any_complete_rationale),Math.round(row.ms.p95)+" ms"]) line.insertCell().textContent = cell;
  }
  ui.comparison.hidden = false;
}

function showHeldOut(matrix) {
  const order = ["support","contradiction","insufficient","conflict"];
  const total = field => Object.values(matrix).reduce((sum,row)=>sum+row[field],0);
  const correct = order.reduce((sum,key)=>sum+matrix[key][key],0);
  ui.qualitySummary.textContent = "V1 matched " + correct + " labels, including " +
    matrix.insufficient.insufficient + " correct abstentions. It abstained " + total("insufficient") +
    " times. Of " + (total("support")+total("contradiction")) + " support or contradiction answers, " +
    (matrix.support.support+matrix.contradiction.contradiction) + " were correct.";
  ui.qualityRows.replaceChildren();
  for (const name of order) {
    if (!Object.values(matrix[name]).some(Boolean)) continue;
    const row = ui.qualityRows.insertRow();
    const header = node("th",name[0].toUpperCase()+name.slice(1));
    header.scope = "row";
    row.append(header);
    for (const key of order) row.insertCell().textContent = matrix[name][key];
  }
  ui.quality.hidden = false;
}

function drawBenchmarks(data) {
  const {runs, audit, held_out:heldOut} = data;
  if (audit) showAudit(data);
  if (heldOut) showHeldOut(heldOut);
  ui.runs.replaceChildren();
  if (!runs.length) ui.runs.append(node("p","No saved comparison for this corpus."));
  for (const run of runs.toReversed()) {
    const section = node("section", null,"run");
    section.append(node("h2",run.split==="development"?"Development":"Held-out test"),
      node("p",run.sample_count+" queries · 20 candidates per strategy"));
    const table = node("table");
    const head = table.createTHead().insertRow();
    for (const label of ["Method","Recall@10","nDCG@10","MRR@10","P50 ms","P95 ms"])
      head.append(node("th", label));
    const best = Math.max(...Object.values(run.results).map(r=>r.metrics["nDCG@10"]));
    const tbody = table.createTBody();
    for (const name of Object.keys(method)) {
      const {metrics:m,ms} = run.results[name];
      const row = tbody.insertRow();
      if (m["nDCG@10"]===best) row.className="best";
      for (const value of [method[name],percent(m["Recall@10"]),m["nDCG@10"].toFixed(4),
        m["MRR@10"].toFixed(4),ms.p50.toFixed(2),ms.p95.toFixed(2)])
        row.insertCell().textContent = value;
    }
    section.append(table,node("small","Highest nDCG@10 highlighted · Search times exclude loading and verification."));
    ui.runs.append(section);
  }
  if (corpus?.corpus_id === "scifact" && (!heldOut || !audit || runs.length !== 2))
    ui.runs.prepend(node("p","Some recorded measurements are unavailable or do not match this setup.","caution"));
}

let request = 0;
ui.metrics.onclick = async () => {
  const ticket = ++request;
  navigate(true);
  ui.comparison.hidden = ui.quality.hidden = true;
  ui.runs.replaceChildren(node("p","Loading measurements…"));
  try {
    const data = await api("/v1/experiments");
    if (ticket === request) drawBenchmarks(data);
  } catch {
    if (ticket !== request) return;
    ui.comparison.hidden = ui.quality.hidden = true;
    ui.runs.replaceChildren(node("p","Measurements unavailable. Select Benchmarks to retry."));
  }
};

async function init() {
  try {
    corpus = await api("/ready");
    ui.state.textContent = "Local · Ready";
    ui.state.className = "state ready";
    const demo = corpus.corpus_id === "fixture";
    ui.limits.hidden = demo;
    ui.versionLabel.hidden = !corpus.v2_verification_id;
    ui.corpus.textContent = (demo ? "Synthetic fixture" : "SciFact") + " · " +
      corpus.documents.toLocaleString("en-US") + " abstracts";
    ui.examples.append(node("span","Try an example"));
    const examples = demo ? [["Check rainfall","Rainfall peaked at dawn."],["Compare","snow versus forest canopy"]] :
      [["Check a claim","Sleep deprivation impairs memory."],["Compare","sleep quality versus memory consolidation"],
       ["Two hops","physical activity then blood pressure"]];
    for (const [name,query] of examples) {
      const button = node("button",name);
      button.onclick = () => {
        if (ui.submit.disabled) return;
        ui.query.value=query;
        ui.form.requestSubmit();
      };
      ui.examples.append(button);
    }
    ui.submit.disabled = false;
  } catch {
    ui.state.textContent = "Unavailable";
    message("Could not connect to the local corpus. Restart the server and reload.",true);
  }
}
const snapshot = document.getElementById("snapshot");
if (snapshot) {
  navigate(true);
  document.querySelector("nav").remove();
  document.querySelector(".brand").removeAttribute("href");
  ui.workspace.remove();
  ui.state.textContent = "Offline · Results only";
  drawBenchmarks(JSON.parse(snapshot.textContent));
} else init();
