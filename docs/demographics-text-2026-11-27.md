# Demographic text-field comparison — first pass

**Date:** 2026-11-27. **Cards:** form16, form19, form21, form22, form23,
form25, form30. **Fields:** NIL, patient name, birth year, phone, district,
locality, reference person, facility/village. No tickboxes, no sex.
**Repeats:** 3 per reader per field. **Crop:** the same raw `general_demographic`
block for every reader. **MinerU:** the Modal 4.1.3 box. **Harness:**
`benchmarks/demographics_text_compare.py`.

## Headline

| Reader | Canonical | Exact | Digit error | Blank | p50 | p95 |
|---|---:|---:|---:|---:|---:|---:|
| **Qwen3.6-35B fast, Neuralwatt** | **90.5%** | 81.0% | 7.7% | 0 | **3.5 s** | **5.2 s** |
| Qwen3.5-9B, OpenRouter | 88.1% | **85.7%** | 7.7% | 3 | 3.1 s | 10.0 s |
| Inkling 2 Mini, Neuralwatt | 88.1% | 83.3% | 7.7% | 0 | 6.4 s | 25.2 s |
| Qwen3.5-27B, OpenRouter | 85.7% | 83.3% | 7.7% | 0 | 7.9 s | 27.9 s |
| MinerU standard, Modal box | 83.3% | 76.2% | **23.1%** | 0 | 5.0 s | 6.2 s |
| Qwen3-VL-8B, OpenRouter | 83.3% | 78.6% | 15.4% | 0 | 7.0 s | 9.3 s |
| Qwen3.8-27B, Neuralwatt | 83.3% | 78.6% | 7.7% | 0 | 3.5 s | 6.5 s |
| Qwen3.8-27B, OpenRouter | 81.0% | 76.2% | 15.4% | 0 | 10.5 s | 15.1 s |
| Qwen3.8-27B low, Neuralwatt | 81.0% | 76.2% | 7.7% | 0 | 5.5 s | 8.7 s |

126 judgements per reader: 7 cards × 8 fields × 3 repeats, less fields with no
verified truth. “Canonical” uses `core.normalise.compare` and forgives a
one-character spelling slip on a long text value. “Exact” is the normalised
string equality. They answer different questions: exact is what a downstream
linkage sees; canonical is what a clinician reading the name would accept.

## What the numbers say

**Qwen3.6-35B fast is the best throughput/accuracy balance.** It has the highest
canonical score, the lowest p95 (5.2 s), no blanks, and it is cheap on
Neuralwatt. Its exact score is lower than the 9B's because it produces more
spelling variants on names and places: `Sledgehamme`, `Cinguenta`, `Muiguite`,
`DILR-756-MOZ`. Those are the cases a spelling-normalisation or review flag
should catch, not a reason to choose a slower model.

**The 9B is the safest exact reader.** It has the highest exact score, the
lowest p50, and it is the only reader with blanks (3), which is a warning: a
blank is worse than a spelling variant because it hides a missing value.

**Inkling 2 Mini is competitive but not clearly better.** It matches the 9B on
canonical, is slightly behind on exact, and has the worst p95 (25.2 s) because it
sometimes reasons for a long time despite `reasoning_effort: none`. It did score
zero digit errors on the hard cards, which is worth a second look.

**Qwen3.5-27B is card-sensitive.** It scored 93% canonical on the five held-out
cards but only 69% on form16 and form21. The hard capture drags it down. It is
also slow at p95.

**MinerU is not the primary text reader.** It matched the 9B on village names
(15/15) and read locations well, but its digit error rate is 23%. On form16 and
form19 it lost phone digits; on form23 it lost NIL. That is the same pattern as
the earlier local comparison: MinerU is a useful disagreement flag on proper
nouns, not the demographic route.

**Qwen3.8-27B is not better than 3.5 or 3.6 on this task.** The Neuralwatt 3.8
is fast (3.5 s p50) but 83.3% canonical; the OpenRouter 3.8 is slower and 81.0%.
The newer model is not automatically better on handwritten Portuguese fields.
Qwen3.6-35B is the stronger newer candidate.

**The 8B is not better than the 9B here.** 83.3% canonical against 88.1%, and
more digit errors. Self-hosting the 8B for demographics would need a different
reason: a PII or offline requirement, or a later run where it wins after
tuning. This run does not support it on accuracy.

## Prompt tuning

Two cards (form16, form21), one repeat per strategy:

| Reader | fields | labels | spatial |
|---|---:|---:|---:|
| Qwen3.6-35B | 85% | 85% | 85% |
| Qwen3.5-9B | 85% | 85% | 85% |
| Inkling 2 Mini | 85% | 85% | 85% |
| Qwen3.8-27B NW | 69% | 77% | 69% |
| Qwen3.5-27B | 62% | 69% | 69% |
| Qwen3-VL-8B | 69% | 69% | 77% |
| MinerU | 69% | 69% | 69% |
| Qwen3.8-27B OR | 77% | 77% | 77% |
| Qwen3.8-27B NW low | 69% | 69% | 69% |

`labels` is a reasonable default. It helps 3.8 NW and 3.5 over `fields`; the
strong readers are insensitive to the three shapes on these two cards. This is
why the next tuning round should focus on the output contract and spelling
normalisation, not more prompt variants.

## Caveats

- **Ground truth is not literal in several places.** Form16's phone is stored as
  `82543210` while most readers see `...3260`; the reference is stored as
  `Chefe da Aldeia` while the readers see `Chefe da Aldera`; form21's locality is
  the gazetteer name `Namogelia` while the card reads `Namgogotra`; form25 and
  form30 have one-letter spelling differences. Exact scoring penalises a reader
  that reads the card, and canonical scoring can reward a reader that knows the
  expected spelling. Both are reported for that reason.
- **One prompt family, no LoRA.** The next round can add a spelling-normaliser
  and a field-specific prompt, but the first comparison should not be overfit.
- **MinerU on the box is warm.** Cold start was 446 s; the table harness shows
  the cold-start cost separately.
- **Inkling's form16 result needs a literal audit.** It returned the canonical
  phone and `Chefe da Aldeia`; that could be reading through the stroke or a
  language prior. One card is not enough to tell.

## Recommendation for the next round

1. **Take Qwen3.6-35B fast as the text-field candidate** and add a
   spelling-normalisation step or a review flag for names and places.
2. **Keep the 9B as the exact-match fallback** and investigate its three blanks.
3. **Keep MinerU as a location/village cross-check**, not the primary reader.
4. **Do not move to 3.8 for this block** on the current evidence.
5. **Do not self-host the 8B for demographics** unless a PII or offline
   requirement decides it, or a later run with a tuned prompt changes the
   accuracy result.
6. Add a literal-vs-canonical gold set for the disputed fields before the next
   country test.

## Reproduce

```bash
# all seven cards, three repeats, labels
MINERU_LOCAL_BASE= ~/.venv/bin/python benchmarks/demographics_text_compare.py \
  --mode eval --forms form16,form19,form21,form22,form23,form25,form30 \
  --strategies labels --readers all --repeats 3

# tuning pass
MINERU_LOCAL_BASE= ~/.venv/bin/python benchmarks/demographics_text_compare.py \
  --mode tune --forms form16,form21 \
  --strategies fields,labels,spatial --readers all --repeats 1
```

## The self-hosted 9B on the box

The same demographic block through `box-qwen35-9b-v1` (9B bf16 on the L40S,
thinking off at the proxy), seven cards, three repeats:

| Reader | Canonical | Exact | Digit error | Blank | p50 | p95 | Stable |
|---|---:|---:|---:|---:|---:|---:|---:|
| 9B box | **90.0%** | **88.0%** | 7.7% | **0** | 4.5 s | 6.6 s | 38/42 |
| 9B OpenRouter | 88.1% | 85.7% | 7.7% | 3 | 3.1 s | 10.0 s | 29/29 fields |

The box 9B is better than the hosted 9B on both scoreboards, has no blanks, and
has a tighter p95. That is the self-hosted PII candidate. It is slower at p50
than OpenRouter but more consistent.

The 9B thinking settings were also checked on form16, form19 and form21:

| 9B setting | Canonical | Blank |
|---|---:|---:|
| thinking off | 89% | 0 |
| thinking on (default) | 89% | 0 |
| `reasoning_effort: low` | **0%** | 19/19 |

`reasoning_effort: low` returned empty content on every call; that is a
configuration failure, not a model result. Keep thinking off. It is the same
score as thinking on, at lower latency.

## Whole job through the box

If the box is standing anyway, the natural next test is the whole card through
it: 9B for every visual block and MinerU for the tables
(`routing-box.yaml`). The earlier four-card measurement was **189/199 = 95.0%**
at **21.7 s per card**, equal to the routed pipeline's accuracy at about
one-third of its latency. The 9B demographics result above and the 100% table
result make that a coherent single-GPU pipeline.

That is the case for making the L40S the whole-job box rather than a PII
sidecar. The 27B's clinical-history advantage is about five points (97.6%
against 92.9%) and does not justify a second GPU. The 36B cannot be self-hosted
on this card. The 9B is the right self-hostable model.

The trade-off is cost at low volume: a warm L40S is $1.95/h. At 100 cards/day
and 22 s/card, that is about 37 minutes of GPU, or $1.20/day; the hosted 9B
would be about $0.27/day. The box is justified by privacy, consistency and the
MinerU requirement, not by token economics at pilot volume.

## L4 or L40S

MinerU alone fits on an L4: the 1.2B VLM, 2 GB of KV and the CPU layout/table
models are well inside 24 GB. A MinerU-only L4 is the cheaper reader box.

The L40S was chosen because one box hosted the 9B (about 18 GB of bf16 weights),
MinerU's 1.2B VLM and the KV caches together. An L4 cannot hold that combination
at 32k context comfortably. If the whole job runs on the box, keep the L40S. If
only MinerU runs there, an L4 is enough.
