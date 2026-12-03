# Cost and usage

Supplied local subtitles and a supplied timeline require zero provider calls. Remote caption retrieval consumes YouTube quota. Opt-in Gemini analysis reserves one local daily request and records returned token usage. Confirm billing is disabled and verify the configured model's quota before setting the free-project flag. [Pricing](https://ai.google.dev/gemini-api/docs/pricing) · [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

## Account and local limits

The owner confirmed this Google AI Studio project is on the free tier with no billing account configured. The December 3, 2026 dashboard values are preserved in [router.json](../engine/router.json). Clipr applies 80% utilisation to finite limits by default, including a 400-request daily ceiling for Flash Lite. It applies a conservative shared project envelope and groups advanced Gemini and Gemma requests as a local policy choice. Account traffic outside Clipr can consume the same provider limits. The SQLite ledger limits rolling-minute request and estimated input token rates and Pacific-time daily request counts. Response usage replaces reservations when reported. Failed and interrupted requests without metering retain their reservations. [Google rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

Keep a single `CLIPR_STATE_DIR` per project across all workers. The router reads its default policy from `engine/router.json` and accepts an override through `CLIPR_ROUTER_CONFIG`. A provider 429 pauses the whole project. A 503 triggers a model cooldown and can use another verified suitable model or retry with jitter. The project command persists quota-deferred work. Run `python -m engine resume` to drain due jobs.

## Discovery and privacy

Install `python -m pip install -r requirements-ai.txt`. Set `GEMINI_API_KEY` and `CLIPR_GEMINI_FREE_PROJECT=1` in the ignored local `.env` or process environment for the confirmed billing-disabled project. Run `python -m engine.discovery list`, then `python -m engine.discovery probe --model EXACT_ID --feature json` or select a different probe from command help. Run `python -m engine.discovery status` to review recorded capabilities, usage, and deferred jobs.

Google's unpaid-service terms describe using submitted content and responses for product improvement and possible human review. Use publicly shareable or synthetic test inputs. Keep sensitive, confidential and personal material on the local processing path. Check permissions and the applicable provider terms before sending third-party media or captions. [Gemini API additional terms](https://ai.google.dev/gemini-api/terms)
