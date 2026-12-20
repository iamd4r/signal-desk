# Signal Desk

Ranks employers for a payroll, HR and scheduling software seller from their public job postings, and writes a call brief where every claim links to the posting behind it.

**[Open the demo](https://iamd4r.github.io/signal-desk/)** · [Evaluation](#evaluation) · [Interview notes](#interview-notes) · [Setup](#setup)

## The problem

Reps who sell workforce software waste their best hours on accounts with no reason to buy this quarter. Hiring is one of the few public signals that maps straight to this product: a company opening 60 shift-based roles across five states will feel scheduling, time tracking and multi-state payroll pain soon. The work is turning messy job titles into signals a rep can trust, and being honest about when the parser is guessing.

## What it does

1. **Collects** public Greenhouse job boards (12 employers, 404 postings, captured Sept to Dec 2026).
2. **Normalizes** each title into a role family (frontline, clinical professional, people ops, finance, corporate, not a role) and a seniority level, and keeps the rule that fired.
3. **Aggregates** postings into account signals in SQLite: frontline share, US states hiring, People and finance leadership hires, HR systems work, frontline manager openings.
4. **Scores** each account on fit and timing with capped, named weights. Competitors are suppressed.
5. **Writes a brief**: why now (with links), who to call and why, an opener, discovery questions and caveats.

### 60-second walkthrough

- **Accounts:** select Veritas Veterinary Partners. The brief says 60 of 91 open roles are frontline across 5 states, links five of them, and suggests the VP of Operations first. Filter the postings table to Frontline to check the count yourself.
- **Scoring:** drag *Frontline share* to 0 and watch the retail and hospitality accounts fall. Reset restores the defaults. Nothing is saved.
- **Evaluation:** the classifier scores 100% on the companies it was written against and 53% on five companies from industries it never saw. The page explains why and shows a label-free alarm that catches it.

## Architecture

```
data/raw/*.tsv ──ingest.py──▶ SQLite (companies, postings, posting_states)
                                   │
                       classify.py (rules, explainable)   llm.py (Claude, strict schema, optional)
                                   │
                       signals.py ──▶ score.py (config/scoring.json) ──▶ brief.py
                                   │
                       __main__.py export ──▶ docs/data.json ──▶ docs/app.js (TypeScript, re-scores in browser)
```

| Part | Status |
| --- | --- |
| Job postings and their links | **Real.** Public Greenhouse boards captured through a fetch service. Titles, locations, dates and URLs only. |
| Title classifier (rules) | **Real and evaluated** on hand-labelled sets, including a blind set. |
| Title classifier (Claude) | **Not run.** Code and evaluation path exist; no number is reported until it runs with an API key. |
| Account scoring weights | **Judgment, not validated.** No win/loss outcomes exist for these accounts. See limitations. |
| Call briefs | **Generated from templates** over the signals. No LLM writes them, so nothing in a brief is invented. |
| CRM, sequencer, enrichment | **Not integrated.** Out of scope. |

## Data

| | |
| --- | --- |
| Source | Public Greenhouse job board API, one board per employer (`data/raw/manifest.json` lists each source URL) |
| Collected | 2026-12-20, through a web fetch service that returned stored copies dated 2026-09-29 to 2026-12-19 |
| Size | 12 employers, 404 postings (dev and company hold-out); 5 more employers, 74 postings (blind set) |
| Fields kept | Title, locations, last-updated date, posting URL. Descriptions were not stored. |
| Industries | Veterinary hospitals, hospice and home health, senior care, early education, test prep, retail, restaurants, cannabis logistics, security services, fintech, salon software, payroll software |

The direct API was blocked in the build environment, so boards were captured through a fetch service and every board was checked: parsed rows equal the board's own job count. Industry labels are approximate. Snapshots are not live; some roles will have closed.

## Evaluation

Every number below comes from `python -m signaldesk eval` and the JSON files in `reports/`. All labels were written by the builder, following [the labelling guide](docs/labelling-guide.md), before any rule was scored against them.

| Set | Titles | Role family accuracy | Role family macro F1 | Seniority accuracy |
| --- | ---: | ---: | ---: | ---: |
| Development, first run | 260 | 99.2% | 0.985 | 97.7% |
| Development, after fixing 8 errors | 260 | 100% | 1.000 | 100% |
| Company hold-out (4 companies, not blind) | 144 | 99.3% | 0.995 | 99.3% |
| **Blind hold-out (5 new companies, run once)** | **74** | **52.7%** | **0.401** | **97.3%** |

**How the sets were made.** The 12 original companies were split by SHA-256 of their board name into 8 development and 4 hold-out companies before any rule existed. But I read all 404 titles while labelling them, so the hold-out was not blind, and its 99% mostly measures my memory. To get an honest number I froze `classify.py` (its SHA-256 is in `reports/classifier-frozen.sha256` and a test fails if it changes), collected five new employers in industries the rules had never seen (dental clinics, home services, restaurants, senior living, retail), labelled them, and ran the classifier once.

**What failed.** Seniority held up (97%). Role family collapsed because keyword rules only know the vocabulary they were written against: dentists, hygienists, HVAC installers, baristas and key holders all fell through to the default class, *corporate*. The finding is the useful part, because it is how keyword enrichment fails in a real GTM stack.

**A drift alarm that needs no labels** (`reports/coverage.json`):

| Set | Titles hitting the default rule | Accuracy when a specific rule fired | Accuracy when it defaulted |
| --- | ---: | ---: | ---: |
| Development | 21% | 100% (206) | 100% (54) |
| Company hold-out | 10% | 100% (130) | 93% (14) |
| Blind hold-out | 53% | 94% (35) | 15% (39) |

When a specific rule fires, the label is usually right even on unseen industries. The default-rule rate jumps from 21% to 53% on the blind set, and it can be computed on any new board with no labels at all. In production that rate is the trigger to route titles to the Claude engine or to a human.

**Not yet measured.** The Claude engine (`python -m signaldesk eval --engine claude` with `ANTHROPIC_API_KEY` set) runs on the same blind set and writes `reports/classifier-blind-claude.json`. Because the blind set has now been used once, any new rules need a new blind set before their numbers mean anything.

## Business impact (illustrative estimate, not measured)

Assumptions: a rep spends 15 minutes researching an account before a first call; Signal Desk replaces that with a 3-minute review of the brief and its links; the rep researches 20 accounts a week. That would save about 4 hours a week per rep. None of these inputs were measured. The value of better targeting (more meetings per call) depends on win/loss data this project does not have.

## Design decisions

- **Rules first, model second.** Rules are free, instant and explainable, and the coverage table shows exactly where they stop working. A model is the right tool for the long tail, not for every title.
- **Keep the rule that fired.** A rep or RevOps reviewer can see why a title was counted, and the default-rule rate becomes a monitor.
- **Product titles are not team titles.** "Principal Product Manager, Payroll Platform" is checked before the payroll keyword, so a payroll software company does not look like it is building a payroll team.
- **"Manager" is not always a manager.** Product, account, partner and program managers are individual contributors; supervisors and sous chefs manage people.
- **Briefs are templated.** Every sentence is computed from signals and every claim links to a posting, so a rep can verify it in one click.
- **Weights live in config.** `config/scoring.json` is the seller's hypothesis, editable without code, and the demo lets anyone change it live.

## Known limitations

- Titles only. Descriptions often say whether a role is hourly, how many sites are opening, or what HR system they use; none of that is read.
- Scoring weights are not validated. Fitting them needs closed-won and closed-lost outcomes by account; [Revenue Lab](https://github.com/iamd4r/revenue-lab) shows that method on simulated data.
- No company size data. Open-role counts are not normalized by headcount.
- Location parsing misses cities without a state (for example "Larkspur") and treats "Remote - California Preferred" as California.
- 17 employers is a demonstration, not a market. Greenhouse skews toward venture-backed and tech-adjacent employers.
- The builder wrote every label. A second labeller would give an agreement rate and catch my blind spots.

## Interview notes

**Why is your headline number 53%?** Because it is the honest one. The 99% hold-out score came from companies whose titles I had read while labelling. The blind set was collected after freezing the code and run once.

**Why not use an LLM for everything?** Cost and latency matter less here than auditability and drift. Rules are right 94% of the time when one fires, and the default-rule rate tells you which titles need a model. That routing is cheaper and easier to defend than a model call per title.

**How would you validate the scoring?** Join account scores at the time of first touch with opportunity outcomes from the CRM, then compare AUC and top-decile meeting rate against the current routing. Until then the weights are a documented hypothesis.

**What breaks in production?** Board formats change, titles drift by industry, and stale postings inflate counts. The coverage monitor, posting age and suppression lists address each.

**What would you build next?** Read descriptions for hourly pay and HR system mentions, add headcount from an enrichment provider to normalize hiring velocity, and run the Claude engine on the blind set with cost per title.

## Setup

Python 3.12+, standard library only.

```sh
python -m signaldesk build          # ranked accounts
python -m signaldesk brief nabis    # one call brief as JSON
python -m signaldesk eval           # all evaluation numbers
python -m signaldesk export         # rebuild docs/data.json for the demo
python -m unittest discover -v      # Python tests
```

Front end (TypeScript, built to `docs/app.js`):

```sh
npm install
npm run build && npm run typecheck
npm install --no-save jsdom@26.1.0 && npm test
```

Optional Claude engine: set `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`, then run `python -m signaldesk eval --engine claude`.

---
Built by Dar Leslie · [github.com/iamd4r](https://github.com/iamd4r)
