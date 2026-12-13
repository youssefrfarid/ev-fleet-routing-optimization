// Rank paper passages with the same embeddings and BM25 scores as scripts/build_search_index.py.
// transformers.js and its ONNX runtime are served by the site itself;
// scripts/vendor.json pins their versions and hashes.
const TRANSFORMERS = "./vendor/transformers/transformers.min.js";
const ORT = (file) => new URL(`vendor/ort/ort-wasm-simd-threaded.asyncify.${file}`, import.meta.url).href;
const KEYWORD_WEIGHT = 0.3;
const STOPWORDS = new Set(
  ("a an the of to and or is are was were how what why which does do did you" +
    " it this that in on for from with by be as at").split(" "),
);

const status = document.getElementById("ask-status");
const results = document.getElementById("ask-results");

let indexPromise;
let modelPromise;
let modelReady = false;
let latest = 0; // Drop answers to questions the visitor has since replaced.
let asked = false; // Progress shows only once the visitor has asked something.

const words = (text) => (text.toLowerCase().match(/[a-z0-9]+/g) || []).filter((w) => !STOPWORDS.has(w));

async function loadIndex() {
  const res = await fetch("search-index.json");
  if (!res.ok) throw new Error(`search-index.json: HTTP ${res.status}`);
  const data = await res.json();
  const bytes = Uint8Array.from(atob(data.vectors), (c) => c.charCodeAt(0));
  if (bytes.length !== data.passages.length * data.dim) throw new Error("search-index.json: vectors do not match passages");
  const docs = data.passages.map((p) => words(`${p.title} ${p.text}`));
  return {
    ...data,
    vectors: new Int8Array(bytes.buffer),
    docs,
    avgLen: docs.reduce((n, d) => n + d.length, 0) / docs.length,
  };
}

function getIndex() {
  return indexPromise ??= loadIndex().catch((err) => {
    indexPromise = null;
    throw err;
  });
}

function getModel(data) {
  return modelPromise ??= loadModel(data).catch((err) => {
    modelPromise = null;
    throw err;
  });
}

function loadModel(model) {
  const files = new Map();
  let shown = -10;
  const progress = (p) => {
    if (p.status !== "progress" || !p.total) return;
    files.set(p.file, [p.loaded, p.total]);
    let loaded = 0;
    let total = 0;
    for (const [l, t] of files.values()) {
      loaded += l;
      total += t;
    }
    // The model is about 23 MB and its runtime about 6 MB more. The status
    // line is announced to screen readers, so update it in 10% steps only.
    const pct = Math.floor((100 * loaded) / total);
    if (!asked || pct < shown + 10) return;
    shown = pct;
    setStatus(`Loading the language model (about 30 MB, once): ${pct}%. Until then, results match keywords.`);
  };
  return import(TRANSFORMERS)
    .then(({ pipeline, env }) => {
      env.allowLocalModels = false;
      env.backends.onnx.wasm.wasmPaths = { mjs: ORT("mjs"), wasm: ORT("wasm") };
      return pipeline("feature-extraction", model.model, {
        revision: model.revision,
        dtype: model.dtype,
        progress_callback: progress,
      });
    })
    .then((extract) => {
      modelReady = true;
      return async (question) => (await extract(question, { pooling: "mean", normalize: true })).data;
    });
}

function keywordScores(question, { docs, avgLen }) {
  const terms = [...new Set(words(question))];
  const df = new Map(terms.map((t) => [t, docs.filter((d) => d.includes(t)).length]));
  return docs.map((doc) => {
    const norm = 1.2 * (0.25 + (0.75 * doc.length) / avgLen);
    let score = 0;
    for (const t of terms) {
      const tf = doc.filter((w) => w === t).length;
      if (!tf) continue;
      const idf = Math.log(1 + (docs.length - df.get(t) + 0.5) / (df.get(t) + 0.5));
      score += (idf * tf * 2.2) / (tf + norm);
    }
    return score;
  });
}

function rank(question, query, index) {
  const keywords = keywordScores(question, index);
  const top = Math.max(...keywords);
  const kw = keywords.map((k) => (top > 0 ? k / top : 0));
  let scores = kw;
  if (query) {
    const { vectors, dim } = index;
    const meaning = kw.map((_, i) => {
      let dot = 0;
      for (let j = 0; j < dim; j++) dot += vectors[i * dim + j] * query[j];
      return dot / 127;
    });
    const best = Math.max(...meaning);
    scores = meaning.map((m, i) => (1 - KEYWORD_WEIGHT) * m + KEYWORD_WEIGHT * kw[i] * best);
  }
  // Array sort is stable, so ties keep passage order, as in the build script.
  return scores
    .map((s, i) => [s, i])
    .sort((a, b) => b[0] - a[0])
    .filter(([s]) => query || s > 0)
    .slice(0, 3)
    .map(([, i]) => index.passages[i]);
}

function setStatus(text) {
  status.textContent = text;
}

let shownKey = "";

function show(passages) {
  // Re-ranking often keeps the same three passages; leave them, and any
  // keyboard focus on their links, in place.
  const key = passages.map((p) => `${p.doc}:${p.page}:${p.text.slice(0, 40)}`).join("|");
  if (key === shownKey) return;
  shownKey = key;
  results.replaceChildren(
    ...passages.map((p) => {
      const li = document.createElement("li");
      const page = `page ${p.page}`;
      const where = document.createElement("p");
      where.className = "ask-where";
      where.textContent = [p.title, p.section, page].filter(Boolean).join(", ");
      const text = document.createElement("p");
      text.className = "ask-text";
      text.textContent = p.text;
      const link = document.createElement("a");
      link.href = `pdfjs/web/viewer.html?file=../../docs/${encodeURIComponent(p.doc)}#page=${p.page}`;
      link.textContent = `Open ${page} of the PDF`;
      li.append(where, text, link);
      return li;
    }),
  );
}

export async function ask(question) {
  question = question.trim();
  if (!question) return;
  const id = ++latest;
  asked = true;
  let index;
  try {
    index = await getIndex();
  } catch {
    if (id !== latest) return;
    show([]);
    setStatus("The search index did not load. Check your connection, or read the linked PDF.");
    return;
  }
  if (id !== latest) return;

  const quick = rank(question, null, index);
  const model = getModel(index);
  show(quick);
  if (!modelReady) {
    setStatus(quick.length ? "Keyword matches while the language model loads." : "No keyword matches. The language model is loading.");
  }
  let query;
  try {
    query = await (await model)(question);
  } catch {
    if (id !== latest) return;
    setStatus(
      quick.length
        ? "The language model did not load, so these are keyword matches only."
        : "The language model did not load, and no passage matches those words. Try other words.",
    );
    return;
  }
  if (id !== latest) return;
  const passages = rank(question, query, index);
  show(passages);
  setStatus("The three passages closest in meaning to your question.");
}

export async function preload() {
  try {
    const data = await getIndex();
    await getModel(data);
  } catch {
    // A submitted question retries the failed request and reports any error.
  }
}
