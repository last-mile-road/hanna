# HANNA

HANNA (Hansen's Notification Agent) reads a photograph of a handwritten leprosy
clinic card and turns it into a structured, validated case record: the fields
extracted, checked against the WHO standard, the home mapped at the level the
data supports, and a clinician confirming each value before the record is
finalised.

It is a test bench today, not yet a national system. A country joins with its
own card, in its own language, and measures HANNA on its own test cards before
anyone commits to a deployment.

## Short video overview

https://github.com/user-attachments/assets/fb388927-3f10-4658-a4fa-07ba7d6e6289

## Partner film: eight stepping stones

<video src="https://github.com/last-mile-road/hanna/raw/main/docs/assets/hanna-eight-stepping-stones.mp4" controls poster="https://raw.githubusercontent.com/last-mile-road/hanna/main/docs/assets/hanna-eight-stepping-stones-poster.jpg" width="100%"></video>

[Watch or download the film (MP4, 5.4 MB)](https://github.com/last-mile-road/hanna/raw/main/docs/assets/hanna-eight-stepping-stones.mp4)

A 2:47 film for national programmes and partners. It sets out the wider
initiative, the eight work packages, and the path from the tools we build now to
a pilot, if the evidence justifies one. The film is voice-led; no patient data
appears.

The eight work packages are described in
[`docs/work-packages.md`](docs/work-packages.md).

## What it does

- **Reads the card** — front and back, photographed with a phone. No scanner, no
  transcription, no double entry.
- **Checks the record** — required fields, allowed values and clinical
  cross-checks against the WHO standard, with the country's own rules.
- **Shows its work** — every value is reviewed beside the crop it came from, so
  a clinician can confirm or correct it in seconds.
- **Maps the case** — district, locality and village written on the card,
  resolved against a gazetteer and confirmed on a map at the level the data
  supports.
- **Produces the record** — a case with its visits, a feedback report for the
  reviewer, and an export mapping for the country's own system.

## What it is not

- Not a replacement for a register or for DHIS2. The country's system remains the
  system of record.
- Not a deployment. Nothing goes live in a programme during a test.
- Not a place for identifiable patient data. Test cards are dummy cards, or real
  cards anonymised with permission.

## The path, in eight work packages

A country can start with one package and stop at any point. The first two —
reading the card and mapping the case — can run remotely on five to ten cards.
The next four make it lawful and practical: privacy and law, identity and
access, connectivity, and hosting. The last two make it useful: a feedback loop
to the clinic, and a fit-and-future review.

[Read the eight work packages](docs/work-packages.md) — what each answers, what
your team provides, what you get, and where it stands today.

## What a country gets

- Accuracy measured per field on its own card, against values its own team
  confirms — a number it can check, not a vendor claim.
- The review screen, the map and the feedback report working on its card.
- A written report it can share inside the programme: what worked, where it
  failed, what it would take to fix.
- An export mapping from the shared concept list to its own system.
- No cost during the test.

## What a country supplies

1. A clean scan of the blank card, front and back.
2. Five to ten filled cards with known values — dummy cards, or real cards
   anonymised with permission. **This is the entry ticket:** without known values
   there is no accuracy to measure.
3. The location hierarchy: which administrative levels are used, their official
   names and codes, and whether a boundary set and facility list exist.
4. A contact person and a clinician who can confirm values.
5. A DHIS2 contact, to build the case-based data dictionary against WHO DHIS2.

## How it works

The pipeline is shared; a country is a folder of data.

```
core/                    one pipeline for every country
countries/mozambique/    one participating country: card, fields, rules, location
countries/_template/     the starter a new country copies
```

A country pack declares the blocks on the card, the value pairs inside them, the
concept each one maps to, the language, the validation rules and the location
hierarchy. The same code then runs for every country. When a country needs
something the core cannot express, it is added to the core behind an interface —
not forked.

## Where it stands (November 2026)

A working test build: phone capture of both sides, extraction, WHO validation,
value-by-value review, the case decision and the map. Measured on the Mozambique
card, per-block accuracy runs from about 80% to 98% depending on block and model
route; a front page takes about 10 seconds and a back page about 30. The build
is covered by an automated test suite.

Not built yet: offline capture, the DHIS2 export adapter, a follow-up worklist,
and the form-definition assistant. The details and the dated
measurements are in [`docs/evidence.md`](docs/evidence.md).

## Getting involved

The test platform is opening to a small number of national programmes. The first
step is a conversation about your card and what you would want from the test;
the second is the country brief, which sets out what we ask for and what you get.

Write to **ariedk@lastmileroad.org**.

## For developers

- [`docs/DEVELOPING.md`](docs/DEVELOPING.md) — running it, the web layer, the API.
- [`docs/evidence.md`](docs/evidence.md) — what has been measured, and its limits.
- [`countries/_template/README.md`](countries/_template/README.md) — adding a country.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — data rule, DCO sign-off, pack checklist.

## Acknowledgements

[<img src="docs/assets/zulip-icon-circle.svg" width="28" alt="Zulip">](https://zulip.com/)
**Zulip** provides sponsored team chat for our programme discussions.

## Licence

Code is Apache-2.0. Documents and the concept index are CC BY-SA 4.0. A country
pack stays under the terms in its own `NOTICE.md`. See [`LICENSING.md`](LICENSING.md).

## Contact

Arie de Kruijff — ariedk@lastmileroad.org
