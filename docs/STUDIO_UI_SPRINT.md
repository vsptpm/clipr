# Studio frontend sprint

December 4, 2026 · Baseline `09723ab` · Windows, Chrome

## Baseline audit

The audit covered the ten requested views with the saved gaming, education and travel projects. The running frontend initially served the page shell without hydrating it. A separate Next.js instance served the baseline interface against the existing API for the before captures. The API and worker stayed online.

| View | Observed issue | Revised behaviour |
| --- | --- | --- |
| Dashboard | A large decorative banner displaced the projects. Cards omitted duration and date, and generic queued labels hid the reason for delay. | The URL input leads directly to setup. Cards carry real posters, duration, date, clip count and the reported state. |
| Setup | Most settings competed for attention at once. | Auto, Highlight and Story are distinct choices. Technical limits and the optional local file are grouped. Creation and analysis consent have separate actions. |
| Processing | Raw stage labels and job rows were embedded in the clip review area. | Processing has its own view with real stages, eligibility time, errors, retry and cancellation. |
| Project details and clips | Upload controls, recommendations, and warnings competed in a single stream of panels. | Clips, Source assets and Processing are distinct project views. Candidates lead with media, review status and actions. Detailed evidence is collapsible. |
| Highlight and story editors | The working preview was separated from trim and segment controls. A rendered file could dominate the editing view. | Draft playback is central, segments are visible in the rail, and Video, Layout, Captions and Audio have separate inspector tabs. |
| Captions | Cue inputs were dense, hard to associate with playback and mixed with unrelated controls. | The cue list shows editable text, timing, mode and selection. Cue selection can seek the source without changing the cue. |
| Export | Approval, status and output details lacked prominence. | Preview distinguishes planned output from the loaded MP4, shows blockers and revision-specific playback, and exposes download and re-export. |
| Settings and usage | Usage metrics expanded inside the navigation rail. | Settings groups the measured quota, local service health and disk usage. |

## Design and interaction checks

The frontend uses Geist, Lucide, consistent control heights and shared colour, typography and focus tokens. Native dialogs handle confirmation and discard warnings. Inspector tabs support arrow keys and carry visible focus. A skip link leads to the main region. Loading, empty and error states share the same styling. No backend API shape, timeline validation, database schema or quota logic changed.

The visual and keyboard review used the [Vercel Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines). The inspector and ruler still live inside Studio's single page. Project and tab deep links, a full screen-reader pass, and cross-browser testing are pending. The source monitor previews timeline placement and caption text. Final reframing, tracking, graphics, caption animation and audio treatment are checked in the rendered MP4. Timeline reordering uses accessible buttons. Trimming uses numeric inputs, and the ruler supports seeking and 100%, 150% and 200% zoom.

## Browser verification

| Check | Result |
| --- | --- |
| Live saved projects | The dashboard loaded four existing projects with real posters. Project details, source assets, generated clips, Settings and Processing opened. Gaming showed the actual next eligible attempt at 13:30 IST on December 4. |
| Desktop layouts | Chrome captures at 1280 × 720, 1366 × 768, 1440 × 900 and 1920 × 1080 showed no horizontal page overflow in the story editor. |
| Playback and keyboard | A local highlight played and paused. Selecting education cue 2 sought to 25.42 s source time. Story selection sought to the correct cut. Arrow-right moved focus from Video to Layout, and Escape closed the discard confirmation while preserving the draft. |
| Setup and caption edit | A copied Studio created a draft without analysis. Editing one education cue preserved all nine cue boundaries. The layout selection persisted. |
| Story editing | A copy of the travel story reordered two segments, zoomed to 200%, sought to output second 2 and saved the server-mapped 42-second timeline. |
| Export and re-export | The copied education project rendered 1080 × 1920 at 50.6 s. After a layout edit, Studio played the new media revision and updated the download URL. |
| Provider isolation | The isolated browser fixture recorded no analysis jobs or analysis runs. The live worker remained active, with both queued jobs at attempt 1 and 22,976.691 seconds reserved. |
| Browser diagnostics | The final default and isolated browser passes recorded zero console exceptions, warnings or failed requests. |
| Build and regression | The Next.js production build, TypeScript check and all 54 Windows regression tests passed. |

Before and after captures, the browser scripts and their JSON results are local at `storage/validation/ui-sprint/ui-sprint-review-2026-12-04.zip`. The archive includes the ten corresponding views, three additional desktop sizes and the two isolated render previews. The existing projects and source assets stayed in their original local workspace.
