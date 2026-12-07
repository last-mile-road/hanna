# Eight work packages: what a country and HANNA build together

**For** national leprosy programmes, provincial health directorates, DHIS2 and
health-information teams, NGOs and funders.

**Status** December 2026. A working description for discussion, not a contract or
a funding proposal.

## The goal

Leprosy care is delivered at the health post, but the record of that care is
still paper, and only totals travel upward. The goal is a verified, case-based
record created where care happens, and a route back to the clinic: a follow-up
list, an alert, a map, and a connection to the services a person needs. The
country owns the record and the system. The project builds the missing pieces
with you, proves them on your card, and hands them over.

## How a real-time case-based record improves care

The record is not the point. The point is what it makes possible at the last
mile.

- **At the clinic.** The nurse sees who is due, who has missed a visit, which
  patient has a reaction or an ulcer, and which contacts still need examination.
  The record returns a worklist, not another reporting form.
- **At the district.** The map shows where cases are found late, where villages
  are missing from the register, and which facilities need supervision or
  supplies. Detection and coverage become visible where decisions are made.
- **For the patient.** Follow-up continues when staff rotate. A referral to
  disability care, physiotherapy or mental health carries a named person and a
  date. The journey from diagnosis to completion stays in one record.
- **For the programme.** A verified, case-based, mapped picture supports
  supervision, planning and a budget case. It does not replace the register. It
  makes the last mile visible inside it.

The test asks one question: does the record change a decision or a person's
care? If it does not, it is not worth running. That is why WP7 is the point of
the work, not an afterthought.

## What this is, and what it is not

HANNA reads a photograph of a handwritten leprosy clinic card and turns it into
a structured, checked case record. It is a test bench, not a national system.

- It does not replace your register or DHIS2. Your system remains the system of
  record.
- Nothing goes live in your programme during a test.
- A clinician confirms every value. The system shows each extracted value beside
  the crop it came from, and clinical responsibility stays with your staff.
- Test cards are dummy cards, or real cards anonymised with your permission.
- There is no cost to your programme during the test. The project carries the
  technical cost.

## Three questions, eight work packages

A country does not need all eight to start. It needs to answer three questions,
in this order:

1. **Can the system read your card, and map the case?** WP1 and WP2.
2. **Can it run lawfully, securely, with the people and infrastructure you
   have?** WP3 to WP6.
3. **Does it improve care at the last mile, and will it still fit in five
   years?** WP7 and WP8.

The packages are not a strict sequence. Privacy and law starts on day one,
because it gates everything else. Identity and connectivity can run beside the
first card test; location is part of it. Hosting waits until privacy, identity
and connectivity are answered. Feedback needs a record to feed it. Fit is a
conversation that runs throughout.

[![Eight stepping stones: extraction and location, then privacy, identity,
connectivity and hosting, then feedback and fit](assets/work-packages.png)](assets/work-packages.svg)

## Where it stands today

This table is deliberately blunt. A department should know what it is joining
before it commits staff time.

| Package | Status | What exists now |
|---|---|---|
| WP1 Extraction | Working on one card | Mozambique front and back; seven dummy cards, 337 verified values, 94.6% mean; per block roughly 80 to 98%; front about 10 s, back about 30 s. One country, small counts, not field-proven. |
| WP2 Mapping | Working for one country | Mozambique gazetteer: 11 provinces, 161 districts, 457 administrative posts, 1,712 localities, 1,590 facilities. The facility list is dated; a current national extract is an open ask. Other countries not started. |
| WP3 Privacy and law | Draft only | A one-page data and participation note for the test. No country-specific legal review, data-protection impact assessment or ethics approval. Each country does its own. |
| WP4 Identity and access | Built for the test | Two routes: workspace accounts by invitation (email and password), and field users by ministry ID with the country QR code (no password). No offline login; no integration with a national identity system. |
| WP5 Connectivity | Not measured | Capture and review run over HTTPS to the test server. No offline mode. Clinic connectivity has not been surveyed. |
| WP6 Hosting | Design only | The case model follows the DHIS2 tracker shape (case, visit, observation). A DHIS2 export adapter and a dummy stub are designed, not built. The test server is hosted by the project, not by a ministry. |
| WP7 Feedback loop | Partly built | Case decision, review, section confirmation, a reviewer feedback report and case status exist. A follow-up worklist, a reaction alert and a provider directory do not. |
| WP8 Fit and future | Not started | The Phase 1 proposal and its nine operating requirements exist. Country fit, stakeholder mapping and horizon scanning have not started. |

## The work packages

### WP1: Read the card

**The question.** Can a phone photograph of your clinic card become a
structured record that your clinician trusts?

**What we do together.**

- Scan the blank card, front and back, and define its blocks and fields with
  your team on a 90-minute call.
- Build a country pack: blocks, value pairs, printed labels in your language,
  the WHO concept each field maps to, and your validation rules.
- Run five to ten filled cards with known values through the pipeline.
- Review every value beside the crop it came from; your clinician confirms or
  corrects it.
- Measure accuracy per field and per block, and report the failures, not only
  the average.
- Adjust prompts and model routing, then run a second round.

**What your team provides.**

- A clean scan or square, sharp phone photo of the blank card, front and back.
- Five to ten filled cards with known values: dummy cards, or real cards
  anonymised with permission. This is the entry ticket.
- One clinician who can confirm values, and one focal point who can organise
  the batch.
- 90 minutes for the template call.

**What you get.**

- An accuracy table on your card, measured against values your own team
  confirmed.
- The review screen running on your card, in your language.
- A written report you can share inside the programme: what worked, where it
  failed, what it would take to fix.
- An export mapping from the shared concept list to your own system.

**Who.** Programme focal point, clinician, project maintainer, and a DHIS2 or
data person if one is available.

**Time and mode.** Four to eight weeks elapsed; most of that is assembling and
checking cards. Project work is about three to five days; your team's time is
about two to three days. Kick-off and results are remote. Cards travel by
courier or secure upload.

**Output.** An accuracy report and a documented go or no-go on your card.

### WP2: Map the case

**The question.** Where is the patient's home in your official geography, and
at what level can we honestly map it?

**What we do together.**

- Take your administrative hierarchy, official names and codes.
- Consolidate a gazetteer: the national boundary set, the health-facility
  master list, and the local names and spellings written on the card.
- Build an alias table. Every confirmed correction is remembered, so the same
  village resolves on the next card without a second click.
- Test the resolution cascade on your cards. Each result is marked automatic,
  for review, or for escalation, with its score and margin stored.
- Agree what "village level" means where the card records only a locality.
  Confidence is labelled, never silently promoted.
- Optionally, map known cases from retrospective cards to show the picture your
  register already holds.

**What your team provides.**

- Your location hierarchy: the levels used, their official names, and their
  codes where they exist.
- Whatever GIS already exists: boundary set, facility list, gazetteer,
  shapefiles, or a spreadsheet.
- A person who knows the local names and can arbitrate an ambiguous place.
- A statement of which level the card actually records.

**What you get.**

- A gazetteer and alias table for your country, as your asset.
- A map at the level your data supports, with confidence shown.
- A gap list: what is missing, who maintains it, and what it would take to fill
  the gap.
- Optionally, a village-level map of known cases from cards already in the
  register.

**Who.** Programme, DHIS2 or GIS team, district records staff, project.

**Time and mode.** Three to six weeks. It is faster where a digital boundary set
and facility list exist, slower where the only source is the names on the card.
Most work is remote; one district workshop helps.

**Output.** A location declaration and a gazetteer your team owns.

### WP3: Privacy and law

**The question.** What must be true before a photograph of a patient card can be
processed by an AI system, and what design does that force?

**What we do together.**

- Map the legal basis: data-protection law, health-information rules, consent,
  retention, cross-border transfer, and any AI-specific rules.
- Map the data flow: what is collected, where it is processed, who can see it,
  and what leaves the country.
- Draft the one-page data and participation note for the test: named roles,
  what is uploaded, where it is stored, for how long, who has access, what
  leaves, whether results may be published, and the ethics position.
- Set out the options for where inference happens: in-country, regional, or a
  provider under contractual safeguards, with a local fallback.
- Build a compliance checklist and agree the approval route inside your
  ministry.
- Work with an organisation of people affected on consent, stigma, and what
  "safe" means in your context.

**What your team provides.**

- A legal or data-protection contact, and the applicable law or regulation.
- The registration or approval route inside your ministry.
- A named person from an organisation of people affected, or help identifying
  one.
- Agreement on the data note before the first card is uploaded.

**What you get.**

- A one-page data-flow map and a compliance checklist.
- A data note you can put in front of your leadership.
- Architecture constraints that are lawful in your country, before anything is
  built.
- A written decision and a named owner.

**Who.** Legal or data-protection officer, programme, organisation of people
affected, project, and an ethics committee if the work counts as research.

**Time and mode.** Four to eight weeks, often the long pole. Start it first.
Mostly remote; one or two meetings with your legal team.

**Output.** A written compliance position and a signed data note.

### WP4: Identity and access

**The question.** How does a health worker prove who they are on a low-end
phone, possibly offline, and how do we keep everyone else out?

**What we do together.**

- Map the personnel hierarchy and the identifier that already exists: ministry
  ID, payroll number, professional registration, facility code.
- Choose the login route: existing ID plus facility code, a QR or barcode on a
  badge, a one-time code, or an invitation for supervisors.
- Define roles: field user (capture only), reviewer (confirm values), country
  administrator, project maintainer.
- Design offline login: a device-bound credential that works without a signal
  and synchronises later.
- Test with real staff on real phones, and measure time to log in and failure
  rate.
- Define the account lifecycle: issue, suspend, transfer, and leave.

**What your team provides.**

- The personnel identifier and the office that administers it.
- A sample of users across roles and facilities.
- Your rules on who may see patient data.
- A person in HR or the programme who owns the staff list.

**What you get.**

- An identity and role model that fits your system.
- A working login route tested on your devices.
- An account administration procedure your team can run.
- An audit trail of who captured and who confirmed each record.

**Who.** Programme, HR or registry, DHIS2 team, district supervisors, project.

**Time and mode.** Three to six weeks. Design and testing are remote where
staff have phones; one district test is worth the travel.

**Output.** A decision on the identifier and login route, and a tested flow.

### WP5: Connectivity

**The question.** What does the connection at a clinic actually do, hour by hour,
and what must the system do when it fails?

**What we do together.**

- Measure rather than assume: bandwidth, latency, reliability by time of day,
  at a sample of clinics.
- Test the real payloads: a front photo, a back photo, a review session.
- Define the offline-first requirement: capture and queue on the device, sync
  when a signal returns, and clear conflict rules.
- Compare the options: store-and-forward, batched upload, carrying cards to a
  district with better bandwidth, and an SMS or USSD fallback for alerts.
- Establish the data cost per record for the worker and the programme.

**What your team provides.**

- Access to a sample of clinics, with district approval.
- SIM and network details, and any existing connectivity survey.
- A person who knows the district's power and network reality.

**What you get.**

- A connectivity profile for the pilot area.
- An offline-first design requirement, tested against your clinics.
- A clear statement of where the system will work, where it will not, and what
  the fallback is.
- A data cost per record that can be budgeted.

**Who.** District health team, IT or network staff, programme, project.

**Time and mode.** Two to four weeks. This one needs a field visit or a local
partner with a measurement kit.

**Output.** A connectivity decision and a synchronisation model.

### WP6: Hosting and system of record

**The question.** Where will the case-based record live, who operates it, and
how does it reach your national system?

**What we do together.**

- Establish what you have: DHIS2 version, case-based or tracker use, hosting,
  staff, and vendor arrangements.
- Choose the architecture: DHIS2 tracker as the system of record, with HANNA as
  the capture and verification layer; an interim local server; or a hybrid.
- Build the export adapter: a versioned map from the shared concept list to your
  DHIS2 data elements and tracker stages.
- Set up a sandbox: your staging server, a DHIS2 demo, or a local instance for
  the test.
- Test the round trip: capture, verify, sync, report. Then test failure,
  duplicate and correction.
- Name a local support partner and a maintenance arrangement, with quotes.

**What your team provides.**

- A DHIS2 focal person and access to a sandbox.
- Your data dictionary or metadata export.
- Hosting constraints: where data may reside, and what the ministry allows.
- A named local technical partner, or a way to select one.

**What you get.**

- A tested integration path, not a promise.
- A case-based data dictionary mapped to WHO DHIS2.
- A hosting and maintenance plan your department can own.
- The open-source code and the documentation to run it.

**Who.** DHIS2 team, ministry IT, local technical partner, programme, project.

**Time and mode.** Six to twelve weeks. This is the long pole after privacy.
It needs a local sandbox and at least one in-country workshop.

**Output.** An integration architecture and a hosting decision with a named
owner.

### WP7: Feedback loop

**The question.** Once a case is recorded, what comes back to the clinic, to
whom, and does it improve care?

**What we do together.**

- Map the current information flow: who needs to know what, at each point in
  the care arc, from notification and monthly treatment to a reaction, an
  ulcer, contact examination and completion.
- Define the products: a follow-up worklist, a reaction alert, a contact list,
  a supervision list, a district profile, and a patient reminder where it is
  lawful and wanted.
- Choose the channel: portal, SMS, chat, phone call, or a printed list.
- Build a decision-use map: which role uses which product, for which decision,
  at what cadence.
- Prototype with the people who would use it, and measure whether it changes a
  decision.
- Connect the last-mile providers: disability care, physiotherapy, mental
  health, home care, self-care groups. Define referral and closure.
- Work with organisations of people affected on what patients want and trust.

**What your team provides.**

- The people who make follow-up decisions: nurse, supervisor, district, NGO.
- The current worklist or reporting routine, and its pain points.
- Referral partners and their contact routes.
- Agreement on what may be sent to whom.

**What you get.**

- A tested feedback product, not a dashboard nobody uses.
- A decision-use map agreed with your team.
- A referral directory and a closure loop.
- Evidence of whether the record changed a decision or a person's care.

**Who.** Clinic staff, district supervisors, NGO partners, referral providers,
organisations of people affected, project.

**Time and mode.** Eight to twelve weeks. This needs field time. A paper
prototype can start remotely, but the test belongs in a clinic.

**Output.** A feedback design and a tested loop in one district.

### WP8: Fit and future

**The question.** Is this worth doing in your system, and what could change in
the next five years that would make it irrelevant?

**What we do together.**

- Map the actors who must be at the table: tuberculosis, HIV, NTDs, maternal
  and child health, HMIS, NGOs, and organisations of people affected.
- Map existing digital investments and the national e-health architecture: what
  to plug into, and what not to duplicate.
- Test perceived usefulness with the people who would use it. Does it save time,
  reduce frustration, improve care?
- Scan the horizon: changes in law, data protection, DHIS2 version, card format,
  reporting, procurement, donor priorities, and AI rules.
- Define portability requirements and change triggers: what would break, and
  what the exit plan is.
- Agree the evidence your department will accept before it trusts the system.

**What your team provides.**

- One or two cross-departmental meetings.
- Your strategic plans: digital health, the NTD roadmap, health financing.
- Candid feedback on usefulness and fit.

**What you get.**

- A stakeholder and systems map.
- A horizon scan and a risk register.
- A portability and exit plan.
- A clear statement of what would make this irrelevant, before you invest.

**Who.** Programme leadership, M&E, other disease programmes, HMIS or e-health,
planning and finance, NGOs, project.

**Time and mode.** Ongoing; two or three workshops across the engagement. Mostly
remote.

**Output.** A fit note and a documented decision to proceed or stop.

## The order we suggest

| Stage | Packages | What it answers | Indicative elapsed time |
|---|---|---|---|
| 1. Test on your card | WP1, WP2 | Is the record good enough to trust? | 4 to 8 weeks |
| 2. Make it safe and practical | WP3, WP4, WP5, WP6 | Can it run here, lawfully and sustainably? | 3 to 6 months |
| 3. Make it improve care | WP7, WP8 | Does it change a decision or a person's care? | 3 to 6 months, overlapping |

Most of the elapsed time is waiting for cards and approvals, not technical work.
Privacy and law is usually the long pole. Start it in week one, even while the
card test runs.

## What we ask of a partner department

| Ask | Who | Time |
|---|---|---|
| An executive sponsor who can take a decision | Programme director | Two meetings |
| A named focal point | Programme | 2 to 4 days a month |
| One clinician who can confirm values | Clinic | 1 to 2 days for the first batch |
| A DHIS2 or health-information contact | Ministry | 4 to 5 days a month during WP6 |
| A legal or data-protection contact | Ministry | Two or three meetings during WP3 |
| Five to ten filled cards with known values | Programme | 1 to 2 weeks to assemble |
| A blank card scan, front and back | Programme | One hour |
| The location hierarchy and any GIS | Programme or GIS | 1 to 2 days |
| A 90-minute template call | Programme and clinician | 90 minutes |
| A one-page data and participation note | Programme and legal | 1 to 2 weeks |
| Access to a sample of clinics | District | 2 to 3 days for a visit |

The project carries the technical cost of the test. Any field activity is
agreed and costed before it happens.

## What you get

- Accuracy measured on your own card, per field and per block, against values
  your team confirmed: a number you can check, not a vendor claim.
- The review screen, the map and the feedback report running on your card.
- A country pack and a gazetteer your team owns.
- A written report you can share inside the programme.
- A case-based data dictionary mapped to WHO DHIS2.
- A tested path into your system, or a documented reason why not.
- An identity and access model that fits your staff.
- A connectivity profile and an offline-first requirement.
- A feedback product tested with the people who use it.
- Open-source code and the documentation to run it.
- A costed next step, so you can decide with evidence.

## What we will not claim

- That this is field-proven. It is not. It has been measured on one country's
  card, on a small set of dummy cards.
- That it replaces your register or DHIS2. It does not.
- That it decides for the clinician. It does not. A person confirms every value.
- That it solves connectivity. It does not. It can be designed for a poor
  connection; that design has to be tested in your clinics.
- That it is free forever. There is no cost during the test. A deployed system
  has running costs, and those are part of the decision.
- That it substitutes for your legal, ethics or procurement processes. It does
  not. It is built to fit them.
- That it comes with funding for scale. It does not. The next step is a costed
  proposal, not a promise.

## Start virtually

Three things can happen without a visit:

1. **A 90-minute call.** Your card, your system, and what you want from the
   test. We draw the blocks and fields with you on the call.
2. **A secure upload.** The blank card, five to ten filled cards with known
   values, and your location list. Dummy cards or anonymised real cards only.
3. **A first accuracy report and a results call.** The per-field table, the
   failures, and the map. Your clinician confirms the values.

What still needs a visit or a local partner: connectivity measurement, clinic
workflow observation, feedback co-design, and the DHIS2 sandbox setup. Legal and
ethics meetings are often remote.

## How to start

One call is enough to decide whether a second is worth it.

Arie de Kruijff · ariedk@lastmileroad.org

## Appendix: how the packages map to the nine operating requirements

The Phase 1 proposal closes nine operating requirements with a written decision
and a named owner. The work packages are how a country gets to those decisions.

| Work package | Operating requirement |
|---|---|
| WP1 Read the card | AI posture and local capability; the capture route |
| WP2 Map the case | Location and geocoding |
| WP3 Privacy and law | Law, security and data protection |
| WP4 Identity and access | Identity and access |
| WP5 Connectivity | Connectivity |
| WP6 Hosting | System of record and hosting; the digital ecosystem |
| WP7 Feedback loop | The use of the record; the ground for value-transfer instruments |
| WP8 Fit and future | Digital ecosystem; future-proofing; value-transfer instruments |

Value-transfer instruments, meaning how verified work could be supported
within public-sector norms, are a Phase 2 design question. WP7 builds the feedback
that makes them possible, not the payment mechanism itself.
