# Sprint 14 · Live integration and MVP validation

December 10, 2026. Release target: Monday, December 14. The owner accepted Sprint 13 and approved four things:
- the NASA HWHAP 418 audio download, after a rights check;
- its use for internal evaluation;
- an idle Studio restart;
- one bounded Gemini transcript-highlight run on NASA 418: at most 3 requests, 25,000 reserved input tokens and 2,000 output tokens, 0 YouTube seconds, no retries.

[Release-critical plan](RELEASE_CRITICAL_PLAN.md) · [Sprint 13](SPRINT_13.md) · [Roadmap](ROADMAP.md)

**No Gemini request was made.** The budget could not be established (Phase 2). Readings of clip quality below are the developer agent's AI readings, not human ratings. Gemini's saved December 6 answers are another model's output, not ground truth.

## Phase 1 · Live Studio rollout

**Rights check before the download (December 10).** Both NASA pages were read again.
- **The episode page** still links the same MP3. It states no licence and credits no music.
- **The NASA media guidelines** still say NASA content is "generally not subject to copyright in the United States", that NASA should be acknowledged, and that third-party material needs its owner's permission.
- **A new section on AI use**, "Super Intelligence (SI) Applications", was added on October 27. It forbids:
  - attributing output to NASA;
  - using NASA insignia with SI-generated imagery or in training;
  - implying NASA review or endorsement.

  It does not forbid processing NASA content.
- **Earlier conditions still apply.** The uncredited intro and outro music (89.7–112.6 s and 3,831.6–3,851.7 s) stays excluded and treated as third-party. The use is internal evaluation only: nothing is published and no insignia is used.

**Download.** `storage/validation/transcription/raw/nasa-hwhap-418.mp3`, from the nasa.gov link on the episode page.
- 47,235,340 bytes. The SHA-256 `ba5c3f64…ead58e27` is identical to the December 6 file.
- Read-only, and ignored by Git.

**Restart.**
- **Before:** the queue was idle (8 jobs completed, 2 cancelled).
- **Stop:** SIGTERM to the launcher; Studio stopped in about 1 s.
- **Snapshot:** taken while stopped, `storage/validation/sprint14/activation/studio-before.sqlite3`; integrity ok.
- **Start:** `./start.sh --no-open` on `d897ba4` with a clean tree.
- **Health:** API, web (200) and worker answer, and the local selector is ready.
- **Data:** all 8 tables are identical to the snapshot. The 4 projects and their clips are intact.
- **Controls:** the served bundle contains the Sprint 13 controls. Local clip building stays off by default.

## Phase 2 · English hybrid validation

### Why the live Gemini run did not happen

1. **Budget.** The exact requests Studio would send were built offline with the worker's own code:
   - 3 windows, prompt v1, on the project's 499-row transcript;
   - they reserve **11,103 + 10,975 + 4,484 = 26,562** input tokens, above the approved 25,000.

   The reservation uses a token per 2.5 bytes. The charge measured on December 6 was a token per 3.1–3.5 bytes, so the real input would probably be about 19,000–21,000 tokens. The ledger holds back the reservation, though, and the approval caps the reservation.
2. **Capability evidence.** This Mac's router database holds no passed structured-output (`json`) check for any transcript model. It has only the December 9 video-route record.
   - Both the Studio route (`provider_health.snapshot("highlights")`) and the engine (`Router.candidates("transcript")`) refuse to send until a model has passed that check.
   - The check is itself a live request, which would make a fourth (PRV-012).

As the brief directs, the provider experiment stopped and the work continued offline. No request, 0 tokens, 0 YouTube seconds: the ledger shows `calls: []` before and after.

### Offline hybrid: saved Gemini nominations, built locally

`tests/moments_hybrid.py` takes the 16 distinct Gemini nominations from December 6 (arm A's 8 constrained picks and arm B's 8 complete moments). It builds them with `engine.moments` under the podcast policy, checked by the approved local Qwen3-4B. Music spans are excluded. No provider request. Output: `storage/validation/sprint14/hybrid/nasa-hybrid.json`

| Arm | Clips | Developer-annotated payoff kept | Length | Time | Local calls | Peak RSS |
| --- | --- | --- | --- | --- | --- | --- |
| Gemini arm A, saved | 8 | 1 of 3 touched | 31–55 s | — | — | — |
| Gemini arm B, saved | 8 | 7 of 8 | 80–150 s | — | — | — |
| Local only, Sprint 13 calibrated replay | 2 recommended, 10 review | — | ≤ 60 s | — | — | — |
| **Hybrid, 60 s limit** | **1 recommended, 7 review, 0 rejected, 5 refused** | 0 of 0 | 31 s recommended; review 43–59 s | 364 s | 25 | 3.25 GB |
| **Hybrid, 90 s podcast stories** | **2 recommended, 10 review, 0 rejected, 0 refused** | 0 of 1 | 31 s and 88 s recommended; review 43–89 s | 608 s | 30 | 3.24 GB |

- **Grounding.** Every clip is built on real transcript rows, and no clip was invalid (0 rejected).
- **Duplication.** Largest word likeness between kept clips: 0.05. Repeats are held back.
- **Refusals.** At 60 s, five Gemini moments could not be cut down without losing meaning, so they were refused rather than truncated. At 90 s, none were.
- **AI reading of the recommended clips:**
  - **20–51 s, both limits:** the host's scripted introduction to the episode. Complete and standalone, but a summary, not a highlight.
  - **1,344–1,433 s, 90 s limit only:** a complete story with a clear ending ("never quite met the reality").
- **Review tier.** The rest stay in review, mostly flagged "questionable payoff (partial)". That is the same checker doubt the owner's blind rating is meant to settle (EDT-018).

### Blind review pages, now with audio (EVL-016)

| Page | Clips | Location |
| --- | --- | --- |
| The 22 English v2 candidates (same set and order as Sprint 13, page `110dcb9be3e5`) | 22 excerpts, 38–94 s, 20.4 min in all | `storage/validation/sprint14/blind-review/review.html` |
| Hybrid 90 s candidates (page `8a54114871ae`) | 15: 2 recommended, 10 review, 3 held back | `storage/validation/sprint14/blind-review-hybrid/review.html` |

- **Music:** no excerpt overlaps the excluded music.
- **Headless Chrome check** of the 22-clip page, with a throwaway profile:
  - all 22 excerpts load and play;
  - decisions are hidden before submission;
  - Submit stays disabled until every clip has its three answers;
  - Submit downloads `ratings.json` with 22 complete entries, then shows the 22 decisions.
- **What the page text shows:** no model, rank or checker word appears before submission. The one match for "Gemini" is NASA's Project Gemini in the conversation.

## Phase 3 · Silent visual clips (EVD-029)

**Manual nomination.** New: `POST /api/projects/{id}/visual-clips`, and a **Mark a visual moment** form under the full-video player.
- **Times:** "Start here" and "End here" take the playhead time; you can also type it.
- **What is stored:** a one-cut story with:
  - `captionsEnabled: false` and no caption track;
  - `generationOrigin: manual-visual`, `selectionSource: owner` and `transcriptRows: null`;
  - the badge "Visual moment · marked by you".
- **Captions:** nothing is recognised or burned in unless the user turns captions on in the editor.
- **Audio:** the source audio is kept.

**Automatic visual candidates.** `evidence.to_clip` output now takes the same captionless story path. It keeps its own origin, `local-evidence`, and its own badge, "Visual moment · found locally". Manual marking and automatic discovery are never merged. A manually marked boil-over is not evidence of autonomous discovery.

**Verified offline:**
- **Unit test.** A marked moment renders through `engine process` at 1080 × 1920 and 1.4 s. It has the source's own tone, no burned-in text and 0 s of speech recognition. A range past the source end is refused (422).
- **Browser suite `visual`, 3 of 3:**
  - marks 12–18 s from the playhead and shows the badge;
  - opens the story editor;
  - approves and exports a 6 s portrait clip with audio whose tone matches the source at that moment, and no recognition.

## Phase 4 · Malayalam end-to-end on Paalukachal (live Studio, no Gemini)

**The job.** In the live Studio: "Highlights without AI (offline)" with local clip building. Result: 0 recommended, 8 for review, 2 refused. All 8 are vlog-policy stories grounded on Sherpa rows. It matches the Sprint 13 offline run.

**Owner's work preserved.** The owner's existing clip ("Unboxing the Apartment", approved, revision 3) has the same timeline hash before and after.

**Two review stories approved and exported as samples**, with automatic framing. One had its title edited first.

| Sample | Length | Size | Loudness | Recognition | Gemini |
| --- | --- | --- | --- | --- | --- |
| 715 s story (4 cuts), title edited | 50.0 s | 1080 × 1920, audio and video lengths equal | −16.0 LUFS, true peak −3.0 dB | 0 s, stored Malayalam captions reused | 0 tokens |
| 106 s story | 56.5 s | 1080 × 1920, audio and video lengths equal | −16.2 LUFS | 0 s | 0 tokens |

The files are `storage/studio/jobs/33f8d06b…/run-*/clip-01.mp4` and `storage/studio/jobs/bc3c8aa7…/run-*/clip-01.mp4`.

**What the samples showed:**
- **Malayalam script.** It renders correctly. One word, "ഇിവരല്ലേ", shows an orphaned vowel sign. The recogniser wrote it that way, so it is a recognition error, not a rendering one.
- **Caption wall (CAP-016, fixed offline).** Each Sherpa row is up to 12 s of unpunctuated speech, and became one cue. The Studio job saved those cues with the candidate, and saved captions count as the user's, which are rendered exactly. So the samples burn in a 7-line block over the faces.
  - **The fix:** the worker now cuts recognised cues into two-line screens before saving them. Every word is kept in order, and times are shared by length because Sherpa has no word times.
  - **On the real 715 s cue:** 22 words over 12 s become 4 screens.
  - **Status:** unit-tested. It reaches Studio only after the next restart, and the 8 candidates already saved keep their long cues.
- **Automatic framing (RFM-008).** It found too little single-face coverage on every cut and fell back to the full picture with bars. Group framing (RFM-006) is opt-in, is applied only by new analyses, and is not set in the live configuration.
- **Owner reference page.** `storage/validation/reference/vlog-730ee996/transcribe.html`. Checked headlessly:
  - its three excerpts play (57, 44 and 60 s);
  - "Start from the recogniser's draft" fills the text;
  - Save writes `reference.txt` in the scorer's format, labelled draft or blank.

  Test text went only to a throwaway profile. The real `reference.txt` is untouched.

## Phase 5 · Release readiness review

| Area | State on December 10 |
| --- | --- |
| YouTube source acquisition | Works (owner vlogs downloaded earlier); unchanged |
| Language and content type | Works; the vlog policy follows Malayalam or a vlog category |
| Local analysis | Works live (rules route on Paalukachal; local model on English, Sprint 11) |
| Hybrid analysis | Built and replayed offline; **live Gemini route closed** until a capability check (PRV-012) |
| Needs-review recommendations | Live: 8 labelled review stories on Paalukachal, none silently verified |
| Manual and automatic clip creation | Manual range clips and visual moments work; automatic visual discovery stays out of production |
| Silent visual clips | Built, unit- and browser-verified; live after the next restart |
| Captions | Malayalam renders; long recogniser cues fixed offline (CAP-016); timing is approximate without word times |
| Framing | Falls back to the full picture on the vlog (RFM-008) |
| Audio | Loudness normalised within the gate; original audio kept |
| Preview and export | Works; 2 live portrait exports |
| Cancellation and recovery | Unchanged; covered by the transcript suite |
| 480p workflow | Unchanged |

## Verification

| Check | Result |
| --- | --- |
| Backend unit tests | 438 of 438 |
| `npx tsc --noEmit` | clean |
| Browser regression (sandbox, isolated production build) | 159 of 159 checks in 12 suites: provider 6, download 3, language 4, smoke 6, timeline 14, history 33, shortcuts 29, captions 11, workspace 26, export 13, transcript 11, visual 3 (new); TST-010 did not recur; sandbox provider usage none |
| Provider usage | none; ledger `calls: []` before and after, 0 YouTube seconds |

## Release-critical blockers

1. **PRV-012 and budget.** The live hybrid route needs one structured-output check and a reservation cap of at least 26,562 tokens. Both need owner approval.
2. **EDT-018.** The owner's ratings on the two blind pages.
3. **CAP-016.** Restart to bring caption shaping live. Saved Paalukachal candidates need a fresh run, or captions rebuilt.
4. **RFM-008.** Vlog framing falls back to the full picture.
5. **CAP-012.** The owner's three Malayalam references.
6. **EVD-029.** Automatic visual discovery is not in production. Manual marking covers the boil-over case.
