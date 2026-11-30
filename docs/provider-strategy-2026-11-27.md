# Provider and pipeline stabilisation for the country testing phase

**Date:** 2026-11-27. **Status:** proposal for owner decision. **Scope:**
Qwen3.5-9B, Qwen3.5-27B, MinerU on Modal, identifying data, parallel
processing. Prices and provider catalogues were checked on 2026-11-27 and move
weekly; treat every number as dated evidence, not a contract.

## Bottom line

1. **Cost is not the constraint.** At the measured 24k input and 2.1k output
   tokens per card pair, hosted 9B costs about **$2.7 per 1,000 cards** and
   hosted 27B about **$3.5 to $12 per 1,000 cards**. A self-hosted Modal 9B box costs
   roughly **$7 to $40 per 1,000 cards** once cold starts and idle time are counted.
   Choose on consistency, privacy and latency; not on token price.
2. **Pin OpenRouter now.** The current route lets OpenRouter choose any provider
   for `qwen/qwen3.5-9b` and `qwen/qwen3.5-27b`. Pin the 9B to **DeepInfra bf16**
   and the 27B to **DeepInfra fp8**, require ZDR, and disable thinking where it
   is not earning its latency. This removes provider roulette without a new
   contract.
3. **Then open one direct account.** DeepInfra is the simplest: ZDR, bf16 9B,
   fp8 27B, 200 concurrent requests per model, US processing. Alibaba Cloud is
   the price/latency alternative for 27B, with a residency caveat. Fireworks or
   Azure only if procurement or a funder requires a larger compliance package.
4. **Keep identifying data off the hosted route.** The `general_demographic`
   crop contains name, NIL, phone, birth year, district, locality, reference
   person and facility. Route that block (and any back-page header block that
   carries a name or ID) to the self-hosted 9B on Modal, pinned to an EU region.
   Keep the clinical blocks on the ZDR hosted route. This is the smallest change
   that removes direct PII egress without rebuilding the pipeline.
5. **MinerU belongs on its own Modal app, not the 9B box.** A separate L4 app
   scales independently, costs about $0.80/h warm, and stops the table reader and
   the VLM competing for one GPU. Fix the proxy's single reader lock so table
   crops can run in parallel.
6. **Run the demographics comparison before choosing the PII reader.** MinerU
   read 11/11 identifier, number and date values across three cards against the
   routed pipeline's 9/11, but it drifts on names and locations and has no
   confidence. The 9B is the opposite. The experiment is small (7 cards × 3
   repeats × 4 readers) and decides the route on evidence rather than intuition.

---

## 1. What the pipeline does now

| | Front | Back |
|---|---|---|
| Blocks with pairs | 8 | 20 |
| VLM/table calls (approx.) | 8 | 20 |
| Measured input tokens | 11,384 | 12,848 |
| Measured output tokens | 838 to 944 | 1,170 to 1,268 |
| Measured cost at current routes | $0.0035 | $0.0041 |
| Current wall time (local dev) | ~10 s | ~31 s |

Routing (`countries/mozambique/routing.yaml`): 8B for most VLM blocks, 9B as the
fallback, MinerU for `def_exam`, `nerve_assessment` and the visit nerve/def-exam
tables, 9B for the treatment grid. The 8B group runs four calls in parallel;
the MinerU group two; the 9B/27B groups one. Groups run concurrently, so a card
has about six calls in flight.

What is not pinned today:

- **Provider.** OpenRouter chooses the upstream route per request and may change
  it between calls, cards and days. The 27B has been observed to queue under
  concurrent load; the 9B has thinking on unless a profile explicitly turns it
  off.
- **Thinking.** `or-qwen35-9b-v1` has no `enable_thinking: false`. The measured
  9B thinking path used 402 output tokens and 12.4 s per block against the 8B's
  82 tokens and 4.3 s. The 27B with default settings has run to 559 s on one
  card.
- **Model snapshot and quantisation.** The model id is stable; the served
  snapshot, provider and precision are not recorded on the block run.
- **Image size.** Crops are OCR-preprocessed and sometimes upscaled; providers
  apply their own image resizing. The same crop can become a different number of
  vision tokens at different providers.
- **Served-by evidence.** The ledger records the profile, not the provider,
  model version or request id that answered.

The Modal box (`deploy/modal_box.py`) is one L40S with three engines: vLLM
Qwen3.5-9B, MinerU's own 1.2B VLM and `mineru-api`. Cold start is 387 s;
`scaledown_window=300`; `max_containers=1`; `max_inputs=8`. The proxy holds one
asyncio lock for the reader clients, so MinerU calls serialise inside the
container even when the pipeline asks for two in parallel. The 9B is left to
vLLM continuous batching.

The worker (`server/worker.py`) runs one job at a time per process. Postgres
`FOR UPDATE SKIP LOCKED` already allows a second worker process; the VPS runs
one. With two ARM vCPUs, alignment and OpenCV are the CPU cost to watch before
adding workers.

---

## 2. Provider findings

### 2.1 Qwen3.5-9B

Qwen3.5-9B is a 9B dense, natively multimodal model: 262,144-token context,
image and video input, thinking on by default, 32×32 pixels per vision token,
default `max_pixels` 2,621,440. It is Apache-2.0.

| Provider / route | Input $/1M | Output $/1M | Precision | ZDR on OpenRouter | Region | Limits | Use |
|---|---:|---:|---|---|---|---|---|
| **DeepInfra standard** | **0.10** | **0.15** | bf16 | Yes | US | 200 concurrent/model | **Primary.** Matches the Modal box precision. |
| DeepInfra flex | 0.08 | 0.12 | bf16 | Yes | US | 200 concurrent/model | Cheaper, lower service tier; for batch/backfill. |
| DeepInfra priority | 0.15 | 0.225 | bf16 | Yes | US | 200 concurrent/model | Latency-critical scans. |
| Together | 0.17 | 0.25 | FP8 | Yes | US/global | Dynamic per-model; no fixed RPM | Second source; FP8 differs from the box. |
| Parasail | 0.10 | 0.25 | bf16 | Yes | US | Not published | Third source; smaller provider. |
| PrimeIntellect | 0.06 | 0.088 | bf16 | Yes | Global | Not published | Benchmark only; no DPA/SLA assumed. |
| SiliconFlow | 0.10 | 0.15 | FP8 | **No** | CN/global | 262K | Skip for patient data. |
| Darkbloom | 0.08 | 0.13 | FP4 | **No** | Global | 262K | Skip: FP4 and no ZDR. |
| Alibaba Cloud Model Studio | 0.17 (third-party listing) | 0.25 | not stated | No | SG/global | 262K | **Unconfirmed**: the official Model Studio price page fetched on 2026-11-27 has no `qwen3.5-9b` row. Do not plan on it. |
| Azure AI Foundry | PTU-based | PTU-based | FP8/other | n/a | Global/EU/US zones | Enterprise | Procurement option; not simple per-token. |
| Modal self-host | L40S $1.95/h | — | bf16 | n/a | US/EU pin | One GPU | Privacy route for the identifying block. |

The important finding is not the cheapest row. It is that **DeepInfra bf16 is
the only ZDR 9B route that matches the precision of the Modal box**. If the
identifying block runs on the box and the clinical blocks run on a hosted 9B,
using bf16 on both sides keeps the model behaviour comparable. Together and
SiliconFlow serve FP8; Darkbloom serves FP4.

### 2.2 Qwen3.5-27B

Qwen3.5-27B is a 27.8B dense, natively multimodal model: 262,144-token context,
image and video input, thinking on by default, 32×32 pixels per vision token,
Apache-2.0. FP8 weights are published by Qwen and are the common serving form.

| Provider / route | Input $/1M | Output $/1M | Precision | ZDR | Region | Limits | Use |
|---|---:|---:|---|---|---|---|---|
| **DeepInfra fp8** | **0.26** | **2.60** | fp8 | **Yes** | US | 200 concurrent/model | **Only ZDR 27B route on OpenRouter.** Primary if ZDR is required. |
| Alibaba Cloud Singapore (International) | 0.30 | 2.40 | fp8 | No (30-day retention) | SG | 600 RPM / 1M TPM | Price/latency alternative; not ZDR. |
| Alibaba Cloud Frankfurt / Virginia | 0.086 | 0.688 | fp8 | No | "Global" scope | 600 RPM / 1M TPM | Cheapest 27B, but "Global" is **not** a residency guarantee. Confirm a regional deployment before treating it as EU/US processing. |
| Chutes TEE | 0.20 | 1.75 | fp8 | No content logging; TEE | Global/unknown | 262K | Privacy-first pilot; see §5. |
| AtlasCloud | 0.27 | 2.16 | not stated | No (7-day retention) | US | 262K | Skip: no GDPR/SOC2, 7-day retention. |
| Novita | 0.30 | 2.40 | fp8 | Not established | US/global | 262K | Skip for patient data until policy is verified. |
| Fireworks on-demand | H100 $8/h | — | fp8/bf16 | Yes (default) | US-only option | Dedicated GPU | Enterprise option; 27B is **not** serverless. |
| Azure Foundry (Fireworks) | PTU $1/h per PTU | — | fp8 | Yes | EU/US zones | Enterprise | Procurement option. |
| Modal self-host | A100 80GB $2.50/h | — | fp8/bf16 | n/a | US/EU pin | One GPU | Not cost-effective at pilot volume. |

The 27B is where provider choice matters most. It is the slow, reasoning-heavy
model and the one that queues. On OpenRouter, **DeepInfra is the only ZDR 27B
endpoint**. Alibaba is cheaper on output in Singapore and much cheaper on the
"Global" scope, but retains prompts for 30 days. Chutes is the only
confidential-compute option and is priced between the two.

### 2.3 What to pin in the request

OpenRouter accepts a `provider` object in the request body. The pipeline
currently sends only `usage` and `reasoning` in `extra_body`. Add:

```json
{
  "provider": {
    "order": ["DeepInfra"],
    "allow_fallbacks": true,
    "zdr": true,
    "data_collection": "deny",
    "require_parameters": true,
    "quantizations": ["bf16"]
  }
}
```

For the 27B, use `quantizations: ["fp8"]` and the same order. If
`allow_fallbacks` is true, OpenRouter will only fall back to another ZDR
endpoint; if none exists the request fails, which is the correct behaviour for
patient data. Do not silently fall back to a non-ZDR provider.

Record the answer. OpenRouter's response carries the model served and
usually the provider; the block run should store `served_by`, `model_served`,
`provider_request_id`, `image_px` and `retry_count`. Without that, a quality
change cannot be attributed to a provider, a snapshot or a prompt.

### 2.4 Parameters that must be explicit

| Parameter | What to set | Why |
|---|---|---|
| Thinking | 9B: `chat_template_kwargs: {"enable_thinking": false}` for blocks where thinking is not needed; 27B: `reasoning_effort: "low"` and `max_tokens: 2000` | 9B thinking is 402 output tokens and 12.4 s/block; 27B default can loop for 559 s. |
| Sampling | `temperature: 0`, `top_p: 1.0` | Greedy is the measured extraction setting; sampling adds run-to-run variance. |
| Output cap | 9B 1,500; 27B 2,000 | A cap turns a loop into a fallback, not a stuck card. |
| Image size | Pre-resize the crop so the long edge and total pixels are fixed; strip EXIF; JPEG q92 | Providers resize differently; fixed pixels make token counts and accuracy comparable. A 1500×800 crop is ~1,170 vision tokens at 32×32; a 2× upscale is ~4,700. |
| Model snapshot | Record `response.model`; alert when it changes | The id is stable; the served snapshot is not. |
| Timeout | 9B 45 s; 27B 90 s; MinerU 60 s wait then fallback | Bounds the queueing failure mode. |
| Seed | `seed: 42` where the provider supports it | A small consistency check; not a guarantee. |

Qwen's model card recommends `temperature=1.0, top_p=0.95, top_k=20,
presence_penalty=1.5` for thinking mode and `0.7/0.8` for instruct mode. Those
are generation defaults, not extraction settings. The measured extraction
result is greedy; keep it.

---

## 3. Recommended provider posture

### Phase 0: now, before the next country card (0 to 4 weeks)

- Pin OpenRouter: 9B → DeepInfra bf16; 27B → DeepInfra fp8; `zdr: true`,
  `data_collection: deny`.
- Add explicit thinking and output caps to every profile that can be reached by
  the router. The current `or-qwen35-9b-v1` fallback must not think by default.
- Log `served_by` and `model_served`.
- Keep the 8B where it wins (classification, skin, hand/feet, treatment); do not
  move everything to 9B for uniformity.
- Keep OpenRouter's Standard plan for now. It has no contractual SLA; Business
  adds workspaces and EU/US in-region routing, Enterprise adds SLAs and
  invoicing. Do not buy Enterprise before the direct-account comparison.

Expected effect: same or slightly better accuracy, fewer 12 to 30 s outliers from
provider queueing, and an evidence trail. Cost stays around $3 to $12 per 1,000
cards.

### Phase 1: country tests with real cards (1 to 2 months)

- Open a **direct DeepInfra account** with a DPA and ZDR. Move the 9B and 27B
  primary routes to it; keep OpenRouter as the fallback for availability.
- Open an **Alibaba Cloud Model Studio** account and run the 27B on the same
  cards in Singapore and, if a regional deployment is confirmed, in Frankfurt or
  Virginia. Compare latency, accuracy and cost on the same prompts.
- Move the identifying block to Modal (§5).
- Update the country data note and consent language before the first real card.
- Add two worker processes if the CPU measurement allows; otherwise one worker
  with more per-card parallelism.

Why direct: a DPA, a named region, a named retention period and a named
subprocessor list are what a country's legal or ethics contact will ask for.
OpenRouter is a useful router; it is not the contracting party for the
inference.

### Phase 2 — production agreement (after the test)

Choose one primary and one fallback:

| Option | Best for | Trade-off |
|---|---|---|
| **DeepInfra** | Simplest; ZDR; bf16 9B; fp8 27B; 200 concurrent; US | US processing only; no EU residency. |
| **Alibaba Cloud** | Price/latency; 600 RPM / 1M TPM; 27B at $0.30/$2.40 Singapore | 30-day retention; "Global" cheap tier is not residency; 9B availability unconfirmed. |
| **Fireworks** | Compliance package: ZDR default, SOC2/ISO 27001/27701/42001, HIPAA BAA, US-only region, dedicated 27B | 27B is dedicated GPU ($8/h H100), not per-token; overkill at pilot volume. |
| **Azure Foundry (Fireworks)** | Procurement through Microsoft; EU/US data zones; PTU | PTU pricing and setup; slow to change. |
| **Modal self-host** | Control; EU region; MinerU and PII block | Cold start, GPU ops, no per-token economy at low volume. |
| **Chutes TEE** | Confidential compute; no content logging; $0.20/$1.75 | No DPA/SLA found; attestation third-party incomplete; decentralized operators. |

The practical recommendation is **DeepInfra as primary, Alibaba as the 27B
price/latency comparison, Modal for MinerU and the PII block**. Add Fireworks or
Azure only when a country or funder requires their paper.

---

## 4. Parallel processing and latency

### 4.1 Where the time goes

| Stage | Current | Bottleneck |
|---|---|---|
| Upload → admission | CPU OpenCV | 2 vCPU; one worker |
| Alignment | CPU, per card | One worker; no overlap with model calls |
| VLM blocks | 4 parallel (8B), 1 (9B/27B) | Provider queueing; thinking tokens; no per-call timeout |
| Table blocks | 2 parallel requested | Proxy reader lock serialises inside the box |
| Tick strips, front | 2 parallel | Profile `parallel` setting |
| Tick strips, back | 2 parallel for reactions, then **sequential** for other groups | Code path in `ticks.read_ticks` |
| Card number | One call, after ticks | Serial tail |
| Cold start | 387 s | `scaledown_window=300`, one container |

### 4.2 Target

- **Two Modal apps.** `hanna-mineru` on an L4 (24 GB): `mineru-api` plus the
  1.2B VLM. `hanna-9b` on an L40S/A100: vLLM 9B. Independent scale-to-zero,
  independent warm state, no GPU contention. MinerU warm cost ~$0.80/h; 9B warm
  cost ~$1.95/h.
- **Two worker processes** on the VPS, if CPU permits. `SKIP LOCKED` already
  makes this safe; each process claims a different job. Measure alignment CPU
  before going to three.
- **Per-card cap.** Keep about 6 to 8 calls in flight: 4 to 6 VLM, 2 MinerU, 2 tick
  strips. Do not let a single card open 20 requests.
- **Parallel back ticks.** Put the `other_groups` in a `ThreadPoolExecutor` with
  a worker cap of 2 to 3. The reaction grid is already two calls.
- **Timeouts and fallback.** 9B 45 s, 27B 90 s, MinerU 60 s wait then fallback.
  A failed block is surfaced; a stuck block must not hold the card.
- **Warm window.** For a test session, set `scaledown_window=1800` and/or
  `min_containers=1` for the hours the country team is scanning. A four-hour
  L40S window costs about $7.80; an L4 window about $3.20. That is cheaper than
  a 6-minute cold start on the first scan.
- **Cache.** Hash the prompt, model settings and image bytes; reuse a block
  result on retry or a repeat scan. The `prompt_hash` already exists; the cache
  does not. This also makes reruns deterministic.

### 4.3 Expected latency

These are estimates from the current per-block times, to be measured after the
changes:

| Page | Current | Target (pinned provider, warm box, 6 to 8 parallel) |
|---|---|---|
| Front | ~10 s | 6 to 10 s |
| Back | ~31 s | 15 to 22 s |

The largest single win is not more parallelism. It is removing the 387 s cold
start and the 27B thinking tail. The second is fixing the MinerU reader lock so
the table group runs two at a time.

---

## 5. Identifying data

### 5.1 What leaves the server today

`general_demographic` is a single crop from `[15, 15]` to `[1472, 869]` on the
front card. It contains:

- patient name, NIL/patient id, previous patient id, HANNA case id;
- birth year or age, sex;
- phone number, reference person;
- district, locality, facility/village.

`clinical_history` starts at `[669, 853]`, so its top-left corner overlaps the
bottom of the demographic block. The back `visit_index` is the top strip
`[6, 6]` to `[2457, 159]`; whether it carries a name or ID depends on the back
template and must be checked visually. The rest of the blocks are clinical.

The current test server holds dummy cards and the capture screen says so. That
is the right default. It stops being true the moment a country sends five real
cards, which is exactly the next phase.

### 5.2 Legal context, briefly

Mozambique has **no comprehensive data-protection statute in force** as of
2026-11-27. A draft Personal Data Protection Bill was approved by the Council of
Ministers in March 2026 and is before the Assembly; the Electronic Transactions
Law (Law 3/2017) already requires notification to INTIC before processing
personal data and consent before transfer; the Malabo Convention contains an
automated-decision provision. For EU data subjects, GDPR applies. This is not
legal advice; the point is that "no law yet" is not "no obligation". A country's
ethics approval and its own consent language will matter more than the statute.

### 5.3 Options

| Option | What it means | Pros | Cons | Verdict |
|---|---|---|---|---|
| **A. Current: all crops to OpenRouter** | Every block, including demographics, goes to a hosted provider | Simplest; best accuracy; cheapest | PII leaves to a third party; provider and retention vary; no DPA unless Enterprise | Only for dummy cards |
| **B. Split the route** | Demographics (and any PII header) to self-hosted 9B on Modal EU; clinical blocks to ZDR hosted | Removes direct PII egress; same model family; modest cost; no pipeline rewrite | Modal is still a processor; cold start; the 9B must read PII; EU region pin costs 1.15 to 1.75× | **Recommended now** |
| **C. Redact before egress** | Mask name/phone/address in the image; extract PII locally; send the rest | Minimises data; keeps hosted accuracy for clinical blocks | Redaction errors; needs a local PII reader; two pipelines; review must rejoin | Field-level fallback |
| **D. TEE provider** | Chutes Qwen3.5-27B-TEE, or a private TEE deployment | Hardware isolation; no content logging; E2EE option | No DPA/SLA found; third-party attestation incomplete; fp8; decentralized operators | Pilot, not sole route |
| **E. Full self-host** | Both 9B and 27B on Modal EU, or on-prem | Strongest control | 27B needs A100 80GB; cold start; ops; cost; no per-token economy | If a country requires it |
| **F. On-device** | Qwen3.5-2B/4B on a clinic tablet for demographics | No egress | Accuracy unproven; device management; not ready | Future |

### 5.4 Recommendation

**B now, D as a pilot, E only if a country requires it.** Concretely:

1. Add a routing rule: `general_demographic` → `box-qwen35-9b-v1` (Modal),
   everything else → pinned DeepInfra/OpenRouter ZDR. If the back `visit_index`
   carries a name or ID, route it to the box too.
2. Pin the Modal app to `region="eu"` and `routing_region="eu-west"`. Keep
   request payloads under 2 MiB so synchronous payloads stay in the routing
   region; do not use spawned/async calls for images. Modal stores application
   logs in the US, so do not log prompts, responses or image bytes. The box
   already says "nothing is stored"; make the logging rule explicit.
3. Put a DPA and ZDR requirement in the DeepInfra/OpenRouter contract. For
   OpenRouter, use `zdr: true` and `data_collection: deny` per request; for
   DeepInfra direct, enable ZDR on the account.
4. Update the country data note: name the provider, the region, the retention
   period, the fact that the identifying block is processed on our own Modal
   deployment, and the deletion clock. The current note says "the model
   provider" generically; that is no longer enough once there are two paths.
5. Run the Chutes TEE pilot on dummy cards only, and verify
   `confidential_compute: true` from `GET /v1/models` and the evidence endpoint.
   Do not rely on the `-TEE` suffix.
6. Before the first real card: country consent, ethics approval if research,
   INTIC notification if applicable, and a named person responsible for data
   protection.

### 5.5 What not to do

- Do not send real cards through the cheapest gateway because it is $0.06/M.
  The saving is cents per card; the contract and retention risk is not.
- Do not rely on "the provider says zero retention" without checking the
  endpoint-level policy. OpenRouter classifies endpoints, not providers, and
  treats an unknown policy as retaining and training.
- Do not put patient images in Modal Volumes, logs or snapshots. Weights are
  fine; images are not.
- Do not use FP4 for the identifying block. The precision changes the answer on
  handwritten digits.

---

## 6. MinerU vs 9B on the identifying demographic block

### 6.1 What we already know

- MinerU read all 11 identifier, number and date values across form16, form19
  and form21; the routed pipeline read 9/11. Two of the pipeline's misses were
  suspect ground truth, not extraction errors.
- MinerU keeps printed label and handwritten value adjacent in a table, which is
  the mapping the VLM prompt has to infer. That is a structural advantage on
  names, IDs and dates.
- MinerU drifts on spelling (`Sledgehamme`, `Namgogetra`, `Na Cava`, `Gexo`) and
  has no confidence. Tick marks are inconsistent; a field whose value is a tick
  cannot be sourced from MinerU reliably.
- Both readers got the two disputed phone numbers wrong in the same way. Two
  readers only help where their failure modes differ.
- The 9B is better at canonical values and visual choices, but it can hallucinate
  a name or merge adjacent rows.

So the hypothesis is not "MinerU replaces the 9B". It is: **MinerU is the better
primary for printed labels and digits; the 9B is the better primary for names,
locations and visual fields; a disagreement between them is a useful review
flag.** The experiment should test that split.

### 6.2 Design

| Item | Value |
|---|---|
| Cards | The 7 dummy cards with ground truth (form16, 19, 21, 22, 23, 25, plus one more), then the first 5 country cards when available |
| Crop | The same aligned `general_demographic` raw colour crop, 1× and 2× |
| Readers | MinerU standard on Modal; 9B on Modal bf16 thinking off; 9B on DeepInfra bf16 thinking off; 27B low as a reference |
| Repeats | 3 per reader per card |
| Temperature | 0 for VLMs; MinerU deterministic |
| Ground truth | Existing sheet plus `_identifying` sidecar; disputed values adjudicated by the owner against the image |
| Output | JSON/CSV in `output/demographics_lab/`; one row per card × reader × repeat × field |

### 6.3 Metrics

| Metric | Why |
|---|---|
| Exact field accuracy | Overall |
| Digit error rate for NIL, phone, birth year | A single wrong digit is a wrong identifier |
| Character error rate for name, reference person, district, locality, village | Spelling drift matters for linkage and geocoding |
| Blank correctness | A confident blank on a filled field is the worst failure |
| Consistency | Share of fields identical across the 3 repeats |
| Latency p50/p95 | MinerU table parse vs VLM call |
| Cost per card | Minor at this volume, but record it |

### 6.4 Decision rule

- If MinerU's digit/ID accuracy is ≥ the 9B's and its name/location CER is within
  2 points, route demographics to MinerU and keep the 9B as a second reader for
  names and locations.
- If the 9B is clearly better on names/locations and MinerU is clearly better on
  digits, keep the 9B as primary and use MinerU as a numeric cross-check.
- If neither is reliable, keep the 9B and make every demographic field a
  blocking review item. Do not automate a guess.

### 6.5 Implementation

1. Add `read_demographic` to `core/readers.py`: call the same `/parse/mineru`
   transport on the raw crop, then parse label/value pairs from the HTML table.
   Reuse `LABELS` and `label_to_pair` from `tools/demographics_lab.py`; add
   normalisation for Portuguese accents and printed labels.
2. Extend `tools/demographics_lab.py` with `--reader mineru` and `--repeats 3`.
   Keep the existing `fields`, `labels`, `spatial`, `transcribe`, `rows` and
   `two_stage` strategies; add `mineru` as a reader, not a strategy.
3. Run 1× and 2×, because MinerU's table parser is sensitive to crop scale.
4. Score per field and per group; write a markdown table and a CSV.
5. Adjudicate the disputed fields with the owner; fix the ground truth before
   drawing conclusions.
6. Only then change the routing rule.

The run is small: 7 cards × 3 repeats × 4 readers ≈ 84 calls, well under $1 and
under two hours including adjudication.

---

## 7. Cost arithmetic

Measured per card pair: 24,232 input tokens, 2,100 output tokens.

| Route | Input $/1M | Output $/1M | Per card | Per 1,000 cards |
|---|---:|---:|---:|---:|
| 9B DeepInfra standard | 0.10 | 0.15 | $0.0027 | **$2.74** |
| 9B DeepInfra flex | 0.08 | 0.12 | $0.0022 | $2.19 |
| 9B Together | 0.17 | 0.25 | $0.0046 | $4.64 |
| 27B DeepInfra | 0.26 | 2.60 | $0.0118 | $11.76 |
| 27B Alibaba Singapore | 0.30 | 2.40 | $0.0123 | $12.31 |
| 27B Alibaba Global (≤128K) | 0.086 | 0.688 | $0.0035 | $3.53 |
| 27B Chutes TEE | 0.20 | 1.75 | $0.0085 | $8.52 |
| Modal 9B + MinerU, warm | L40S $1.95/h | — | $0.007 to $0.04 | $7 to $40 |
| Modal MinerU only, warm | L4 $0.80/h | — | $0.0003 to $0.0008 | $0.30 to $0.80 |

A mixed route that uses 27B for two blocks and 9B for the rest lands around
$0.005 to $0.008 per card, or **$5 to $8 per 1,000 cards**. At a country test of 500
cards, the API bill is a few dollars. The budget question is engineering time,
Modal warm time and contracts, not tokens.

---

## 8. Risks and open questions

- **Prices and catalogues move weekly.** Every figure here is dated 2026-11-27.
  Re-check before signing.
- **Alibaba 9B is unconfirmed.** The official Model Studio price page has no
  9B row; third-party trackers quote $0.17/$0.25. Do not build a route on it
  until the console shows the model.
- **Alibaba's cheap 27B is "Global" scope.** The Frankfurt/Virginia page lists
  $0.086/$0.688 under a Global deployment scope; that is not a residency
  guarantee. Singapore International is $0.30/$2.40. Confirm with Alibaba before
  treating either as EU/US processing.
- **ZDR lists change.** OpenRouter's ZDR endpoint list is the source of truth;
  an endpoint can drop off. The request will fail if no ZDR route remains, which
  is the right failure for patient data.
- **Provider snapshots change.** Record `response.model`; a dated snapshot is
  better than an undated alias if the provider exposes one.
- **Modal cold start.** 387 s is a product problem, not a footnote. Warm the box
  for test windows or the first scan of the day will look broken.
- **PII block overlap.** `clinical_history` overlaps the bottom of the
  demographic crop. Check visually whether the overlap carries a name, address
  or facility before declaring the clinical route PII-free.
- **The back header.** `visit_index` may carry a name or ID. Check the back
  template before routing it to the hosted provider.
- **No live tests were run for this note.** No API calls, no DPA review, no
  benchmark. The next step is to implement the pinning and run the demographics
  comparison.
- **Legal review.** The Mozambique data note needs a lawyer or the country's
  ethics contact, not an agent's summary.

## 9. Decisions needed from the owner

1. **US or EU processing for the clinical blocks?** DeepInfra is US; Modal can
   be EU at a 1.15 to 1.75× premium. If EU residency is required, the 27B options
   narrow to Modal self-host or a regional Alibaba/Fireworks contract.
2. **Is ZDR mandatory?** If yes, 27B is DeepInfra only on OpenRouter; Alibaba is
   out for real cards until it offers ZDR.
3. **Is a TEE acceptable for the pilot?** If yes, Chutes is worth a dummy-card
   trial; if no, skip it.
4. **How much warm Modal time per test day?** Four hours of L40S is about
   $7.80; an L4 is about $3.20. This is the price of no cold start.
5. **Which country is first, and what does its data note require?** That decides
   whether DeepInfra's DPA is enough or whether Fireworks/Azure paper is needed.

---

## Sources

- OpenRouter model and endpoint data: `https://openrouter.ai/api/v1/models`,
  `.../models/qwen/qwen3.5-9b/endpoints`, `.../qwen/qwen3.5-27b/endpoints`,
  `.../endpoints/zdr` (checked 2026-11-27).
- OpenRouter provider routing and ZDR:
  `https://openrouter.ai/docs/guides/routing/provider-selection`,
  `https://openrouter.ai/docs/guides/features/zdr`.
- DeepInfra Qwen3.5-9B: `https://deepinfra.com/Qwen/Qwen3.5-9B`; rate limits:
  `https://docs.deepinfra.com/account/rate-limits`.
- Alibaba Cloud Model Studio pricing:
  `https://www.alibabacloud.com/help/en/model-studio/model-pricing`;
  Qwen3.5-27B: `https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen3-5-27b`.
- Together AI Qwen3.5-9B: `https://www.together.ai/models/qwen3-5-9b`; rate
  limits: `https://docs.together.ai/docs/serverless/rate-limits`.
- Chutes Qwen3.5-27B-TEE: `https://chutes.ai/app/chute/chutes-qwen-qwen3-5-27b-tee`;
  TEE: `https://chutes.ai/tee`.
- Fireworks Qwen3.5-27B: `https://fireworks.ai/models/fireworks/qwen3p5-27b`;
  ZDR: `https://docs.fireworks.ai/guides/security_compliance/data_handling`.
- Modal pricing: `https://modal.com/pricing`; data residency:
  `https://modal.com/docs/guide/data-residency`; regions:
  `https://modal.com/docs/guide/region-selection`.
- Qwen3.5-9B model card: `https://huggingface.co/Qwen/Qwen3.5-9B`; vision token
  rules: `https://docs.qwencloud.com/developer-guides/multimodal/vision`.
- Mozambique data protection status: `https://dataprotection.gi/jurisdictions/mozambique/`;
  DLA Piper: `https://www.dlapiperdataprotection.com/?c=MZ`.
- Project evidence: `docs/evidence.md`, `docs/mineru-assessment.md`,
  `docs/modal-box-2026-11-01.md`, `docs/readers-comparison-2026-10-30.md`.

---

## 10. Addendum: Neuralwatt and the MinerU-first sequence (2026-11-27)

The owner added a provider account and narrowed the next experiment. This
section supersedes the experiment order in §6 and adds Neuralwatt to the
provider comparison.

### 10.1 Neuralwatt in the comparison

Neuralwatt is an OpenAI-compatible inference provider with an energy-based
price: pay-as-you-go is $10 per kWh of billed energy, and the effective price
is published as "price paid, last 7 days". The listed token price is a ceiling:
outside speed lanes, a request never costs more than its listed token price.
Subscriptions lower the $/kWh rate. The effective prices below are therefore
observed, not contracted.

| Model | Listed $/1M in / out | Effective last 7 days | Per 1,000 cards at effective | Context | Input | Notes |
|---|---:|---:|---:|---|---|---|
| **Qwen3.8-27B** | 0.45 / 3.20 | **0.074 / 0.53** | **$2.91** | 262K | text + image | FP8, MTP; reasoning `xhigh` / `medium` / `low` / `none`; default `xhigh` |
| **Qwen3.6-35B** | 0.29 / 1.15 | **0.045 / 0.18** | **$1.47** | 262K | text + image | 35B-A3B MoE; reasoning `high` / `none`; `-fast` pins thinking off |
| **Inkling 2 Mini** | 0.10 / 0.40 | no data yet | $3.26 at listed | 262K preview | text + image | 26.4B total / 5.4B effective; owner has access, preview limits still apply; 1M context on the model card |
| DeepSeek V4.1 Flash | 0.15 / 0.60 | 0.086 / 0.34 | $2.80 | 1M | text + image | Not an extraction target; reference point |

Comparison with the current routes:

- Qwen3.8-27B at Neuralwatt's effective rate is about **4× cheaper** than
  Qwen3.5-27B at DeepInfra ($2.91 against $11.76 per 1,000 cards). The model is
  newer; it still has to prove it is better on these cards.
- Qwen3.6-35B is the cheapest credible VLM in the comparison at **$1.47 per
  1,000 cards**. It is a 35B-A3B MoE, so it should be much faster than the dense
  27B. It is a serious candidate for the text blocks if its handwriting
  accuracy holds.
- Inkling 2 Mini at $3.26 per 1,000 cards sits between the 9B and the 27B. It
  ties Qwen3.8-27B on the Artificial Analysis Intelligence Index and is slightly
  ahead on the document-perception benchmarks in its model card, but it is
  English-centric and new. It is worth testing on Portuguese handwriting before
  trusting the benchmark.

**The caveat is data handling, not price.** Neuralwatt says it does not train on
API inputs or outputs and does not permanently store prompts or completions, but
conversation context and operational KV cache may be held in volatile memory for
up to 24 hours. Regional routing is currently disabled, and the subprocessor
list is global: Vultr, Nebius (EU/global), Parasail, Verda (Finland/EU), plus US
monitoring and analytics. That is not a ZDR commitment and not a region pin.
Treat Neuralwatt as a **clinical-block provider after a DPA conversation**, not
as a home for the identifying block.

| | Neuralwatt | DeepInfra | OpenRouter | Modal |
|---|---|---|---|---|
| Price model | Energy, effective ≤ listed | Per token | Per token, routed | Per GPU-second |
| ZDR | No, 24h volatile cache | Yes | Endpoint-dependent | No payload storage; logs in US |
| Region pin | No, routing disabled | US | EU/US on Business/Enterprise | Yes, EU/US |
| Concurrency | Plan/energy limits; check account | 200/model | Provider-dependent | One container/app |
| Best role | 3.8-27B / 3.6-35B / Inkling test | 9B/27B ZDR primary | Fallback and comparison | MinerU and PII block |

### 10.2 Revised sequence

**Stage 0: MinerU optimal on Modal.** Do this before any model comparison.
The table reader is the part with a known structural advantage and a known
operational problem (the single reader lock, one GPU shared with the 9B). A
model comparison run against a slow or serialised MinerU would measure the
wrong thing.

**Stage 1: demographic text-only comparison.** One crop, no tickboxes, the
fields the owner named: name, phone, district, locality, village/facility, age
or birth year, reference person. Add NIL as an optional identifier field if the
owner wants the case key in the same run.

**Stage 2: table and clinical-block provider comparison.** Only after Stage 0
and Stage 1. This is where Qwen3.8-27B, Qwen3.6-35B and Inkling 2 Mini compete
for the clinical blocks.

**Stage 3: route selection and data note.** Freeze the winner per block, update
the country note, then run the first real cards.

### 10.3 MinerU optimisation checklist

The target is not "MinerU runs". It is "MinerU returns the table, at a measured
latency, with several crops in flight, and its parser is trusted".

1. **Isolate the reader.** Run `hanna-mineru` on an L4, separate from the 9B.
   The 9B and MinerU's 1.2B VLM should not share one 48 GB card.
2. **Remove the serialisation.** The proxy's single asyncio reader lock is the
   first thing to fix. Use a client per request or a thread-safe pool. Measure
   1, 2, 4 and 8 simultaneous crops.
3. **Pin the engine.** `mineru-api` with the 1.2B VLM on vLLM, models preloaded,
   `--tier standard` for the clinical tables and `advanced` only where a table
   is classified as a chart. Record the exact version and flags.
4. **Table render, not an image.** Request markdown plus `middle_json`. Verify
   that a table crop comes back as an HTML table, not `![](images/...)`. Check
   `colspan`/`rowspan` and cell retention on form21, the hardest capture.
5. **Crop recipe.** Raw colour, no adaptive-threshold OCR preprocessing, white
   margin, upright orientation. Test 1× and 2× and a fixed long edge. The
   earlier finding stands: block crops beat the whole card for tables.
6. **Measure the knee.** For each concurrency level record p50/p95 latency,
   table-detection rate, cell accuracy, GPU utilisation and OOM. The best
   setting is the concurrency just below the knee, not the maximum.
7. **Make the parser total.** Handle HTML tables, LaTeX arrays, pipe tables and
   plain `label: value` lines. For the demographic crop, measure the label
   mapper separately from the OCR, so a mapper miss is not scored as a reader
   miss.
8. **Warm window.** Keep the L4 warm during a test session. A 387 s cold start
   is not a table-reader result.

First local pass (2026-11-27, MinerU 4.0.12 on CPU): raw colour beat 2× (100%
against 97.8% cells), and the concurrency knee was 2 for latency and 4 for
throughput. The second serialisation cause was `mineru-api --concurrency 1`, not
just the proxy lock. Numbers and commands are in
`docs/mineru-optimize-2026-11-27.md`; the Modal 4.1.3 box still needs the same
run.

### 10.4 Demographic text-only matrix

Fields, in the owner's order:

| Group | Fields | Scoring |
|---|---|---|
| Identity | patient name, NIL / patient id | CER and exact match for the name; digit error rate for NIL |
| Contact | phone number, reference person | digit error rate for phone; CER for the person |
| Location | district, locality, village/facility | exact match and CER; also canonical gazetteer match |
| Age | age or birth year | exact match; digit error rate |

No tickboxes, no sex, no visual fields. NIL is included because it is the case
key; report it separately as well as in the overall score, because a card may
not have one and a wrong NIL is a linkage failure, not just a field error.

Readers:

| Reader | Route | Why |
|---|---|---|
| MinerU standard | Modal L4 | The structural reader; labels and digits |
| Qwen3-VL-8B | OpenRouter | Current fast baseline |
| Qwen3.5-9B | OpenRouter or Modal | Current 9B |
| Qwen3.5-27B | DeepInfra / OpenRouter | Current 27B |
| Qwen3.8-27B | Neuralwatt | Newer dense 27B, effective $0.074/$0.53 |
| Qwen3.6-35B | Neuralwatt | 35B-A3B MoE, effective $0.045/$0.18 |
| Inkling 2 Mini | Neuralwatt (preview) or DeepInfra | New looped multimodal model |

**Tuning before comparison.** "Optimal parameters and prompts" needs a protocol,
or the comparison measures prompt luck. Use two cards for tuning and five for
the held-out run:

1. Tune each reader on form16 and form21 across the prompt variants already in
   `tools/demographics_lab.py` (`fields`, `labels` + spatial, `transcribe`,
   `rows`, `two_stage`) and the thinking settings the model supports (`none`,
   `low`, where available). For MinerU, tune crop scale and tier instead.
2. Pick one configuration per reader on the tuning cards.
3. Run that configuration three times on the five held-out cards.
4. Report both the tuning result and the held-out result. Do not report only
   the best tuning result.

Decoding: temperature 0, top_p 1.0, fixed output cap; record seed where the
provider supports it. For Inkling 2 Mini, use JSON mode if available and give
it a short system instruction; it is not a Qwen template.

**What "tuned" means here.** This is inference-configuration tuning, not weight
training. The levers, in order of effect on this task:

1. **Prompt shape.** The field list, the printed Portuguese labels, the spatial
   description of the crop, a transcribe-then-map two-stage prompt, row order,
   the JSON schema, and the instruction language. The existing
   `demographics_lab.py` variants are the starting set.
2. **Thinking.** Off, low, medium or high, plus an output budget. This changes
   latency and sometimes accuracy; it must be selected per model, not copied
   from the Qwen card.
3. **Image preprocessing.** Raw colour vs adaptive threshold, padding, 1× vs 2×,
   fixed long edge. The reader sees a different image even when the crop is the
   same.
4. **Decoding.** Temperature, top_p, top_k, repetition and presence penalties,
   max tokens, seed.
5. **Output contract.** Plain JSON, JSON mode, or a strict schema where the
   provider supports it.
6. **Provider and precision.** bf16, fp8 or fp4; the same weights at different
   precision are not the same experiment.

The model card and forum reports are priors for the first trial, not evidence
on HANNA's cards. A model card's recommended sampling is for general chat; the
extraction setting here is greedy. A forum prompt that works on a clean
document may fail on a phone photograph.

Weight tuning (LoRA) is a later option. It needs enough labelled cards to avoid
overfitting one country's handwriting, and it would have to be evaluated on a
held-out country. It is not part of this comparison.

**What "optimal" means.** The configuration with the best held-out field
accuracy, subject to three constraints: repeat consistency, a latency budget,
and cost. A configuration that wins by one field on one run and changes a digit
between repeats is not optimal.

**Consistency is a first-class metric.** Run each selected configuration three
times on the held-out cards. Report three counts per field:

- **stable-correct:** correct in all three runs;
- **unstable:** the answer changes between runs;
- **stable-wrong:** the same wrong answer in all three runs.

A high accuracy with a large unstable share is a model that will produce
different records from the same card. That matters more for a country test than
a one-point accuracy difference.

### 10.4a First demographic result (2026-11-27)

Seven cards, eight text fields, three repeats, Modal MinerU against the VLM
set. Full table and caveats in `docs/demographics-text-2026-11-27.md`.

- **Qwen3.6-35B fast (Neuralwatt)** is the best throughput/accuracy balance:
  90.5% canonical, 3.5 s p50, 5.2 s p95, no blanks. Its exact score is 81.0%
  because it produces spelling variants on names and places.
- **Qwen3.5-9B on the box** is the self-hosted PII candidate: 90.0% canonical,
  88.0% exact, no blanks, 4.5 s p50, 6.6 s p95, 38/42 stable. It beats the
  OpenRouter 9B on both scoreboards.
- **Qwen3.5-9B OpenRouter** is the hosted fallback: 88.1% canonical, 85.7%
  exact, 3.1 s p50, but three blanks. `reasoning_effort: low` returned empty
  content on every call; keep thinking off.
- **Inkling 2 Mini** matches the 9B on canonical (88.1%) but has a 25.2 s p95
  and a preview label.
- **Qwen3.5-27B** is card-sensitive: 93% canonical on the five held-out cards,
  69% on form16 and form21.
- **MinerU** is 83.3% canonical, 76.2% exact and 23.1% digit error. It reads
  village names perfectly (15/15) but is not the primary text reader.
- **Qwen3.8-27B** is not better here: 83.3% canonical on Neuralwatt, 81.0% on
  OpenRouter. The newer model is not automatically better on handwritten
  Portuguese fields.
- **Qwen3-VL-8B** is 83.3% canonical, 78.6% exact. Self-hosting it for
  demographics is not supported by accuracy alone; a PII or offline requirement
  would have to decide it.

**Whole-job box, seven cards at once.** The real `run_card` pipeline on one
L40S with 9B and MinerU: all seven cards launched together completed in
**55.7 s** at **94.61%** mean accuracy, no failures. A 2 s stagger completed the
batch in **37.3 s** at **94.90%**. Single card was 17.6 s. This is the
whole-job evidence, not a block benchmark. Full report:
`docs/full-extract-box-2026-11-27.md`.

### 10.5 What changes in the recommendation

- Neuralwatt becomes a **test arm and a candidate for the clinical blocks**, not
  the PII route. Its effective prices are the strongest in the comparison, but
  the data-handling terms are not yet strong enough for identifying data.
- If Qwen3.8-27B or Qwen3.6-35B wins the text-block comparison, it can replace
  Qwen3.5-27B and cut both cost and latency. That is a better outcome than
  negotiating a 3.5-27B contract first.
- **Newer is not automatically better on this task.** The project's own one-card
  evidence has Qwen3.5-27B at low reasoning scoring 48/49 (98.0%) on form16,
  Qwen3.8-27B tuned at 47/49 (95.9%), and Qwen3.8-27B at default settings at
  33/52 (63.5%) because it spent its output budget before returning JSON. The
  last number is a configuration failure, not a model failure, and it is why the
  tuning step exists. Qwen3.8 is newer and stronger on general vision and
  reasoning benchmarks, but a handwritten clinic card is a different task.
- If the 8B is consistently the best demographic reader, **self-host it**. The
  hosted 8B is the most expensive route per card ($0.25/$0.75 per 1M, about
  $7.6 per 1,000 cards), and it is the one block that carries PII. A bf16 8B on
  Modal would remove that egress and may be cheaper at test volume. The same
  comparison has to show it beats the 9B, 27B and Inkling first.
- Inkling 2 Mini is a serious VLM candidate, not a side note. The owner already
  has access; the preview label still means lower limits and possible changes.
  Compare it before committing the roadmap to the Qwen family.
- **If the box is standing, run the whole job through it.** 9B for every visual
  block plus MinerU for the tables measured 189/199 = 95.0% on four cards at
  21.7 s/card, equal to the routed pipeline at about one-third of the latency.
  That makes the L40S a whole-job box, not a PII sidecar. The 27B's five-point
  clinical-history advantage does not justify a second GPU; the 36B cannot fit.
- **MinerU alone fits an L4.** The L40S is needed only when the 9B shares the
  card. If the whole job runs there, keep the L40S; if only MinerU runs there,
  use the L4.
- Keep the DeepInfra/OpenRouter ZDR route as the patient-data-safe fallback and
  the Modal route as the PII path.
