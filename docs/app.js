(() => {
  // web/src/score.ts
  var round1 = (x) => Math.floor(x * 10 + 0.5 + 1e-9) / 10;
  function scoreAccount(acct, cfg2) {
    const parts = [];
    for (const group of ["fit", "timing"]) {
      for (const [key, rule] of Object.entries(cfg2[group])) {
        const value = acct[key];
        let frac;
        if (typeof value === "boolean") frac = value ? 1 : 0;
        else frac = rule.full_at ? Math.max(0, Math.min(1, value / rule.full_at)) : 0;
        parts.push({ group, signal: key, value, points: round1(rule.weight * frac), max: rule.weight });
      }
    }
    const score = round1(parts.reduce((s, p) => s + p.points, 0));
    const tier = cfg2.suppress[acct.token] ? "Suppressed" : score >= cfg2.tiers.A ? "A" : score >= cfg2.tiers.B ? "B" : "C";
    return { score, tier, parts };
  }
  var ORDER = { A: 0, B: 1, C: 2, Suppressed: 3 };
  function rank(accounts, cfg2) {
    return accounts.map((a) => ({ ...a, ...scoreAccount(a, cfg2) })).sort((x, y) => ORDER[x.tier] - ORDER[y.tier] || y.score - x.score || x.name.localeCompare(y.name));
  }

  // web/src/main.ts
  var $ = (sel) => document.querySelector(sel);
  var esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  var pct = (x, d = 0) => x == null ? "\u2013" : `${(x * 100).toFixed(d)}%`;
  var LABELS = {
    frontline_share: "Frontline share of open roles",
    us_states: "US states hiring",
    us_share: "Share of roles in the US",
    open_roles: "Open roles",
    people_ops_openings: "People/HR openings",
    hr_systems_hire: "HR systems hire",
    finance_leader_hire: "Finance leader hire",
    frontline_manager_openings: "Frontline manager openings"
  };
  var FAMILY = {
    people_ops: "People ops",
    finance: "Finance",
    frontline: "Frontline",
    clinical_professional: "Clinical professional",
    corporate: "Corporate",
    not_a_role: "Not a role"
  };
  var data;
  var cfg;
  var selected = "";
  var familyFilter = "all";
  async function boot() {
    data = await (await fetch("data.json")).json();
    cfg = structuredClone(data.config);
    selected = data.accounts[0].token;
    window.addEventListener("hashchange", route);
    route();
  }
  function route() {
    const view = location.hash.replace("#", "") || "accounts";
    document.querySelectorAll("nav a").forEach((a) => a.setAttribute("aria-current", a.hash === `#${view}` ? "page" : "false"));
    const main = $("main");
    if (view === "scoring") main.innerHTML = scoringView();
    else if (view === "evaluation") main.innerHTML = evaluationView();
    else if (view === "method") main.innerHTML = methodView();
    else main.innerHTML = accountsView();
    bind(view);
  }
  function ranked() {
    return rank(data.accounts, cfg);
  }
  function tierBadge(t) {
    return `<span class="tier t-${t.toLowerCase()}">${t === "Suppressed" ? "Suppressed" : `Tier ${t}`}</span>`;
  }
  function accountsView() {
    const rows = ranked();
    const a = rows.find((r) => r.token === selected) ?? rows[0];
    return `
  <section class="split">
    <div class="pane">
      <header class="pane-head"><h1>Accounts</h1><p class="muted">${rows.length} employers ranked on fit and hiring signals. Select one for the call brief.</p></header>
      <div class="table-wrap"><table class="grid accounts">
        <thead><tr><th>Account</th><th>Tier</th><th class="num">Score</th><th class="num">Roles</th><th class="num">Frontline</th><th class="num">States</th></tr></thead>
        <tbody>${rows.map((r) => `
          <tr data-token="${r.token}" tabindex="0" aria-selected="${r.token === a.token}">
            <td><div class="name">${esc(r.name)}</div><div class="sub">${esc(r.industry.replace(" (approximate)", ""))}</div></td>
            <td>${tierBadge(r.tier)}</td><td class="num">${r.score.toFixed(1)}</td><td class="num">${r.open_roles}</td>
            <td class="num">${pct(r.frontline_share)}</td><td class="num">${r.us_states}</td></tr>`).join("")}
        </tbody></table></div>
    </div>
    <div class="pane detail">${detail(a)}</div>
  </section>`;
  }
  function detail(a) {
    const b = a.brief;
    const s = scoreAccount(a, cfg);
    const posts = a.postings.filter((p) => familyFilter === "all" || p.role_family === familyFilter);
    const families = Object.keys(FAMILY).filter((f) => a.postings.some((p) => p.role_family === f));
    return `
  <header class="pane-head">
    <div class="row"><h2>${esc(a.name)}</h2>${tierBadge(s.tier)}</div>
    <p class="muted">${esc(a.industry)} \xB7 ${a.open_roles} open roles \xB7 ${esc(a.snapshot)}</p>
    ${a.suppressed_reason ? `<p class="note warn">${esc(a.suppressed_reason)}</p>` : ""}
  </header>
  <div class="block"><h3>Why now</h3><ul class="plain">${b.why_now.map((w) => `<li>${esc(w.text)}${w.evidence.length ? `<div class="ev">${w.evidence.map((e) => `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>`).join("")}</div>` : ""}</li>`).join("") || "<li class='muted'>No hiring signal above threshold.</li>"}</ul></div>
  <div class="block two">
    <div><h3>Who to call</h3><ul class="plain">${b.who_to_call.map((w) => `<li><strong>${esc(w.persona)}</strong><div class="muted">${esc(w.reason)}</div></li>`).join("")}</ul></div>
    <div><h3>Opener</h3><p class="opener" id="opener">${esc(b.opener)}</p><button class="btn" id="copy">Copy opener</button></div>
  </div>
  <div class="block"><h3>Score: ${s.score.toFixed(1)} of 100</h3>
    <table class="grid compact"><thead><tr><th>Signal</th><th>Value</th><th class="num">Points</th><th>Of max</th></tr></thead><tbody>
    ${s.parts.map((p) => `<tr><td>${LABELS[p.signal] ?? p.signal}<span class="sub"> \xB7 ${p.group}</span></td><td>${typeof p.value === "boolean" ? p.value ? "Yes" : "No" : p.signal.endsWith("share") ? pct(p.value) : p.value}</td><td class="num">${p.points.toFixed(1)}</td><td><span class="bar"><span style="width:${p.max ? p.points / p.max * 100 : 0}%"></span></span> ${p.max}</td></tr>`).join("")}
    </tbody></table></div>
  <div class="block"><h3>Discovery questions</h3><ol>${b.discovery_questions.map((q) => `<li>${esc(q)}</li>`).join("")}</ol></div>
  <div class="block"><h3>Caveats</h3><ul class="caveats">${b.caveats.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></div>
  <div class="block"><div class="row between"><h3>Postings (${posts.length})</h3>
    <label class="inline">Role family <select id="fam"><option value="all">All</option>${families.map((f) => `<option value="${f}" ${f === familyFilter ? "selected" : ""}>${FAMILY[f]}</option>`).join("")}</select></label></div>
    <div class="table-wrap"><table class="grid compact"><thead><tr><th>Title</th><th>Family</th><th>Seniority</th><th>Rule</th></tr></thead><tbody>
    ${posts.map((p) => `<tr><td><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title)}</a><div class="sub">${esc(p.locations)}</div></td><td>${FAMILY[p.role_family]}</td><td>${p.seniority}</td><td class="sub">${esc(p.why.role_family)}</td></tr>`).join("")}
    </tbody></table></div></div>`;
  }
  function scoringView() {
    const rows = ranked();
    const base = rank(data.accounts, data.config).map((r) => r.token);
    const slider = (group, key) => {
      const r = cfg[group][key];
      return `<label class="slider"><span>${LABELS[key]}</span><input type="range" min="0" max="40" step="1" value="${r.weight}" data-group="${group}" data-key="${key}"><output>${r.weight}</output></label>`;
    };
    return `
  <section class="pane">
    <header class="pane-head"><h1>Scoring</h1><p class="muted">Weights are a seller's judgment, not fitted to won deals. Move them to see how the ranking shifts. Nothing is saved.</p></header>
    <div class="split even">
      <div>
        <h3>Fit</h3>${Object.keys(cfg.fit).map((k) => slider("fit", k)).join("")}
        <h3>Timing</h3>${Object.keys(cfg.timing).map((k) => slider("timing", k)).join("")}
        <h3>Tier cut-offs</h3>
        <label class="slider"><span>Tier A at</span><input type="range" min="10" max="100" value="${cfg.tiers.A}" data-tier="A"><output>${cfg.tiers.A}</output></label>
        <label class="slider"><span>Tier B at</span><input type="range" min="0" max="90" value="${cfg.tiers.B}" data-tier="B"><output>${cfg.tiers.B}</output></label>
        <button class="btn" id="reset">Reset to defaults</button>
      </div>
      <div><table class="grid"><thead><tr><th>#</th><th>Account</th><th>Tier</th><th class="num">Score</th><th class="num">Moved</th></tr></thead><tbody>
      ${rows.map((r, i) => {
      const d = base.indexOf(r.token) - i;
      return `<tr><td>${i + 1}</td><td>${esc(r.name)}</td><td>${tierBadge(r.tier)}</td><td class="num">${r.score.toFixed(1)}</td><td class="num ${d > 0 ? "up" : d < 0 ? "down" : ""}">${d > 0 ? `\u25B2 ${d}` : d < 0 ? `\u25BC ${-d}` : "\u2013"}</td></tr>`;
    }).join("")}
      </tbody></table></div>
    </div>
  </section>`;
  }
  function metricRow(label, r, note) {
    return `<tr><td><strong>${label}</strong><div class="sub">${note}</div></td><td class="num">${r.role_family.n}</td><td class="num">${pct(r.role_family.accuracy, 1)}</td><td class="num">${r.role_family.macro_f1.toFixed(3)}</td><td class="num">${pct(r.seniority.accuracy, 1)}</td></tr>`;
  }
  function evaluationView() {
    const R = data.reports;
    const first = R["classifier-dev-first-run.json"].dev;
    const both = R["classifier-dev-and-seen-test.json"];
    const blind = R["classifier-blind.json"].blind;
    const cov = R["coverage.json"];
    return `
  <section class="pane narrow">
    <header class="pane-head"><h1>Evaluation</h1><p class="muted">How well the title classifier labels role family and seniority, against labels written by hand before scoring. Labels were written by the builder.</p></header>
    <table class="grid"><thead><tr><th>Set</th><th class="num">Titles</th><th class="num">Family accuracy</th><th class="num">Family macro F1</th><th class="num">Seniority accuracy</th></tr></thead><tbody>
      ${metricRow("Development, first run", first, "8 companies. Rules written after reading these titles.")}
      ${metricRow("Development, after tuning", both.dev, "Same 8 companies, after fixing 8 errors.")}
      ${metricRow("Company hold-out", both.test, "4 companies split off by hash before rules existed, but their titles were read while labelling. Not blind.")}
      ${metricRow("Blind hold-out", blind, "5 new companies in new industries, collected after the rules were frozen. Run once.")}
    </tbody></table>
    <p class="note">The drop from 100% to ${pct(blind.role_family.accuracy, 1)} is the finding. Keyword rules cover the vocabulary they were written against; dentistry, trades and hospitality titles fell through to the default class.</p>
    <h3>A drift alarm that needs no labels</h3>
    <table class="grid"><thead><tr><th>Set</th><th class="num">Titles hitting the default rule</th><th class="num">Accuracy when a rule fired</th><th class="num">Accuracy when it defaulted</th></tr></thead><tbody>
      ${["dev", "seen_test", "blind"].map((k) => `<tr><td>${{ dev: "Development", seen_test: "Company hold-out", blind: "Blind hold-out" }[k]}</td><td class="num">${pct(cov[k].default_rule_rate)}</td><td class="num">${pct(cov[k].accuracy_when_rule_fired)} <span class="sub">(${cov[k].rule_fired})</span></td><td class="num">${pct(cov[k].accuracy_when_default)} <span class="sub">(${cov[k].defaulted})</span></td></tr>`).join("")}
    </tbody></table>
    <p class="note">When a specific rule fires, accuracy held at ${pct(cov.blind.accuracy_when_rule_fired)} on the blind set. Watching the default-rule rate on each new board flags the problem without any labels.</p>
    <h3>Blind set, per class</h3>
    <table class="grid compact"><thead><tr><th>Role family</th><th class="num">Titles</th><th class="num">Precision</th><th class="num">Recall</th></tr></thead><tbody>
      ${Object.entries(blind.role_family.per_class).filter(([, v]) => v.support).map(([k, v]) => `<tr><td>${FAMILY[k]}</td><td class="num">${v.support}</td><td class="num">${pct(v.precision)}</td><td class="num">${pct(v.recall)}</td></tr>`).join("")}
    </tbody></table>
    <h3>Claude engine</h3><p>Not run. The structured-output engine in <code>signaldesk/llm.py</code> runs against the same blind set with <code>python -m signaldesk eval --engine claude</code> when an API key is set. No number is reported until it has run.</p>
    <h3>Blind set errors (${blind.errors.length})</h3>
    <div class="table-wrap"><table class="grid compact"><thead><tr><th>Title</th><th>Expected</th><th>Predicted</th></tr></thead><tbody>
      ${blind.errors.map((e) => `<tr><td>${esc(e.title)}<div class="sub">${esc(e.company)}</div></td><td>${FAMILY[e.expected[0]]}, ${e.expected[1]}</td><td>${FAMILY[e.predicted[0]]}, ${e.predicted[1]}</td></tr>`).join("")}
    </tbody></table></div>
  </section>`;
  }
  function methodView() {
    return `
  <section class="pane narrow">
    <header class="pane-head"><h1>Method</h1></header>
    <ol class="steps">
      <li><strong>Collect.</strong> Public Greenhouse job boards for 12 employers, captured through a fetch service. Snapshots are dated below and are not live.</li>
      <li><strong>Normalize.</strong> Each title gets a role family and seniority from ordered rules, with the rule that fired kept for review. Locations are parsed into US states.</li>
      <li><strong>Aggregate.</strong> SQLite rolls postings up into account signals: frontline share, states, People and finance hires, HR systems work.</li>
      <li><strong>Score.</strong> A weighted, capped score with every point traced to a signal. Competitors are suppressed.</li>
      <li><strong>Brief.</strong> Why now, who to call, an opener and caveats, each claim linked to a posting.</li>
    </ol>
    <h3>Data</h3>
    <table class="grid compact"><thead><tr><th>Employer</th><th>Industry (approximate)</th><th class="num">Postings</th><th>Snapshot</th></tr></thead><tbody>
      ${data.manifest.map((m) => `<tr><td><a href="${esc(m.source_url)}" target="_blank" rel="noopener">${esc(m.company_name)}</a></td><td>${esc(m.industry.replace(" (approximate)", ""))}</td><td class="num">${m.jobs}</td><td class="sub">${esc(m.retrieved_note)}</td></tr>`).join("")}
    </tbody></table>
    <p class="note">Real: the postings and their links. Simulated: nothing. Not yet run: the Claude classifier. Not validated: the scoring weights, which need closed-won outcomes to fit.</p>
  </section>`;
  }
  function bind(view) {
    if (view === "accounts" || !["scoring", "evaluation", "method"].includes(view)) {
      document.querySelectorAll("tr[data-token]").forEach((tr) => {
        const pick = () => {
          selected = tr.dataset.token;
          familyFilter = "all";
          route();
        };
        tr.addEventListener("click", pick);
        tr.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            pick();
          }
        });
      });
      $("#fam")?.addEventListener("change", (e) => {
        familyFilter = e.target.value;
        route();
      });
      $("#copy")?.addEventListener("click", async (e) => {
        const btn = e.target;
        try {
          await navigator.clipboard.writeText($("#opener").textContent ?? "");
          btn.textContent = "Copied";
        } catch {
          btn.textContent = "Copy failed";
        }
      });
    }
    if (view === "scoring") {
      document.querySelectorAll("input[type=range]").forEach((inp) => inp.addEventListener("input", () => {
        const v = Number(inp.value);
        if (inp.dataset.tier) cfg.tiers[inp.dataset.tier] = v;
        else cfg[inp.dataset.group][inp.dataset.key].weight = v;
        const pos = inp.selectionStart;
        route();
        const again = document.querySelector(inp.dataset.tier ? `input[data-tier="${inp.dataset.tier}"]` : `input[data-key="${inp.dataset.key}"]`);
        again?.focus();
        void pos;
      }));
      $("#reset").addEventListener("click", () => {
        cfg = structuredClone(data.config);
        route();
      });
    }
  }
  boot().catch((err) => {
    $("main").innerHTML = `<p class="note warn">Could not load data.json: ${esc(err)}</p>`;
  });
})();
