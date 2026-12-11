# Proposed release v0.1.1 — candidate 2 (consolidated, not tagged)

Prepared December 11, 2026. **This is a proposal.** Tagging it and rolling it out to the live Studio both need the owner's approval. The live Studio still runs `dc15cbc` (the code of `v0.1.0-mvp`) and was not touched.

This candidate supersedes [candidate 1](RELEASE_v0.1.1-rc.md) (`3e543f7`). It adds everything verified since then: the Malayalam caption and reframing fixes the owner accepted, font-aware caption fitting, and runtime isolation (INF-020), the release blocker.

## Candidate

- **Code:** the commit that adds this document on branch `isolation`, merged to `main` after verification. Its revision, Git tree and code hash are recorded in `RELEASE.json` of `~/Clipr/releases/rc2-<revision>/`; the dev, stable and experimental environments run that release.
- **Base:** `v0.1.0-mvp` (`7bc9cf8`).
- **Roll out by release directory, never from a checkout.** See [RUNTIME_ENVIRONMENTS.md](RUNTIME_ENVIRONMENTS.md).

## Contents since v0.1.0-mvp

| Area | Commits | What |
| --- | --- | --- |
| UI | `1894b56`, `63125d9`, `4395fef` | UI/UX refinement (UIX-042 to UIX-051): Find clips panel with local or Gemini badges, fast review from the preview, dashboard search, sort and filters. System panel (UIX-054). Export status apart from project status (UIX-053). Show in Finder for exports (UIX-055) |
| Reliability | `8ddf478`, `3e543f7`, `4395fef` | Orphaned stage processes ended at start-up (INF-014); poster race fixed (TST-011); final review fixes (INF-018); backup registry and verification (INF-017); feedback summary counts (EVL-024) |
| Reframing | `9c3d836`, `f9c29f4` | Blurred background keeps the picture in front and the badge names the segment at the playhead (RFM-011); recalculate a segment or a clip (RFM-012); batch layout for a clip or a project, with a default for new clips (RFM-013); blurred background painted after a paused seek (RFM-015) |
| Malayalam captions | `9c3d836`, `96b513f` | Drawn text repaired without changing saved captions; one Bold Malayalam font in preview and export (CAP-020). Font-aware line fitting inside the safe margins; Noto Sans Malayalam SemiBold or Malayalam Sangam MN Bold per clip; Noto for new Malayalam clips when installed (CAP-023, CAP-022) |
| Runtime isolation | `282d8bf` and later | Release directories, environments, private configuration, marked storage, code-identity checks before every job, export identity, shared read-only models, launcher (INF-020) |
| Off or not wired into Studio | `d5e0c22`, `05c695a`, `f5248a2`, `d340f59`, `0a5a03e`, `84b4e31`, `8ddf478` | Experimental editorial variant (never called by Studio). Discover, sample mode only: live requests off by default (DSC-010). Editorial evaluation framework and local judge (evaluation only, command line). Feedback summary (command line, read-only). Render-first scheduling (opt-in, off) |

## Defaults in this candidate

| Feature | Default | Where it is set |
| --- | --- | --- |
| Discover live YouTube requests | Off | `CLIPR_DISCOVER_LIVE=0` in every environment's `config.env`; the code also defaults to off |
| Experimental editorial ranking | Not reachable from Studio | `fuse(experimental=False)`; Studio never passes `True` |
| Render-first scheduling | Off | `CLIPR_STUDIO_RENDER_FIRST=0` |
| Local AI selector | Off | `CLIPR_LOCAL_SELECTOR_MODEL` empty |
| Gemini | No key in the environments | `GEMINI_API_KEY` empty; only the live migration would copy the owner's key |
| Malayalam caption font for new clips | Noto Sans Malayalam SemiBold when installed, otherwise Malayalam Sangam MN Bold | `engine/caption_metrics.py`; existing clips keep their layout |

## Verification of the exact candidate

Recorded in the work log entry that follows this commit, with the commands:
- unit;
- TypeScript;
- production build;
- browser regression;
- real-browser check;
- isolation experiments.

The tests ran against a pristine `git archive` of the candidate revision whose code hash equals the release's, with the release's own interpreter.

## Not included, or still open

- The live Studio's migration to an isolated environment (needs owner approval).
- Joined Malayalam words from the recogniser (CAP-021).
- Project recalculation as a job with progress (RFM-014).
- The Mannan project was deleted from the development Studio on December 11 at about 22:30 through the Studio's Delete action. The owner chose to leave it deleted. A verified copy is kept outside every Studio in `storage/dev/restore-mannan-staged/`.
