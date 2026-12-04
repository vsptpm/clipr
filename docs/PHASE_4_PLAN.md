# Phase 4 implementation plan

Clipr is a general-purpose editor for authorised YouTube footage. A useful highlight may depend on picture, audio, speech, or a combination. Silent reveals, actions and payoffs qualify. The [Phase 4 brief](PHASE_4_BRIEF.md) defines the product scope. The [handoff log](WORK_LOG.md) records implementation progress.

## Baseline audit · December 3, 2026

The verified code baseline is `b2a1b33` on `main`. All 21 tests passed again during the documentation audit. The previous Phase 3 browser and export checks remain recorded in [BENCHMARKS.md](BENCHMARKS.md).

| Area | Current behavior | Phase 4 gap |
| --- | --- | --- |
| Intake and routing | [YouTube engine](../engine/youtube.py) accepts a URL and a known duration. Automatic mode chooses transcript analysis when permitted captions qualify and low-resolution video otherwise. The CLI also offers hybrid, static, segment and experimental agentic modes. [Studio configuration](../studio/api.py) exposes auto, transcript, low and hybrid. | Classification by content and signals, reliable visual-first and audio-visual routing, and an explainable route decision. |
| Selection and quotas | [Hybrid analysis](../engine/hybrid.py) ranks transcript candidates and can verify a small number of visual windows. One window succeeded live. Batched windows and agentic calls have returned HTTP 503. [Quota routing](../engine/routing.py) handles model evidence, caching, backoff and budgets. | A shared editorial contract that represents speech, visual action and sound, independent of caption availability. |
| Editorial scoring | The engine validates timestamps and ranks by an AI editorial score. The [review tool](../engine/editorial_review.py) records blind human judgments independently. | Category-specific scoring profiles, validation of weights and reusable evidence behind each recommendation. |
| Reframing and export | [YuNet framing](../engine/reframe.py) supports single-face tracking and stable two-face layouts. [FFmpeg](../engine/media.py) supports manual and centre crop, blurred fit, split, caption templates and H.264/AAC export. | Confidence-based preservation of objects, hands, HUDs, slides, scenery and other subjects. Active-speaker inference needs its own evidence and benchmark. |
| Timeline and Studio | [Timeline validation](../engine/timeline.py) supports versions 1 and 2. A clip has one continuous source interval. Studio stores revisioned edits and renders approved cuts through the existing worker. | Ordered multi-segment stories, a category-aware director and Studio controls tied to editing decisions. |

## Delivery order

**Current checkpoint.** The initial implementation for steps 1–5 and full-frame preservation from step 6 is in place. Step 7 and the first Studio story controls in step 8 passed the deterministic two-cut export checkpoint. Live schema checks, narrative review and a wider acceptance dataset remain pending. [Verification and resume notes](WORK_LOG.md) · [Open tasks by ID](ROADMAP.md)

| Order | Planned increment | Exit check |
| --- | --- | --- |
| 1 | ContentIntelligence | Return a primary category, secondary categories and confidence. Capture speech density, visual and audio importance, scene structure, faces, objects, text, screen or gameplay evidence, narrative shape and likely editing style when known. |
| 2 | Automatic routing | Choose transcript-first, hybrid, visual-first, audio-visual or segment-specific analysis using evidence and confidence. Keep manual override and gate agentic on verified capability. Prove that silent action can reach a visual route and that captioned vlogs can also take a visual route. |
| 3 | Multimodal highlight contract | Capture source interval, hook, standalone context, payoff and supporting speech, visual or audio evidence. Reuse the existing Interactions request, cache and validators. Combine classification and selection when practical. Treat loudness as supporting evidence and validate that sound energy by itself cannot decide a highlight. |
| 4 | Adaptive editorial scoring | Define versioned scoring profiles for categories and mixed content. Preserve dimension scores, weights and rationale. Compare rankings against independent human ratings before making quality claims. |
| 5 | EditingDirector | Emit selection, bounds, layout, crop target, tracking policy, caption need and style, audio treatment and pacing. Keep the recommendations editable and show evidence and confidence. |
| 6 | General-purpose reframing | Start with full-frame and original-vertical preservation, then evaluate selective object/saliency, tracking and OCR methods. Test gameplay and facecam, slide readability, hands, products and scenery. Keep deterministic fallbacks and document licence and CPU cost for each proposed model. |
| 7 | Story timeline | Add ordered source segments in a compatible new schema. Keep v1/v2 continuous clips readable and renderable. Assemble basic cuts with original audio, remap clip-relative captions, and verify reorder, export and re-export without another analysis call. Review narrative continuity and whether the edit preserves source meaning. |
| 8 | Studio controls | Add automatic detection, category override, count, target length, highlight/story, editing styles, caption preferences and natural-language direction. Place technical modes under advanced controls. Expose reason, layout, crop, caption and ordering edits. |
| 9 | Benchmark and acceptance | Log rights provenance, request costs, quality and failures. Render an authorised sample per acceptance category and at least one story. Keep categories experimental until exports and independent review support a stronger claim. |

## Budget and quality gates

Use the existing free project and RPM, TPM, RPD and duration guards. Reuse local metadata and permitted captions, then use sparse overview requests only when needed. Inspect bounded windows only where more detail could change an edit. Include schema and prompt versions and analysis settings in cache identity. Check real usage and retain reported failures before enabling any experimental mode by default.

The balanced dataset should span daily and lifestyle vlogs, travel, education, gaming, beauty, cooking, tech and reviews, reactions, comedy, behind-the-scenes, podcasts, interviews and mixed formats. Include speech-light, captionless, person-free and mixed-language examples. Compare applicable routes on the same sources and constraints, and record tokens, calls, cache hits, elapsed time, CPU/RAM, subject preservation, caption accuracy where relevant, crop stability, continuity and overall export quality. Acceptance requires independently reviewed outputs for speech-light travel, gaming, food or beauty, education, tech review, daily or lifestyle vlog, and podcast or interview, plus one successful multi-segment story.
