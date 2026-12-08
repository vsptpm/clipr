# Remote processing server audit (INF-010)

December 8, 2026. A read-only audit of the separate Instabox server (`ssh.instabox.sh`, port 2222), which the owner may use as a remote Clipr worker while Studio runs on the MacBook. This is not the Oracle instance; Oracle was not contacted.

Nothing was installed, downloaded, deployed or changed on the server. No benchmark was run. Network checks were one HEAD request per site.

## Connection and configuration

- **Where the settings live.** The local `.env`, which Git ignores, already held `CLIPR_REMOTE_HOST`, `CLIPR_REMOTE_PORT`, `CLIPR_REMOTE_USER` and `CLIPR_REMOTE_WORKDIR`, with `CLIPR_REMOTE_ENABLED=false`. They were left unchanged. `.env.example` now has empty placeholders for the same keys.
- **Authentication.**
  - The server authenticated with SSH method `none`. The username alone grants access, so it is a credential: it must stay in `.env` and never appear in Git, logs or documents.
  - `CLIPR_REMOTE_SSH_KEY` stays empty because no key is used.
- **Host verification.** The host key for `[ssh.instabox.sh]:2222` was already in `~/.ssh/known_hosts`. The audit connected with `StrictHostKeyChecking=yes`.
- **Not used by Clipr yet.** No Clipr code reads the `CLIPR_REMOTE_*` variables.
- **Security notes.**
  - The account has passwordless `sudo` and is in the `docker` group, so anyone holding the username fully controls the box.
  - The SSH default for this host is `StrictHostKeyChecking ask`. Any future remote executor should pass `yes`.

## Actual specifications (measured, December 8)

| Item | Finding |
| --- | --- |
| OS | Debian GNU/Linux 13 (trixie), kernel 6.18.60-instabox, x86_64 |
| Virtualisation | KVM guest, systemd init. Up 12 minutes at audit time, so the box looks started on demand |
| CPU | AMD EPYC, 4 vCPU (4 cores, 1 thread per core, 1 socket), 32 MiB L3. AVX2, AVX-512F, AVX-512 VNNI, FMA, F16C |
| Memory | 7.8 GiB total, 7.3 GiB available; 4.0 GiB swap |
| GPU | None: no `nvidia-smi`, no NVIDIA or DRI devices, no CUDA libraries. No hardware video encoder |
| Disk | `/` 16 GB (11 GB free); `/data` 20 GB (16 GB free), which holds `$HOME` (`/data/home`). Virtio disks; the rotational flag is a virtio default and says nothing about the real media. Speed not measured |
| Workload | Load average 0.01; 125 processes; a desktop session (Xvnc, xfce), Docker and containerd idle. Capacity is essentially all free |
| Services | ssh, docker, containerd, instabox-guest-agent, systemd user manager |
| Python | 3.13.5 with pip 25.1.1. None of numpy, torch, faster-whisper, ctranslate2, onnxruntime, sherpa-onnx or OpenCV is installed |
| FFmpeg | Absent (also ffprobe) |
| Docker | 29.8.2 |
| CUDA, Ollama, llama.cpp | Absent |
| Other | Node 22.23.3, npm 10.9.9, git 2.47.3; no tmux or screen |
| Fonts | No Malayalam font (`fc-list :lang=ml` empty) |
| Network | HEAD from the server: Hugging Face 0.12 s, GitHub 0.10 s, YouTube 0.24 s, PyPI 0.02 s, all HTTP 200. The server's address is in a cloud provider range |
| Limits | 1,024 open files; 31,839 user processes |

## Reference machines

- **MacBook Air M4** (measured in [M4_BENCHMARKS.md](M4_BENCHMARKS.md)): 10-core CPU, 10-core Metal GPU, 16 GB unified memory, 256 GB SSD with about 73 GB free, VideoToolbox hardware H.264.
  - An 8-second captioned export took a median of 1.30 s.
  - No local speech model is installed on the Mac today.
- **Windows Intel i5, 16 GB** (measured in [BENCHMARKS.md](BENCHMARKS.md) and [PERSONAL_ALPHA.md](PERSONAL_ALPHA.md)):
  - English Whisper Small INT8: 0.34× real time (66-minute podcast, peak 1.02 GB), and 18.6 minutes per source hour in the personal alpha.
  - Sherpa INT8: 0.102× real time, 513 MiB peak.
  - The exact i5 model is not recorded in the repository.

## Suitability

**Every figure in this section is an estimate.** None was measured on the server.

| Workload | Assessment |
| --- | --- |
| English recognition (Whisper Small INT8) | **Suitable.** About 1 GB of memory, against 7.3 GB free. AVX-512 VNNI suits CTranslate2's INT8 path. Speed is probably close to the Windows i5 (0.3–0.5× real time) and slower than an idle M4, but it would keep the Mac free during long jobs |
| Malayalam recognition (Sherpa INT8) | **Suitable** once the approved artifacts and the x86_64 Linux wheel are installed. Memory is about 0.5 GB, and 0.1–0.2× real time is plausible. The accuracy limits are those in [SPRINT_9.md](SPRINT_9.md) |
| Local LLM (Ollama or llama.cpp) | **Possible but slow.** CPU only, with 8 GB of RAM. A 4B Q4 model (about 2.5 GB plus cache) fits; 7–8B is tight. Expect roughly 8–15 tokens/s generation and tens to low hundreds of tokens/s prompt processing, so a 4k window takes minutes. That is acceptable only as an overnight background selector. The M4's Metal GPU is several times faster for this |
| Provider-independent highlights | **Suitable** for the deterministic parts (transcript, candidate building, ranking) and, with patience, a small CPU LLM |
| Visual understanding models | **Not suitable.** No GPU and 8 GB of RAM. At most a sparse frame check with a very small model; prefer the Mac |
| Face tracking and reframing | **Suitable.** OpenCV and YuNet run on CPU; sampling at 2–4 fps on 480–1080p is light |
| FFmpeg rendering | **Suitable after installation.** It needs FFmpeg with libass and Malayalam fonts. libx264 on 4 cores is probably 1.5–3× slower than the M4, with no hardware encoder. One render at a time |
| Persistent background processing | **Unconfirmed.** systemd and Docker are available, but the 12-minute uptime suggests the box stops when idle. Confirm Instabox's idle and persistence policy and whether `/data` survives restarts before relying on it |
| Storage | **Tight.** 16 GB free on `/data`. A few 1080p hour-long sources plus a Whisper model fit; Sherpa (220 MB), an LLM (2.5 GB) and render staging leave little headroom |
| Media transfer | Downloads from YouTube and Hugging Face start fast. Uploading from the Mac depends on the owner's uplink, which was not measured: at 20 Mbps a 512 MB source takes about 3.5 minutes. Downloading rights-confirmed sources on the server avoids the upload |

## Could it be Clipr's remote worker while Studio runs on the Mac?

**Yes, for CPU work such as transcription, Sherpa, face tracking and rendering. It is not a fit for GPU-class models.** Today Clipr's worker assumes local files and a local SQLite queue, so a remote worker needs new code.

**What it needs (moderate effort, estimated at two sprints):**
- A remote executor that runs the existing engine commands over SSH, with arguments passed as lists.
- Staged upload and download with checksums.
- Cancellation passed through to the remote process, plus a heartbeat.
- Local publication of results only after verification.
- A per-project consent gate: the box belongs to a third-party host, so media sent there needs the same explicit consent as a provider.

**Environment setup, each step needing approval:**
- Install FFmpeg with libass and Malayalam fonts.
- Create a Python virtual environment with Clipr's requirements.
- Transfer the approved Whisper and Sherpa artifacts, with no new downloads.

**Likely gains:**
- Long English and Malayalam transcription off the Mac.
- Overnight batch jobs, if the box stays up.
- Linux parity for a future deployment.

**Limits:**
- 4 vCPU and 8 GB of RAM.
- No GPU.
- 16 GB of free working storage.
- Unknown idle-stop behaviour.
- The username grants full access.

**Recommended first step (not done):** after owner approval, one hour-long English transcription on the server compared with the Mac using the same model and audio. Record wall time, peak memory and accuracy, then decide whether to build the remote executor.

## Idle auto-pause and the 8-hour cooldown (keep-alive installed December 8)

The owner reports that the box auto-pauses when idle and enforces a cooldown after 8 hours of running.

**What the agent counts as activity.** The Instabox guest agent (`/usr/local/sbin/instabox-guest-agent`, a static Go binary) checks three things:
- CPU usage (`CPUStat`)
- the last terminal (PTY) activity (`LastPtyActivity`)
- executable probes in `/usr/local/lib/instabox/activity.d` (`listProbes`, `RunProbe`, `probeSignal`), whose signals carry a `process` and a `reason`

The probe contract is inferred from the binary; there is no provider documentation for it. The agent's `controllerCooldown` string is a Go runtime name, not the provider's cooldown.

**The approach** works with that mechanism rather than faking terminal input. The probe `deploy/instabox/clipr-activity-probe` is installed in `activity.d` and reports activity in two cases:
- a Clipr process is running: `python -m engine`, the Sherpa worker, `ffmpeg`, `ollama serve` or `llama-server`
- the owner has set a time-limited hold with `clipr-keepalive hold 2h`

It stops reporting once a continuous active stretch reaches **7 h 45 min** (`CLIPR_KEEPALIVE_MAX_SECONDS`). It then writes `/var/lib/clipr-keepalive/budget-exhausted`, so the box pauses before the 8-hour limit instead of being cut off mid-render. After 15 minutes with no activity (`CLIPR_KEEPALIVE_RESET_SECONDS`), a fresh budget starts.

Idle boxes still pause, and the probe never asserts activity without limit.

**Owner commands on the server:**
- `clipr-keepalive hold 90m` or `clipr-keepalive hold 2h`
- `clipr-keepalive release`
- `clipr-keepalive status`

**Removal:** `sh ~/clipr-deploy/instabox/install.sh --remove`.

**Verified:**
- A dry run on the server covered idle, owner hold, a running job, budget exhaustion and the reset. Each gave the expected exit code.
- After installation the guest agent was still active and `status` reported the probe as idle.
- With a 15-minute hold set, the guest agent ran the probe on its own about 37 s later. It wrote `active-since` and `last-active` as the guest user, so probes run as that user, not root. This proves the agent executes the probe. It does not yet prove that the provider treats its result as activity.

**Not verified yet:**
- That the provider actually keeps the box awake on this signal, and how the run counter behaves.
  - In particular, whether a voluntary pause resets the 8-hour clock, and how long the cooldown lasts. Confirm with Instabox.
- Whether the root filesystem (`/usr/local`, `/var/lib`) survives pauses and restarts. If it doesn't, re-run `install.sh`.

**Rule for a future remote runner:** start no new work while `budget-exhausted` exists. Long jobs must rely on the resumable stage store (LFA-003) so a pause or cooldown loses no finished work.
