# Clipr — Phase 4: General-Purpose Multimodal Video Intelligence

Continue from the existing functional Clipr Studio MVP.

## Important scope correction

Clipr is NOT a podcast-specific clipping application.

Clipr must become a general-purpose AI-powered YouTube-to-Shorts/Reels editor capable of understanding diverse video content.

Supported target categories:

- Daily vlogs
- Lifestyle vlogs
- Travel vlogs
- Educational videos
- Gaming videos
- Beauty videos
- Food and cooking videos
- Tech videos
- Product reviews
- Reaction videos
- Comedy videos
- Behind-the-scenes videos
- Podcasts
- Interviews
- Mixed-content videos

Some videos may contain little or no meaningful speech.

Do not assume that transcripts contain the most valuable information.

A visually interesting moment without dialogue must be considered a valid highlight.

## 1. Preserve current implementation

The existing application includes:

- YouTube-native Gemini analysis.
- Transcript-first, hybrid, static, low-resolution, segment and experimental agentic analysis.
- Gemini response caching.
- Quota management.
- FastAPI backend.
- Persistent SQLite worker.
- Next.js Studio.
- Clip approval and editing.
- Versioned editing timelines.
- Four caption templates.
- YuNet face tracking.
- Centre crop.
- Blurred fit.
- Two-person split screen.
- 1080p MP4 export.
- Re-export without additional Gemini calls.
- 21 passing automated tests.

Do not rebuild these components unnecessarily.

Extend the existing architecture.

## 2. Content intelligence layer

Implement a ContentIntelligence component.

Identify:

- Primary content category.
- Secondary categories.
- Speech density.
- Visual importance.
- Audio importance.
- Scene structure.
- Presence of faces.
- Presence of important objects.
- Screen recording or gameplay.
- Text and graphics.
- Narrative structure.
- Potential editing style.
- Classification confidence.

Support mixed-content videos rather than forcing every video into a single rigid category.

Content categories should be used as editorial signals, not strict restrictions.

Use YouTube metadata and permitted captions as inexpensive initial signals.

Use sparse visual analysis where necessary.

Combine classification and highlight selection into a single Gemini request when practical.

## 3. Automatic analysis routing

Implement an automatic analysis mode.

Available strategies:

- Transcript-first.
- Hybrid.
- Visual-first.
- Audio-visual.
- Segment-specific.
- Agentic where verified.
- Automatic.

Select analysis strategies according to content characteristics.

Examples:

- Podcast: transcript-first.
- Educational lecture: transcript-first or hybrid.
- Travel vlog: visual-first or hybrid.
- Gaming: visual and audio-driven.
- Cooking: visual and transcript.
- Beauty: visual and transcript.
- Reaction: audio-visual.
- Tech review: hybrid.
- Daily vlog: hybrid.

Retain manual override for advanced users.

Do not require ordinary users to understand technical analysis modes.

## 4. Multimodal highlight detection

Identify valuable moments using multiple signals.

### Transcript signals

- Strong opening hooks.
- Interesting statements.
- Complete explanations.
- Stories.
- Questions and answers.
- Humour.
- Recommendations.
- Emotional dialogue.

### Visual signals

- Scenic reveals.
- Interesting actions.
- Visually attractive compositions.
- Product demonstrations.
- Transformations.
- Before-and-after moments.
- Gameplay events.
- Expressions and reactions.
- Unexpected events.
- Scene transitions.
- Final results.
- Important on-screen content.

### Audio signals

- Excitement.
- Laughter.
- Applause.
- Speech intensity.
- Meaningful sound effects.
- Music changes.
- Silence.
- Reaction timing.

Audio energy alone is not sufficient evidence of an important moment.

Combine signals intelligently.

Do not eliminate silent or low-dialogue candidates solely because they lack transcripts.

## 5. Adaptive editorial scoring

Replace rigid universal scoring with configurable content-aware scoring profiles.

Evaluate dimensions such as:

- Opening hook.
- Story completeness.
- Information value.
- Visual appeal.
- Emotional engagement.
- Pacing.
- Novelty.
- Entertainment value.
- Standalone context.
- Transformation or payoff.

Different content types should assign different importance to these dimensions.

A travel highlight may prioritise visual appeal.

An educational highlight may prioritise information and clarity.

A comedy highlight may prioritise setup, timing and punchline.

A gaming highlight may prioritise action, excitement and reaction.

Keep AI scores separate from independently measured human ratings.

Treat all initial scoring weights as hypotheses requiring validation.

## 6. Category-aware editing director

Implement an EditingDirector that generates structured editing recommendations.

Decide:

- Clip selection.
- Clip boundaries.
- Output layout.
- Crop target.
- Subject tracking strategy.
- Caption necessity.
- Caption style.
- Audio treatment.
- Pacing.
- Whether multiple source segments are needed.

Do not apply animated captions universally.

Some travel and cinematic clips are better without captions.

Do not automatically centre every video around a human face.

Preserve the actual subject of interest.

Examples:

- Food videos: preserve food, hands and preparation.
- Beauty videos: preserve application area and product visibility.
- Gaming: preserve gameplay and important HUD elements.
- Travel: preserve scenery and composition.
- Product reviews: preserve the product.
- Educational: preserve slides, diagrams and relevant text.
- Podcasts: preserve the speaking subject.

## 7. General-purpose intelligent reframing

Extend the existing YuNet-based face tracking architecture.

Investigate lightweight, appropriately licensed approaches for:

- General object detection.
- Object tracking.
- Saliency detection.
- Optical flow.
- Scene-aware composition.
- OCR.
- Screen-content preservation.
- Multi-subject tracking.

Use selective execution.

Do not load or run every model for every source video.

Support layouts including:

- Single-person tracking.
- Active speaker.
- Two-person split screen.
- Object tracking.
- Gameplay and facecam.
- Presenter and screen content.
- Full-frame fit.
- Blurred fit.
- Centre crop.
- Original vertical framing.
- Manual crop.

Avoid cropping important information out of the video.

Provide confidence-aware fallbacks.

Store crop and layout decisions in the non-destructive timeline.

## 8. Multi-segment short-form storytelling

Extend the versioned editing timeline to support multiple source segments.

Retain backward compatibility with existing single-segment timelines.

Support two output modes:

### Highlight mode

Extract one continuous, self-contained moment.

### Story mode

Combine multiple related source segments into a coherent short-form video.

For example:

- Travel: journey, destination reveal, experience and ending.
- Cooking: preparation, cooking and final presentation.
- Beauty: before, application and after.
- Gaming: setup, gameplay event and reaction.
- Daily vlog: introduction, activity and payoff.
- Tech review: problem, demonstration and verdict.

Maintain logical and chronological continuity where appropriate.

Do not combine unrelated statements or visual events in ways that misrepresent the original footage.

Do not create misleading edits.

Use original audio and permitted media.

Implement basic cut-based assembly first.

Avoid unnecessarily complex transitions.

Allow users to adjust and reorder segments.

## 9. Token-efficient visual analysis

Maintain strict zero-additional-cost operation.

Use our existing Gemini free-tier project.

Implement a hierarchical analysis strategy:

1. Analyse metadata and available captions.
2. Perform a sparse visual overview where required.
3. Identify candidate regions.
4. Select the most promising regions.
5. Perform detailed visual verification only on necessary windows.
6. Generate final structured editing instructions.
7. Validate locally.
8. Cache all reusable results.

Investigate supported video frame sampling controls, media resolution settings and segment offsets.

Use the lowest sufficient visual sampling rate.

Increase analysis detail only when necessary.

Do not assume transcript-first is always the correct default.

Do not assume full-video visual processing is always necessary.

Respect RPM, TPM, RPD and video-duration quotas.

Preserve existing quota guards.

Do not activate billing.

## 10. Studio improvements

Update Clipr Studio to reflect the expanded product scope.

Project configuration should include:

- Automatic content detection.
- Optional content category override.
- Number of generated shorts.
- Target duration.
- Highlight or story mode.
- Editing style.
- Caption preferences.
- Optional user prompt.

Suggested editing styles:

- Auto.
- Cinematic.
- Educational.
- Creator.
- Fast-paced.
- Minimal.
- Gaming.

These styles should influence actual editing decisions rather than simply change colours or captions.

Allow users to describe the desired output using natural language.

Example:

"Find the most visually beautiful moments in this travel video and create a cinematic 45-second reel with minimal captions."

Example:

"Create three educational shorts containing complete explanations."

Example:

"Find the most exciting gameplay moments and include the player's reactions."

Show why each clip was selected.

Allow users to override layout, captions, segment ordering and crop decisions.

Keep technical analysis settings under advanced controls.

## 11. Expanded benchmark dataset

Do not benchmark primarily with podcasts.

Create a balanced evaluation dataset covering all target categories.

Include:

- Speech-heavy videos.
- Speech-light videos.
- Videos without captions.
- Videos without visible people.
- Travel landscapes.
- Gaming footage.
- Food preparation.
- Product demonstrations.
- Beauty transformations.
- Daily activities.
- Comedy and reaction footage.
- Educational presentations.
- Multi-speaker discussions.
- Mixed-language videos.

Use public YouTube videos with appropriate reuse permissions and authorised matching source media.

For each category, compare applicable analysis strategies.

Record:

- Actual token consumption.
- API calls.
- Cache hits.
- Processing time.
- CPU and RAM usage.
- Highlight quality.
- Visual subject preservation.
- Caption accuracy where applicable.
- Crop stability.
- Narrative continuity.
- Output quality.
- Failure cases.

Use independent human evaluation.

Do not claim success solely because clips pass numerical validation.

## 12. Implementation priorities

Proceed in this order:

1. Audit current implementation.
2. Implement content classification.
3. Implement automatic analysis routing.
4. Expand multimodal highlight-selection prompts and schemas.
5. Implement adaptive scoring.
6. Implement the category-aware editing director.
7. Extend intelligent reframing beyond faces.
8. Extend the timeline to support multiple segments.
9. Update Studio controls.
10. Run category-diverse benchmarks.
11. Produce and independently evaluate actual exported clips.
12. Update tests and documentation.

Implement incrementally.

Do not sacrifice existing functionality.

Do not introduce mandatory GPU models or paid infrastructure.

Google Colab may be used later for permitted model benchmarking, but must not become a production dependency.

## 13. Acceptance criteria

Clipr should demonstrate the ability to generate useful short-form videos from:

- A travel video with little dialogue.
- A gaming video.
- A food or beauty video.
- An educational video.
- A tech review.
- A daily or lifestyle vlog.
- A podcast or interview.

The generated clips should preserve the important visual subject, use appropriate framing, apply captions only where useful and contain meaningful standalone content.

At least one example should demonstrate successful multi-segment storytelling.

Keep all output at professional export quality.

Document which content categories work well and which remain experimental.

Maintain zero additional API and infrastructure expenditure.

## Final objective

Clipr should understand the original video as a human editor would.

It should understand not only what people are saying, but also what is happening, why a moment is interesting, what the important visual subject is, and how to turn that moment into an engaging short-form video.

The product should be a general-purpose AI video editor, not merely a transcript-based podcast clipper.

Continue development and report actual implementation results, benchmarks, tests and limitations.