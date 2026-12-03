# Oracle deployment readiness

Clipr has a prepared loopback-only layout with a dedicated API, Next.js service and one rendering worker. The templates use a dedicated Unix account and state directory. No Oracle host was inspected or changed for this checkpoint. Host capacity, architecture, port availability and Linux runtime compatibility are open deployment gates.

## Read-only checks

Run from an authorised session on the existing server before choosing limits or copying units.

```sh
uname -m
cat /etc/os-release
nproc
free -h
df -h / /opt /var/lib
df -i / /opt /var/lib
findmnt -T /var/lib
ss -ltn
systemctl --version
stat -fc %T /sys/fs/cgroup
node --version
python3 --version
ffmpeg -version | head -n 1
ffmpeg -hide_banner -encoders | awk '/libx264| aac /'
ffmpeg -hide_banner -filters | awk '/ ass | concat | loudnorm | atempo /'
ffprobe -version | head -n 1
sqlite3 --version
```

Inspect listening ports 8010 and 3011 and the host's normal CPU, memory and disk headroom before enabling Clipr. Check that Node meets the locked Next.js minimum of 20.9.0 and that wheels in the declared Python dependency ranges exist for the host architecture. Check libass font availability for the required languages. Probe the local storage filesystem for SQLite WAL support. Use a scoped SSH connection already approved for the host. These checks require no changes to TradeAi, Wedding Picker, their data, or reverse-proxy configuration.

## Prepared isolation

| Area | Prepared configuration |
| --- | --- |
| Release | Read-only application checkout at `/opt/clipr/current` and dedicated virtual environment at `/opt/clipr/venv`. Build Next.js before starting the web service. |
| Access | API on `127.0.0.1:8010` and Next.js on `127.0.0.1:3011`. Use an authorised SSH tunnel for validation. External access would require a separate authentication and ingress decision. |
| Storage | `/var/lib/clipr/studio` for Studio SQLite, uploads and job outputs, `/var/lib/clipr/ai` for quota and evidence, and `/var/lib/clipr/transcripts` for the render caption cache. |
| Worker | One worker process initially. The existing render and analysis locks still apply. The worker unit stops descendants as part of its cgroup. |
| Secrets | Runtime paths in `/etc/clipr/runtime.env`. The Gemini key is available only to the worker through `/etc/clipr/worker.env`. Verify billing is disabled before enabling provider traffic. |
| CPU and memory | The slice records CPU and memory and assigns low CPU weight. CPUQuota, MemoryHigh and MemoryMax are left for measurement on the actual host. Two FFmpeg threads are the initial test setting in the example environment. |

The templates are under [deploy/oracle](../deploy/oracle). After approval, verify units with `systemd-analyze verify` on the target host and validate that the production build, dedicated virtual environment and environment files exist. Select resource limits from observed host headroom and a single authorised render. Keep capacity for running applications, SQLite, Node and transient FFmpeg allocations. The Windows benchmark cannot establish safe Oracle budgets.

## Health, restart and retention

- Check `systemctl is-active clipr-api clipr-web clipr-worker`, then `curl -fsS -o /dev/null http://127.0.0.1:3011/api/projects` from the server. This verifies the local Next.js proxy and FastAPI response. Use an authorised local fixture export to check worker progress and exported MP4 playback.
- Inspect `journalctl -u clipr-worker -n 60 --no-pager` and per-job logs when a worker is interrupted. Startup marks previously running jobs interrupted. Check pending approval and revision before retrying through Studio.
- Back up the Studio and AI SQLite databases with SQLite's online backup command and back up referenced assets and published exports from the same maintenance window. Validate copies with `PRAGMA quick_check;`. Store backups within the approved dedicated storage. Preserve the shared provider quota history across worker restarts.
- Review disk usage under `/var/lib/clipr` by subdirectory. Preserve uploads, published media and in-progress outputs. Inventory orphaned temporary render directories and unreferenced superseded exports using Studio database references and terminal job state. Schedule deletions only after a retention review with the worker stopped. The templates enable no automatic deletion.
- If a release fails, stop the Clipr services during the approved maintenance window and restore the previous Clipr release pointer together with its compatible state. Use port and service checks before restarting.

Resource controls and runtime assumptions can be checked against the target system's installed manuals. [systemd resource-control source](https://github.com/systemd/systemd/blob/main/man/systemd.resource-control.xml)
