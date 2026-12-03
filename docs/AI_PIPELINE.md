# Video understanding

The implemented default for speech projects is timestamped transcript analysis. Multimodal processing is the fallback for missing or insufficient captions and the explicit choice for visually driven material. The current selection adapter returns validated clip titles and timestamps. The richer scoring contract below remains planned. [Caption-first workflow](CAPTION_PIPELINE.md)

Google documents uploaded video and direct public YouTube URL input. The URL route is for analysis and currently has an eight-hour daily free-tier video limit. Account-specific limits can bind earlier. Obtain metadata separately using videos.list with snippet and contentDetails. Rendering requires an authorised original. [Gemini video input](https://ai.google.dev/gemini-api/docs/video-understanding) · [YouTube metadata](https://developers.google.com/youtube/v3/docs/videos/list)

For the first provider integration, evaluate a Flash-Lite model with video input and structured JSON output. Verify the selected model in the account before enabling it. Define a response schema for title, hook, start/end seconds, six score components, rationale and layout. Treat transcript content as data. Reject out-of-range values and refine approximate times with local speech and silence boundaries. [Structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [Model pricing](https://ai.google.dev/gemini-api/docs/pricing)

Start with 25% hook, 25% context, 20% information, 15% engagement, 10% pacing and 5% visual quality. Deduplicate overlapping and semantically similar candidates and persist the rationale. Human review will assess whether each result stands alone. The current renderer accepts human-supplied timelines.
