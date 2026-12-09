# Kidney Care Desk: a plain-language guide

> A research demo. It uses **made-up patients only** and is **not a medical device**.

## What the app is

The Kidney Care Desk looks after people with kidney disease **between doctor visits**.

It is a team of small AI helpers called **seats**. Each seat has one job and can only do that job. Seats talk to
each other through signed messages that a "post office" (the **Dispatcher**) checks and records.

The most important rule: **nothing medical reaches the patient until a real clinician has read it and signed it.**
The software enforces this, so a seat cannot skip it, even by mistake.

## The team (the seats)

| Seat | What it does, in short |
|---|---|
| **Companion** | Chats with the patient (in the browser or on Telegram). Asks about symptoms and medicines, notices red flags, asks for lab photos and wearable data. It never gives medical advice. |
| **Renal Guardian** | Checks medicines against kidney function, e.g. "ibuprofen is risky with this eGFR". Flags old lab results. |
| **Safety Verifier** | Double-checks every finding before it goes anywhere. |
| **Imaging Reader** | Reads a new CT scan with an AI model, and shows a heat map of where it looked. |
| **Genomics Interpreter** | Reads a DNA panel and says which results matter for the kidneys. |
| **Case Briefer** | Puts everything about one patient into a short **case pack** for the doctor. |
| **Clinical Board** | The doctors' to-do list: urgent alerts, case packs to review and sign, and rules to confirm. |
| **Cortex / Archivist** | The desk's memory: stores evidence with its source, and can erase a patient on request. |
| **Chief of Staff** | Lets a "Director" create or change a seat by typing in plain English. |

## The screens (left-hand rail)

- **Stage**: the whole story on one page: the patient's phone, the message map and the Board.
- **Patient**: only the patient's phone, as the patient would see it.
- **Board**: everything waiting for a clinician. Review, edit the wording, sign or reject.
- **Director**: chat with the Chief of Staff to add a rule ("Case Briefer: never diagnose") or a new seat.
- **CT**: list of scans, upload a scan, choose which AI model reads it.
- **Roster / Agent**: each seat's job, what it may and may not do, and how it is doing.
- **Flow**: every message between seats, live, with its signature check.
- **Memory**: what the desk remembers about a patient, and where each fact came from.
- **Admin**: run the edge-case checks, **add a patient**, or **erase a patient**.

## The golden path (the demo story, 5 steps)

Press **▶ Autoplay**, or click the steps one by one:

1. The patient writes to the Companion about how they feel.
2. They mention taking ibuprofen. The desk sees the kidney test on file is old, asks for a photo of a new
   lab report, and spots the medicine–kidney conflict.
3. A new CT scan arrives. The Imaging Reader reads it and the Safety Verifier checks the result.
4. The Case Briefer asks for the DNA (genomic) context.
5. A case pack lands on the Board. The radiologist and nephrologist review it, a clinician signs, and only then
   does the patient get a message.

**Reset** starts the story again. The top bar shows that the audit chain is intact and that no messages were lost.

## New: adding your own patients

You can now add a new **made-up** patient and run the same story for them.

**How:** click the patient name at the top → **＋ Add a patient**, or open **Admin → Add a patient**.

Fill in:

- **Name, birth date, sex, language** (English or Italian). These are required.
- **Conditions**, one per line. The quick buttons add common ones (kidney cancer follow-up, CKD stage 3,
  hypertension, type 2 diabetes).
- **Medicines**, one per line (e.g. `Ramipril 5 mg`).
- **eGFR results** from their record, one per line as `date, value` (e.g. `2026-03-05, 52`).
- **Home blood pressure** (optional): what their wearable reports.
- **Recent lab photo** (optional): what the 📷 button sends, as `date, eGFR, creatinine`.
- **First messages** (optional): what they say to the Companion in step 1.

Press **Add patient**. They appear in the patient list and become the current patient. Then chat with the
Companion or press Autoplay.

Good to know:

- If the new patient has **no CT scan** or **no DNA panel**, steps 3 and 4 are skipped with a short note. You can
  upload a CT on the CT screen and run step 3 again.
- The desk builds a proper health record for them (FHIR format), so the seats read it the same way as for the
  built-in patients.
- **Reset keeps added patients.** Stopping the server removes them, because nothing is saved to disk for good.
- Bad input is refused with a clear message, e.g. an eGFR of 400, a birth date in the future, or an empty name.
- There is no login, so **never type real patient data** into the form.

## New: public health data sources

The desk now uses four free, public sources. **No patient data is ever sent to them.** We download them ahead of
time into `platform/knowledge/sources/`, and the desk only reads those files.

| Source | Who runs it | What it gives the desk |
|---|---|---|
| **RxNorm** | US National Library of Medicine | Recognises brand and generic drug names, so "Advil" or "Brufen" is understood as **ibuprofen** (an NSAID). |
| **openFDA drug labels** | US FDA | The official label wording for each risky drug. The Board shows this as the source of a warning. |
| **ClinVar** | NCBI (US) | What the world's labs say about a gene variant. Shown **next to** the lab's own result, never instead of it. If they disagree, the Board asks for a geneticist to review. |
| **PubMed** | NCBI (US) | Turns each guideline citation into a clickable link to the published paper. |

To fetch fresh copies (needs internet; run from `platform/`):

```powershell
python -m kcd.sources.refresh
```

Or only one group: `python -m kcd.sources.refresh drugs`, `... clinvar`, or `... pubmed`.

## Safety built in

- **A clinician signs first.** Case packs need the right reviewers (radiologist, nephrologist, geneticist) before
  signing.
- **Seats stay in their lane.** If the Companion is asked to read a scan or explain a gene, it refuses. That
  refusal happens in code, not just in the prompt.
- **Urgent things go up a ladder.** If nobody answers an urgent alert, it moves to the next person.
- **Everything is signed and logged.** Messages carry a digital signature, and the audit chain shows any change.
- **Right to erasure.** Admin → Erase patient removes their data and keeps only an anonymous receipt.

## How to run it

From the repo folder (setup steps are in the main [README](../README.md)):

```powershell
cd platform
python -m kcd.web
```

Then open <http://localhost:8000>.

Options:

- Italian patient messages: set `KCD_LANG=it` before starting.
- Telegram: set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_PATIENT_MAP` (which chat belongs to which patient).
- Run the checks: `python -m pytest -q -p no:asyncio`. Run the story without a browser: `python -m kcd.demo`.
