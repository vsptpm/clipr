# Deployment boundary

Development currently runs as a local CLI. Before any Oracle deployment, verify architecture, CPU, memory, storage, existing process consumption, listening ports and FFmpeg codecs using read-only inspection. Historical disk and OS figures in the brief require confirmation.

Validate locally and request explicit approval for deployment. Use isolated directories, logs, environment, worker identity and ports. Apply CPU, memory, storage and concurrency limits before accepting jobs. Preserve existing Nginx configuration, databases, TradeAi and Wedding Picker.
