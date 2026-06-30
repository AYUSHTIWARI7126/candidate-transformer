# Multi-Source Candidate Data Transformer

![Tests](https://github.com/AYUSHTIWARI7126/candidate-transformer/actions/workflows/tests.yml/badge.svg)

Built by **Ayush Tiwari** (ayushtiwari61912@gmail.com) for the Eightfold Engineering Intern (Jul–Dec 2026) assignment.

Transforms messy, multi-source candidate data — a structured recruiter CSV and an unstructured resume PDF — into one clean, canonical, explainable JSON profile per candidate.

The core design thesis: **wrong-but-confident is worse than honestly-empty.** Every architectural decision in this project follows from that single sentence.

---

## Architecture

```
Input (CSV / PDF)
      │
      ▼
  Parser            — extracts raw fields per source, never crashes
      │
      ▼
  Normalizer         — phone (E.164), email, date (YYYY-MM), skills, country
      │
      ▼
  Canonical Mapper    — translates source field names -> canonical schema
      │
      ▼
  Merge Engine        — deterministic conflict resolution across sources
      │
      ▼
  Confidence Calculator — per-field + overall confidence scoring
      │
      ▼
  Provenance Builder   — records source/method/transformation per field
      │
      ▼
  Projection Engine     — runtime-configurable output shaping
      │
      ▼
  Validation           — schema correctness, helpful errors
      │
      ▼
  Output JSON
```

**The one architectural decision everything else hangs on:** the internal `CanonicalRecord` (built once, by merging and normalizing) is completely separate from the output projection. The projection engine reads the record but never mutates it — the same record can be projected through any number of different runtime configs and always produce the same internal data, shaped differently. See `src/projection/engine.py`.

![Architecture diagram](docs/architecture.svg)

*(Regenerate with `python scripts/generate_architecture_diagram.py` if the pipeline stages change.)*

### Module responsibilities

| Module | Responsibility |
|---|---|
| `src/schema/canonical.py` | The internal data model — `CanonicalRecord`, `FieldValue`, etc. |
| `src/parsers/` | Read CSV/PDF, extract raw fields, never raise |
| `src/normalizers/` | Pure functions: raw string -> canonical value |
| `src/mapper/` | Translate each source's field names into canonical names |
| `src/merger/` | Deterministic conflict resolution across sources |
| `src/confidence/` | Per-field and overall confidence scoring |
| `src/provenance/` | Per-field "where did this come from" metadata |
| `src/projection/` | Runtime-configurable output shaping |
| `src/validation/` | Output schema validation |
| `main.py` | CLI orchestration only — no business logic |

---

## Installation

Requires Python 3.11+.

```bash
git clone https://github.com/AYUSHTIWARI7126/candidate-transformer.git
cd candidate-transformer
pip install -r requirements.txt
```

---

## Running

```bash
# Default schema, both sources
python main.py --csv samples/recruiter.csv --resume samples/resume.pdf

# Custom output config
python main.py --csv samples/recruiter.csv --resume samples/resume.pdf --config config/example_custom.json

# Write to a file instead of stdout
python main.py --csv samples/recruiter.csv --resume samples/resume.pdf --output output/result.json

# Single source is fine too — the other is just treated as absent
python main.py --csv samples/recruiter.csv
python main.py --resume samples/resume.pdf
```

### Regenerating the sample resume

`samples/resume.pdf` is generated, not hand-made. To regenerate it:

```bash
python scripts/generate_sample_resume.py
```

---

## Example input

`samples/recruiter.csv`:
```csv
name,email,phone,current_company,title
Priya Sharma,priya.sharma@example.com,(415) 555-0182,Nimbus Analytics,Backend Engineer
```

`samples/resume.pdf` (rendered text):
```
Priya Sharma
Senior Backend Engineer
priya.sharma@example.com | +1 415 555 0182 | linkedin.com/in/priyasharma
github.com/priyasharma-dev

Experience
Backend Engineer, Nimbus Analytics — Jan 2022 to Present
Built and maintained the candidate matching service handling 2M+ requests/day.

Software Engineer, Brightline Systems — Jun 2019 to Dec 2021
Owned the payments reconciliation pipeline across three regions.

Education
B.Tech in Computer Science, Indian Institute of Technology, Bombay — 2019

Skills
Python, JS, Node.js, PostgreSQL, AWS, Docker, ML, React.js
```

## Example output (default config)

```json
{
  "candidate_id": "6cd1cf87520cfbc7",
  "full_name": "Priya Sharma",
  "emails": ["priya.sharma@example.com"],
  "phones": ["+14155550182"],
  "location": { "city": null, "region": null, "country": null },
  "links": {
    "linkedin": "linkedin.com/in/priyasharma",
    "github": "github.com/priyasharma-dev",
    "portfolio": null,
    "other": []
  },
  "headline": "Senior Backend Engineer",
  "years_experience": 6.9,
  "skills": [
    { "name": "AWS", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "Docker", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "JavaScript", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "Machine Learning", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "Node.js", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "PostgreSQL", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "Python", "confidence": 0.95, "sources": ["resume_pdf"] },
    { "name": "React", "confidence": 0.95, "sources": ["resume_pdf"] }
  ],
  "experience": [
    {
      "company": "Nimbus Analytics",
      "title": "Backend Engineer",
      "start": "2022-01",
      "end": null,
      "is_current": true,
      "summary": "Built and maintained the candidate matching service handling 2M+ requests/day."
    },
    {
      "company": "Brightline Systems",
      "title": "Software Engineer",
      "start": "2019-06",
      "end": "2021-12",
      "is_current": false,
      "summary": "Owned the payments reconciliation pipeline across three regions."
    }
  ],
  "education": [
    {
      "institution": "Indian Institute of Technology",
      "degree": "B.Tech",
      "field": "Computer Science",
      "end_year": 2019
    }
  ],
  "provenance": [
    { "field": "full_name", "source": "resume_pdf", "method": "heuristic_extraction", "transformation": null, "confidence": 0.75 },
    { "field": "emails", "source": "recruiter_csv", "method": "direct_mapping", "transformation": "lowercase_trim", "confidence": 1.0 },
    { "field": "phones", "source": "resume_pdf", "method": "regex_extraction", "transformation": "e164_normalization", "confidence": 0.75 }
  ],
  "overall_confidence": 0.785
}
```

*(Full provenance list truncated above for readability — see `output/default_output.json` for the complete output.)*

### Notable thing this output demonstrates

The recruiter CSV lists the phone as `(415) 555-0182` — no country code. The resume lists it as `+1 415 555 0182` — explicit country code. The merge engine prefers the resume (higher source priority), **and** the phone normalizer correctly refuses to guess a country for the ambiguous CSV number rather than defaulting to an arbitrary region. The final output contains exactly one, correctly-normalized phone number: `+14155550182`.

The headline field also shows a real conflict resolved deterministically: CSV says "Backend Engineer", resume says "Senior Backend Engineer" — the resume wins per the documented source-priority rule, and the decision is logged.

## Example output (custom config)

Using `config/example_custom.json` (selects/renames a subset of fields, omits provenance, omits missing fields):

```json
{
  "full_name": "Priya Sharma",
  "primary_email": "priya.sharma@example.com",
  "primary_phone": "+14155550182",
  "skills": ["AWS", "Docker", "JavaScript", "Machine Learning", "Node.js", "PostgreSQL", "Python", "React"],
  "headline": "Senior Backend Engineer",
  "overall_confidence": 0.785
}
```

Same `CanonicalRecord`, completely different output shape, zero code changes — that's the whole point of the projection layer.

---

## Configuration

The runtime config (`--config path/to/config.json`) reshapes the **output only**. It never touches the internal canonical record.

```json
{
  "fields": [
    { "path": "full_name", "type": "string", "required": true },
    { "path": "emails[0]", "from": "primary_email", "type": "string", "required": true },
    { "path": "phones[0]", "from": "primary_phone", "type": "string", "normalize": "E164" },
    { "path": "skills[].name", "from": "skills", "type": "string[]" }
  ],
  "include_confidence": true,
  "include_provenance": false,
  "on_missing": "omit"
}
```

| Key | Meaning |
|---|---|
| `fields[].path` | Canonical path to read from (`full_name`, `emails[0]`, `skills[].name`) |
| `fields[].from` | Key to use in the output (rename) |
| `fields[].required` | If true and `on_missing="error"`, raises if absent |
| `fields[].normalize` | Override normalization for this field (currently: `E164`) |
| `include_confidence` | Include `overall_confidence` in output |
| `include_provenance` | Include the `provenance` array in output |
| `on_missing` | `"null"` (keep as null), `"omit"` (drop the key), or `"error"` (raise) |

Path syntax is intentionally minimal — `field`, `field[N]`, `field[].subattr` — rather than full JSONPath. A complete JSONPath implementation was considered and rejected as out of scope: the assignment's example config only needs these three patterns, and a hand-rolled regex resolver is something I can fully explain line by line, whereas pulling in a JSONPath library adds a dependency to audit for a problem this small.

---

## Design decisions

Full reasoning lives in the Stage 1 design PDF (`Ayush Tiwari_ayushtiwari61912@gmail.com_Eightfold.pdf`). Summary:

- **Source priority:** `resume_pdf > recruiter_csv`. A resume is self-authored by the candidate; recruiter data is third-party entered and more prone to truncation/typos.
- **Confidence formula:** `source_weight × completeness × extraction_quality`, fully documented in `src/confidence/calculator.py`. No black-box scoring — every number is traceable to a lookup table.
- **Skill canonicalization:** a deterministic alias table, not fuzzy matching. Fuzzy matching can map unrelated skills together ("Java" → "JavaScript"); a lookup table either knows a skill or honestly says it doesn't.
- **Phone normalization:** no arbitrary default region. An ambiguous local number with no country code normalizes to `None` rather than guessing — this was a real bug found during development (see below) and fixed by removing a hardcoded `"IN"` default that had nothing to do with the actual candidate.
- **Determinism:** every merge/dedup step sorts its output; no `random`, no wall-clock time used as a tiebreaker. The integration test suite includes an explicit determinism test (`test_repeated_runs_produce_identical_output`).

---

## Assumptions

- One candidate per pipeline run (a CSV with multiple rows only uses the first).
- Email is the most stable cross-source identifier and is used to derive `candidate_id`.
- `candidate_id` is a deterministic SHA-256 hash of the candidate's primary email (or full name, if no email is available), truncated to 16 hex characters — not a random UUID. Repeated runs over identical input always produce the identical candidate_id, which matters for idempotent reprocessing and for the determinism guarantee tested in `test_repeated_runs_produce_identical_output`.
- A resume section header ("Experience", "Skills", "Education") must appear on its own line for the PDF parser's section-splitting heuristic to find it.
- "Present"/"Current"/"Now"/"Ongoing" in a date field means an ongoing role, not a literal date.
- A year-only date (e.g. "2022") defaults its month to `01` and is flagged as lower-confidence (`month_was_inferred`).
- `years_experience` is computed by merging the candidate's experience date ranges (so concurrent/overlapping roles aren't double-counted) and summing the total months covered, divided by 12. **This is the one field in the whole pipeline that is intentionally not perfectly deterministic across calendar time** — a candidate whose most recent role says "Present" will show a slightly higher years_experience next year than this year, because the open-ended role's duration is measured against today's date. Every other field is fully deterministic regardless of when the pipeline runs; `calculate_years_experience` takes `today` as an explicit, overridable parameter specifically so this one time-dependent calculation stays isolated, testable, and easy to reason about rather than leaking wall-clock dependence into the rest of the pipeline.

---

## Limitations

- The resume parser uses heuristics (first non-blank line = name, section headers = literal known strings), not an NLP model. It works well on conventionally-formatted resumes and will under-extract on heavily stylized or multi-column resume layouts.
- Only two source types are implemented (CSV + PDF resume), per the assignment's "pick at least one from each group" minimum. ATS JSON, GitHub/LinkedIn API, and recruiter notes sources are not implemented — extending to them means adding one parser + one mapper function each; no other module changes.
- `location` (city/region/country) is part of the schema but no implemented source currently supplies it, so it's always null in this version. The normalizer (`src/normalizers/country.py`) is implemented and tested in isolation, ready for a source that provides it.
- Multiple CSV rows (batch mode) is out of scope; documented as a future improvement below.

---

## Testing

```bash
python -m pytest tests/ -v
```

92 tests across 6 files:

| File | Covers |
|---|---|
| `test_normalizers.py` | Phone, email, date, skills, country — including edge cases (ambiguous phone, malformed email, "Present" date, unknown skill, unresolvable country) |
| `test_parsers.py` | CSV and PDF parsing, including missing files and corrupted input |
| `test_merger.py` | Conflict resolution rules, multi-valued field unioning, a regression test for a provenance/dedup consistency bug found during development |
| `test_confidence.py` | Confidence formula behavior, bounds checking |
| `test_years_experience.py` | Date-range summation, overlap handling, missing/invalid date edge cases |
| `test_projection.py` | Default and custom projection, `on_missing` behavior, config validation |
| `test_validation.py` | Schema validation for both default and custom output shapes |
| `test_integration.py` | Full pipeline end-to-end through `main.run_pipeline`, including a determinism test and robustness tests for missing sources |

---

## A real bug found and fixed during development

While testing the merge engine against the sample data, the phone field initially returned **two** phone numbers for one candidate — `+14155550182` (correct, from the resume) and `+914155550182` (wrong, from the CSV). Both came from the literal same digits (`415 555 0182`); the second was wrong because `normalize_phone` had a hardcoded `default_region="IN"` used whenever no country code was present, which had nothing to do with this candidate.

The fix: removed the hardcoded default entirely. An ambiguous local number with no country code and no real evidence of the candidate's region now normalizes to `None` instead of guessing — directly enforcing the project's core thesis that an honest null beats a wrong-but-confident value. See `src/normalizers/phone.py`.

A second bug was found in the same testing pass: the provenance builder was, in one case, describing an experience entry from `recruiter_csv` that had actually been deduplicated away during the merge (the resume's matching entry won). Provenance must only describe what's actually in the final output — fixed by having the merge engine's internal helper functions (`_merge_skills`, `_merge_experience`, `_merge_education`) return the winning `FieldValue` objects directly, rather than just the raw merged entries, so the record and its provenance are built from the exact same source of truth. A regression test (`test_winning_values_match_record_exactly_for_experience`) guards against this recurring.

A third bug surfaced during external code review: every `SkillEntry.confidence` was hardcoded to `0.0` at the point of creation (in the canonical mapper and merge engine), while the *separate* `ProvenanceEntry` for the same skill correctly computed and stored a real confidence (e.g. `0.95`). The output therefore disagreed with itself — the same skill showed two different confidence numbers depending on which part of the JSON you looked at. The fix: confidence for a field should only ever be computed in one place. `build_provenance` is that place, and it now writes the calculated confidence back into the `SkillEntry` object itself (the exact same object the record holds — not a copy), so `record.skills[i].confidence` and its matching `provenance` entry can never drift apart again. See `src/provenance/builder.py`. A regression test (`test_skill_confidence_matches_its_own_provenance_entry`) guards against this recurring.

`years_experience` was also identified as a missing feature rather than a bug: the schema had the field, and the merged `experience` list already contains everything needed (start/end dates, `is_current`), but nothing computed it — it was always `null`. Added `src/derived/years_experience.py`, which sums the candidate's experience date ranges into total years, correctly merging any overlapping/concurrent roles so they aren't double-counted. This is the one field in the pipeline that is intentionally not perfectly deterministic across calendar time (an open-ended "Present" role's duration depends on today's date) — see the Assumptions section above for why that's handled deliberately rather than accidentally.

---

## Future improvements

- Add LinkedIn/GitHub API and ATS JSON source adapters (parser + mapper, no other changes needed).
- Batch mode: process a CSV of many candidates in one run.
- A `location` source (e.g. parsed from a recruiter notes free-text field) to populate the currently-always-null location fields.
- An exportable conflict/merge audit log (JSONL) for compliance review.
- Confidence calibration against a small set of gold-labeled candidate profiles, to validate the hand-tuned weights in `src/confidence/calculator.py` against real outcomes.
