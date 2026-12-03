# Engineering decisions

- Start with an offline renderer. It exercises the final media path independently of account access and gives future selection and speech engines a reproducible target.
- Store a versioned human-editable timeline with every export. The editor can later rerender from the same source.
- Accept local MP4/MOV first to keep probing and demuxing bounded. Add additional containers after media validation tests.
- Use supplied captions and centre crop as explicit initial capabilities. Adopt production ASR and tracking defaults only after testing representative footage.
- Keep the web app, queue and server changes in later milestones so the initial quality work stays focused.
