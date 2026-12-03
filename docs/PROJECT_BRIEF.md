# Project: AI-Powered YouTube Shorts & Reels Generator

## 1. Project vision

Build a modern AI-powered video editing application inspired by:

- https://www.opus.pro/
- https://klap.app/
- https://vizard.ai/

The application should automatically transform long-form YouTube videos and uploaded videos into engaging, professionally edited short-form videos suitable for YouTube Shorts, Instagram Reels and TikTok.

The primary objective is to achieve high-quality output with **zero additional monthly expenses**, using our existing infrastructure, subscriptions and open-source technologies.

This should eventually become a production-quality application, not just a collection of scripts or a basic AI wrapper.

Do not blindly copy competitor interfaces. Build a distinctive product with a modern, minimal and intuitive user experience.

## 2. Existing resources

### Oracle Cloud Infrastructure

We have an existing Oracle Cloud server with the following last-known configuration:

- Ubuntu 22.04.
- 200 GB boot volume.
- Approximately 180 GB available disk space.
- Nginx reverse proxy.
- Let's Encrypt SSL certificates.
- PM2 and systemd process management.
- Existing Next.js applications: TradeAi and Wedding Picker.
- Previous attempts to create an Ampere A1 instance failed due to regional capacity constraints.

The exact CPU, architecture and RAM configuration must be verified before deployment.

Important constraints:

- Do not disrupt existing applications.
- Do not modify existing Nginx configurations without approval.
- Do not modify existing databases.
- Do not provision paid cloud resources.
- Do not perform destructive server operations.
- Video processing must have configurable CPU, memory, storage and concurrency limits.

### AI resources

We currently have:

- ChatGPT Plus subscription.
- Codex access for AI-assisted development.
- Google AI Pro / Gemini Pro subscription.
- Gemini API free-tier access, subject to verification of account quotas.
- Potential Gemini API credits included with our subscription, subject to eligibility verification.

ChatGPT Plus does not provide free OpenAI API access. Do not introduce paid OpenAI API dependencies.

Use Gemini as the primary AI provider for video understanding and intelligent clip selection.

Verify the current official Gemini API documentation, supported models, video input capabilities, structured output support and pricing before implementation.

Do not assume that a Gemini consumer subscription provides unlimited API access.

### Local development

Development can be performed on our existing local computer, including a MacBook Air.

The processing engine should support macOS and Ubuntu Linux.

No additional cloud services, student benefits, paid APIs or subscriptions should be required during the initial implementation.

## 3. Core product workflow

The expected user journey is:

1. User creates a new project.
2. User enters a YouTube URL or uploads a source video.
3. Application retrieves available video metadata.
4. Gemini analyses the video.
5. AI identifies potentially engaging moments.
6. AI generates structured clip recommendations.
7. Application validates the recommended timestamps.
8. Processing engine extracts the selected clips from authorised source media.
9. Speech recognition generates accurate word-level timestamps.
10. Computer vision detects and tracks subjects.
11. Application automatically reframes clips into vertical format.
12. Animated captions are generated.
13. Videos are rendered.
14. User previews generated clips.
15. User manually adjusts captions, cropping or clip duration if necessary.
16. User exports the final MP4 videos.

The entire pipeline should eventually be automated.

## 4. MVP scope

Implement the following features:

- YouTube URL input.
- Local video upload.
- Video metadata retrieval.
- Project management.
- Gemini-powered video analysis.
- AI highlight identification.
- AI-generated clip titles.
- Clip ranking and editorial scores.
- Automatic generation of 3–10 clips per source video.
- Configurable clip duration.
- Automatic vertical reframing.
- Face detection and tracking.
- Accurate automatic captions.
- Multiple caption templates.
- Clip preview.
- Manual clip trimming.
- Manual crop adjustment.
- Caption editing.
- Processing progress indicators.
- Background processing.
- Failed-job retries.
- Individual clip download.
- Batch clip download.
- 1080p MP4 export.
- No mandatory watermark.

Initial target content:

- Podcasts.
- Interviews.
- Educational videos.
- Talking-head videos.
- Tutorials.
- Discussions.
- Motivational speeches.

Do not optimise for sports, movies, complex cinematic footage or gaming highlights in the initial release.

## 5. Technical architecture

Use a modular monorepo architecture.

### Frontend

- Next.js with App Router.
- TypeScript with strict mode.
- Tailwind CSS.
- shadcn/ui.
- Lucide icons.
- TanStack Query where useful.
- Native HTML5 video playback.
- Canvas or CSS overlays for interactive video previews.

Use current stable, mutually compatible dependencies.

### Backend

- Python.
- FastAPI.
- Pydantic for schema validation.
- SQLAlchemy or another lightweight database abstraction.
- SQLite with WAL mode initially.
- Persistent background job processing.
- REST API.
- Server-Sent Events or another lightweight mechanism for real-time progress updates.

Avoid unnecessary infrastructure such as Kubernetes, Redis, PostgreSQL and distributed microservices during the MVP.

Introduce them only if justified by actual requirements.

### AI integration

- Official Google Gemini SDK.
- Configurable Gemini model selection.
- Structured JSON responses.
- Schema validation.
- Token usage tracking.
- Rate-limit handling.
- Retry policies.
- Response caching.
- Configurable daily usage limits.
- Hard budget controls.

### Video processing

- FFmpeg.
- FFprobe.
- OpenCV.
- MediaPipe or an equivalent lightweight face detection model.
- PySceneDetect.
- Whisper.cpp or Faster-Whisper.
- Silero VAD where useful.
- ASS/libass for subtitle generation and rendering.

Benchmark available transcription implementations before selecting the production default.

Prefer Whisper.cpp with hardware acceleration where appropriate for Apple Silicon. Evaluate CPU-optimised alternatives for Oracle Linux deployments.

### Storage

Use the existing filesystem initially.

Separate storage into:

- Source videos.
- Temporary files.
- Proxy videos.
- Audio files.
- Transcripts.
- AI analysis results.
- Crop tracking metadata.
- Generated previews.
- Final exports.

Implement configurable storage limits and automatic cleanup of temporary files.

Design a storage abstraction so object storage can be introduced later without rewriting the application.

## 6. Suggested project structure

```text
ai-shorts/
├── apps/
│   └── web/
│       ├── app/
│       ├── components/
│       ├── features/
│       ├── hooks/
│       ├── lib/
│       └── types/
├── services/
│   └── api/
│       ├── app/
│       │   ├── api/
│       │   ├── core/
│       │   ├── models/
│       │   ├── schemas/
│       │   ├── services/
│       │   └── workers/
│       ├── migrations/
│       └── tests/
├── packages/
│   └── contracts/
├── engine/
│   ├── ingestion/
│   ├── metadata/
│   ├── transcription/
│   ├── intelligence/
│   ├── segmentation/
│   ├── tracking/
│   ├── reframing/
│   ├── captions/
│   ├── rendering/
│   └── quality/
├── storage/
├── scripts/
├── infrastructure/
├── benchmarks/
├── docs/
├── .env.example
├── AGENTS.md
└── README.md
```

This is a proposed structure. Improve it where justified, but avoid unnecessary complexity.

## 7. YouTube ingestion

Investigate and document the officially supported approaches for YouTube integration.

The application should distinguish between:

- Video analysis using a YouTube URL.
- Video metadata retrieval.
- Access to actual source media for editing.

Gemini may support direct analysis of public YouTube URLs. Verify this against the current official API documentation.

For rendering, the application needs authorised access to the actual video file.

Support original uploads and permitted media import methods.

Do not bypass YouTube access controls, DRM, authentication requirements or platform restrictions.

Do not build a production dependency around unauthorised video downloading.

Require users to confirm they own the content or have appropriate rights to edit and republish it.

Keep ingestion modular so additional permitted source providers can be introduced later.

## 8. AI video understanding engine

This is the most important part of the product.

The AI should understand the content rather than simply divide a video into equal-duration segments.

Use Gemini to identify:

- Strong opening hooks.
- Interesting statements.
- Complete stories.
- Educational insights.
- Surprising information.
- Emotional moments.
- Funny moments.
- Questions and answers.
- Controversial opinions.
- Valuable advice.
- Visually engaging moments.
- Self-contained explanations.

The generated clips must make sense independently of the original long-form video.

Avoid clips that:

- Begin halfway through a sentence.
- End before completing an idea.
- Require excessive missing context.
- Contain lengthy silence.
- Contain introductions without useful information.
- Repeat substantially similar content.
- Have weak opening hooks.

Where supported, use direct Gemini video analysis to identify candidate clips.

Do not unnecessarily transcribe and process the entire original video if selected clips alone can be processed accurately.

However, implement full-transcript analysis as a configurable fallback.

## 9. Structured AI output

Use validated structured responses rather than unstructured text.

Example:

```json
{
  "videoSummary": "A discussion about software engineering.",
  "language": "en",
  "clips": [
    {
      "id": "clip-001",
      "title": "The biggest mistake developers make",
      "startSeconds": 124.5,
      "endSeconds": 168.2,
      "hook": "Most developers make this mistake.",
      "summary": "The speaker explains a common mistake.",
      "category": "educational",
      "recommendedLayout": "single-speaker",
      "scores": {
        "hook": 94,
        "context": 90,
        "information": 92,
        "engagement": 85,
        "pacing": 88
      },
      "overallScore": 90,
      "selectionReason": "Strong opening and complete explanation."
    }
  ]
}
```

Validate:

- Start and end timestamps.
- Actual video duration.
- Minimum and maximum clip duration.
- Duplicate clips.
- Excessive overlap.
- Missing context.
- Sentence boundaries.
- Invalid AI output.

Treat Gemini timestamps as approximate recommendations.

Refine them using actual media timestamps, speech recognition and voice activity detection.

Never assume AI-generated timestamps are perfectly accurate.

## 10. Clip ranking system

Implement an explainable editorial scoring system.

Initial suggested weights:

- Opening hook: 25%.
- Standalone context: 25%.
- Information value: 20%.
- Emotional engagement: 15%.
- Pacing: 10%.
- Visual quality: 5%.

Scores should be configurable.

Label these as editorial or engagement-potential scores, not guaranteed virality predictions.

Store the individual score components and selection rationale.

Implement semantic similarity checks to prevent generating multiple clips that communicate essentially the same idea.

## 11. Intelligent reframing

Convert horizontal videos into vertical 9:16 videos without blindly cropping the centre.

### Single speaker

- Detect the face.
- Track the subject across frames.
- Maintain appropriate headroom.
- Preserve natural framing.
- Smooth crop movements.
- Avoid sudden zooming or camera jumps.

### Multiple speakers

Design the architecture to support:

- Active speaker detection.
- Automatic speaker switching.
- Split-screen layouts.
- Multiple tracked subjects.
- Wide framing when required.

Face detection alone must not be treated as active speaker detection.

Implement single-speaker tracking first. Add more advanced speaker detection after validating the basic engine.

### Screen recordings

Eventually support layouts that preserve screen content and the presenter's face.

### Fallback modes

When reliable tracking is unavailable, support:

- Centre crop.
- Fit with blurred background.
- Manual crop.
- Fixed subject framing.

Store reframing decisions separately from rendered video files.

This allows non-destructive editing and re-rendering.

## 12. Caption engine

Generate accurate, word-level timestamps using local speech recognition.

Initially support:

- English.
- Malayalam.
- Hindi.
- English and Malayalam mixed speech.
- English and Hindi mixed speech.

Multilingual and mixed-language accuracy must be benchmarked rather than assumed.

Caption capabilities:

- Word-by-word highlighting.
- Sentence-level captions.
- Configurable font.
- Configurable text size.
- Text colour.
- Highlight colour.
- Text background.
- Stroke and shadow.
- Position adjustment.
- Maximum words per caption.
- Automatic line wrapping.
- Safe-area positioning.
- Manual transcript correction.

Create at least four original caption templates:

1. Minimal.
2. Bold creator.
3. Karaoke word highlight.
4. Dynamic emphasis.

Support Malayalam and other Indian scripts with appropriately licensed Unicode fonts and correct text shaping.

Use FFmpeg and ASS/libass for initial final rendering.

Ensure preview styling matches the exported video as closely as possible.

Do not download or use copyrighted proprietary fonts without an appropriate licence.

## 13. Video rendering engine

Use FFmpeg as the primary rendering engine.

Output defaults:

- Resolution: 1080 × 1920.
- Aspect ratio: 9:16.
- Container: MP4.
- Video codec: H.264.
- Audio codec: AAC.
- Pixel format: yuv420p.
- Frame rate: configurable, with 30 fps as an initial default.
- Web-optimised MP4 output.
- Configurable encoding quality.
- No watermark by default.

Implement:

- Accurate trimming.
- Audio normalisation.
- Crop and scale.
- Dynamic crop positioning.
- Caption overlays.
- Optional silence removal.
- Optional background blur.
- Fade-in and fade-out where appropriate.

Use hardware-accelerated encoding when available and benchmark quality against software encoding.

Avoid re-encoding the entire source video unnecessarily.

Generate lightweight preview proxies where useful.

Use safe subprocess argument handling. Never interpolate user-provided input directly into shell commands.

## 14. Non-destructive editing model

Do not make rendered MP4 files the only representation of an edited clip.

Create a structured editing timeline.

Example:

```json
{
  "version": 1,
  "sourceId": "video-001",
  "startSeconds": 124.5,
  "endSeconds": 168.2,
  "output": {
    "width": 1080,
    "height": 1920,
    "fps": 30
  },
  "layout": {
    "type": "single-speaker",
    "cropKeyframes": []
  },
  "captions": {
    "template": "word-highlight",
    "position": "lower-middle",
    "words": []
  },
  "audio": {
    "normalise": true,
    "removeSilence": false
  }
}
```

The editing timeline should be the source of truth.

The renderer executes the editing instructions.

The user should be able to modify the timeline without modifying the original source file.

## 15. Background processing

Implement a persistent job system without requiring Redis initially.

Suggested job states:

- Queued.
- Validating.
- Analysing.
- Selecting clips.
- Preparing media.
- Transcribing.
- Detecting subjects.
- Generating captions.
- Rendering.
- Completed.
- Failed.
- Cancelled.

Requirements:

- Persistent progress.
- Job cancellation.
- Configurable retries.
- Timeout handling.
- Structured error messages.
- Crash recovery.
- Idempotent processing.
- Intermediate-result caching.
- Resume from completed stages where practical.
- Prevention of duplicate processing.
- Configurable concurrency.

Default to one active processing job at a time.

The worker must be separable from the API so it can eventually run on another machine.

## 16. Frontend and UI/UX expectations

The application must feel like a modern video editing SaaS, not an AI-generated admin dashboard.

Design principles:

- Minimal.
- Professional.
- Modern.
- Content-focused.
- Responsive.
- Accessible.
- Consistent visual hierarchy.
- High-quality typography.
- Intentional spacing.
- Clear interaction feedback.

Avoid:

- Excessive gradients.
- Unnecessary glassmorphism.
- Excessive rounded cards.
- Decorative dashboard metrics.
- Overuse of icons.
- Generic AI-style interfaces.
- Unnecessary animations.
- Excessive nesting.
- Fake statistics.
- Placeholder features presented as functional.

Use restrained animations that communicate actual state changes.

### Required screens

**Dashboard**

- New project action.
- YouTube URL input.
- Upload video action.
- Recent projects.
- Processing status.
- Generated clip count.
- Project thumbnails.
- Empty states.

**Project creation**

- Source selection.
- Video metadata.
- Clip duration preferences.
- Number of clips.
- Target aspect ratio.
- Language.
- Optional AI instructions.
- Caption preferences.

**Processing screen**

- Current processing stage.
- Overall progress.
- Completed stages.
- Clear errors.
- Retry and cancel controls.

Do not display invented progress percentages or estimated completion times.

**Generated clips screen**

- Vertical video previews.
- Clip title.
- Duration.
- Editorial score.
- Original timestamps.
- Selection rationale.
- Preview action.
- Edit action.
- Download action.
- Batch selection.

**Clip editor**

Build a desktop-oriented editing workspace with:

- Vertical video preview.
- Play/pause.
- Timeline scrubber.
- Start and end trim handles.
- Caption editor.
- Caption template selection.
- Crop adjustment.
- Layout controls.
- Undo and redo where practical.
- Export settings.

The initial editor should be focused and functional.

Do not attempt to recreate Premiere Pro or DaVinci Resolve.

**Settings**

- Gemini API configuration status.
- Usage limits.
- Storage usage.
- Processing configuration.
- Export defaults.
- Caption defaults.

Never expose API secrets in frontend code.

## 17. API design

Suggested endpoints:

```text
POST   /api/projects
GET    /api/projects
GET    /api/projects/{id}
DELETE /api/projects/{id}

POST   /api/projects/{id}/source
POST   /api/projects/{id}/analyse
POST   /api/projects/{id}/generate

GET    /api/projects/{id}/clips
GET    /api/clips/{id}
PATCH  /api/clips/{id}

POST   /api/clips/{id}/render
GET    /api/clips/{id}/download

GET    /api/jobs/{id}
POST   /api/jobs/{id}/cancel
POST   /api/jobs/{id}/retry
GET    /api/jobs/{id}/events

GET    /api/system/health
GET    /api/system/resources
GET    /api/system/usage
```

Improve these endpoints according to actual implementation requirements.

Ensure consistent response contracts and error handling.

Generate OpenAPI documentation through FastAPI.

## 18. Zero-additional-cost strategy

This is a strict architectural requirement.

Use Gemini only where AI reasoning or multimodal understanding adds meaningful value.

Use conventional algorithms for:

- Video encoding.
- Audio extraction.
- Cropping.
- Scene detection.
- Face tracking.
- Caption rendering.
- Silence detection.
- Timeline processing.

Implement:

- Gemini response caching.
- Content hashing.
- Duplicate request prevention.
- Configurable maximum video duration.
- Configurable maximum output clips.
- API token tracking.
- Daily usage limits.
- Free-tier-only mode.
- Hard budget enforcement.
- Local transcription.
- Local rendering.
- Temporary file cleanup.
- Resource-aware job scheduling.

If Gemini quota is exhausted, pause the relevant job or offer a configured local fallback.

Never silently switch to a paid API or billing tier.

Do not assume that all advertised free-tier features are available to our specific account.

## 19. Security and reliability

Implement appropriate baseline security.

Requirements:

- Validate uploaded file types and actual media formats.
- Validate source URLs.
- Protect against SSRF.
- Prevent path traversal.
- Prevent command injection.
- Restrict filesystem access.
- Use safe filenames.
- Limit file sizes.
- Limit source video duration.
- Limit concurrent jobs.
- Apply subprocess timeouts.
- Handle corrupted videos.
- Protect API keys.
- Redact secrets from logs.
- Validate all Gemini responses.
- Treat transcripts and video content as untrusted input.
- Prevent source-content prompt injection from overriding application instructions.
- Clean up failed-job temporary files.
- Use restricted worker permissions.

Initially configure the application for private development or authenticated personal use.

Do not expose unauthenticated video-processing endpoints publicly.

## 20. Oracle deployment requirements

Do not deploy until local functionality has been validated.

Before planning deployment, inspect the server using read-only commands:

```bash
uname -m
lscpu
nproc
free -h
df -h
uptime
lsblk
```

Verify:

- Available RAM.
- CPU architecture.
- CPU count.
- Available disk space.
- Existing process resource consumption.
- Existing application ports.
- FFmpeg availability.
- Compatible Python dependencies.

Use an isolated application directory.

Use separate environment variables, processes, storage and logs.

Configure CPU and memory limits for processing workers.

Start with a single concurrent worker.

Do not expose system resource details publicly.

Do not alter TradeAi or Wedding Picker.

Do not execute production deployment operations without explicit approval.

## 21. Testing and quality evaluation

Do not judge success merely by whether an MP4 file is generated.

Evaluate actual editorial and video quality.

Create a benchmark suite using authorised test footage covering:

- English single-speaker podcasts.
- Multi-speaker interviews.
- Malayalam videos.
- Malayalam-English mixed speech.
- Educational content.
- Low-quality audio.
- Videos without detectable faces.
- Videos with frequent scene changes.
- Already-vertical videos.
- Long landscape videos.

Measure:

- Gemini request count.
- Input and output tokens.
- Estimated API cost.
- Transcription speed.
- Peak RAM usage.
- CPU usage.
- Face detection accuracy.
- Crop stability.
- Caption accuracy.
- Caption synchronisation.
- Rendering duration.
- Output file size.
- Clip duration accuracy.
- Audio-video synchronisation.
- Editorial usefulness.

Include unit tests, integration tests and a repeatable end-to-end smoke test.

Clearly distinguish measured results from assumptions.

## 22. Development roadmap

### Phase 0 — Research and architecture

- Review official documentation.
- Inspect the current development environment.
- Verify available Gemini API capabilities.
- Verify free-tier limitations.
- Evaluate relevant open-source projects.
- Check software and model licences.
- Identify architectural risks.
- Create an implementation plan.
- Create architecture documentation.
- Define MVP acceptance criteria.

### Phase 1 — Core proof of concept

Build a standalone Python processing engine.

It should:

1. Accept an authorised local video.
2. Extract metadata.
3. Analyse the video using Gemini.
4. Generate validated clip recommendations.
5. Extract recommended clips.
6. Transcribe selected clips.
7. Generate captions.
8. Convert clips to vertical format.
9. Export playable MP4 files.

Provide a CLI interface.

Example:

```bash
python -m engine \
  --input ./samples/podcast.mp4 \
  --clips 5 \
  --min-duration 20 \
  --max-duration 60 \
  --output ./exports
```

Also investigate direct Gemini YouTube URL analysis as a separate ingestion path.

Do not build the complete frontend before validating this pipeline.

### Phase 2 — Intelligent editing

- Face detection.
- Subject tracking.
- Smooth vertical reframing.
- Scene-aware cropping.
- Improved timestamp precision.
- Caption templates.
- Audio normalisation.
- Clip ranking improvements.
- Non-destructive editing timelines.

### Phase 3 — Backend

- FastAPI.
- SQLite.
- Project management.
- Persistent job processing.
- Progress events.
- File management.
- API usage controls.
- Error recovery.

### Phase 4 — Frontend

- Next.js application.
- Design system.
- Project creation.
- Processing screen.
- Generated clips gallery.
- Video preview.
- Clip editor.
- Export controls.

### Phase 5 — Optimisation and deployment

- Benchmark resource usage.
- Optimise transcription.
- Optimise FFmpeg rendering.
- Validate storage cleanup.
- Configure resource limits.
- Prepare deployment documentation.
- Validate Oracle compatibility.
- Deploy only after approval.

## 23. Features excluded from the initial scope

Do not implement these initially:

- Payment processing.
- Subscription management.
- Public SaaS multi-tenancy.
- AI-generated B-roll.
- Generative video.
- AI voice cloning.
- Dubbing.
- Social media auto-posting.
- Advanced motion graphics.
- Full professional timeline editing.
- Distributed cloud infrastructure.
- Dedicated GPU infrastructure.
- Model training.

Focus on proving the core editing quality first.

## 24. Engineering guidelines

- Use clean, modular architecture.
- Follow separation of concerns.
- Use strict typing.
- Avoid premature abstraction.
- Avoid overengineering.
- Do not install unnecessary dependencies.
- Prefer maintainable code over clever code.
- Use meaningful names.
- Document architectural decisions.
- Maintain consistent formatting.
- Implement structured logging.
- Include robust error handling.
- Use environment-based configuration.
- Never commit credentials.
- Maintain a comprehensive `.gitignore`.
- Maintain `.env.example`.
- Keep generated videos and downloaded models out of Git.
- Verify dependency compatibility.
- Review third-party licences before reuse.
- Do not create fake implementations and mark them as completed.

Maintain these documents throughout development:

- `AGENTS.md`
- `README.md`
- `docs/ARCHITECTURE.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/PROJECT_STATUS.md`
- `docs/AI_PIPELINE.md`
- `docs/VIDEO_PROCESSING.md`
- `docs/COST_ANALYSIS.md`
- `docs/BENCHMARKS.md`
- `docs/DEPLOYMENT.md`
- `docs/DECISIONS.md`

Record completed work, known limitations, pending work and actual test results.

## 25. Initial acceptance criteria

The first functional prototype should be capable of:

- Accepting a long-form source video.
- Identifying at least three meaningful short-form clip candidates where suitable content exists.
- Returning valid, structured timestamps.
- Extracting clips accurately.
- Generating timestamped captions.
- Producing vertical MP4 videos.
- Preserving audio-video synchronisation.
- Completing without paid API calls.
- Reporting actual resource usage.
- Handling failures without corrupting source media.
- Running locally without additional cloud infrastructure.

Do not force the AI to generate low-quality clips just to satisfy a requested clip count.

## 26. Instructions for starting development

Start now.

First:

1. Inspect the current repository and development environment.
2. Determine whether the repository is empty or already contains relevant code.
3. Verify installed development tools.
4. Research current official Gemini API capabilities, free-tier quotas and direct YouTube URL support.
5. Evaluate Whisper.cpp versus Faster-Whisper for our hardware.
6. Evaluate lightweight face detection and tracking approaches.
7. Review relevant open-source implementations and their licences.
8. Identify the most efficient zero-additional-cost processing architecture.
9. Create `AGENTS.md` and the initial architecture and implementation documents.
10. Define a realistic, testable Phase 1 implementation plan.
11. Begin implementing the core Python proof of concept.
12. Run available tests and validate actual generated output.

Do not stop after generating documentation.

Proceed with implementation once the architecture is established.

If API credentials or authorised source videos are unavailable, continue implementing and testing all unaffected components. Clearly identify what remains unverified.

Do not fabricate API responses, benchmark results or successful end-to-end processing.

Do not request approval for routine local coding decisions.

Only request user intervention for genuine blockers, credentials, destructive changes, paid services, external deployment or decisions that materially affect the product.

## Final objective

Build an intelligent, resource-efficient alternative to OpusClip, Klap and Vizard using our existing Oracle Cloud infrastructure, Gemini capabilities, Codex and open-source technologies.

The AI should act as the director, while the deterministic video processing engine acts as the editor.

Prioritise actual output quality, intelligent clip selection, professional presentation, maintainability and zero additional operating expenses.

Build incrementally, test continuously and optimise based on measured results.