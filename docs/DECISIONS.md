# Engineering decisions

## Phase 4 scope

Prioritise the evidence that makes a moment worth clipping. Caption availability remains an input to routing and a separate concern for subtitle generation. Preserve subject visibility and the meaning of source material when producing either continuous highlights or ordered stories. Treat category weights as hypotheses until independent review supports them. [Phase 4 plan](PHASE_4_PLAN.md)

- Start with an offline renderer. It exercises the final media path independently of account access and gives future selection and speech engines a reproducible target.
- Store a versioned human-editable timeline with every export. The editor can later rerender from the same source.
- Accept local MP4/MOV first to keep probing and demuxing bounded. Add additional containers after media validation tests.
- Use supplied captions and centre crop as explicit initial capabilities. Adopt production ASR and tracking defaults only after testing representative footage.
- Keep the web app, queue and server changes in later milestones so the initial quality work stays focused.
