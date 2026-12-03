# Media pipeline

The CLI accepts local MOV-family containers, selects the first video stream excluding attached artwork and optionally includes the first audio stream. Clip times use source seconds. Caption times use seconds from clip start. Input seeking plus re-encoding produces accurate trims on the smoke fixture. The fallback scales to cover a portrait frame, then centre-crops. Encoding uses H.264, AAC when audio exists, 30 fps, yuv420p and fast-start MP4. The Minimal ASS style burns supplied caption cues into the output.

Source-size and duration caps, per-process timeout and thread controls are available in .env.example. Current limits apply per invocation. Hard memory, aggregate disk and machine-wide concurrency limits belong to the worker milestone. Run the CLI locally on trusted files.

Evaluate whisper.cpp with Metal on Apple Silicon and faster-whisper with CPU INT8 on the Windows and Oracle CPUs. Both projects publish MIT-licensed implementations. Compare the same multilingual model family, threads and clips on each host. Measure word alignment, language switching, runtime and memory. Check model weights and fonts separately. [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper)

Trial OpenCV YuNet on downscaled frames, associate detections over time, smooth crop centres and reset on cuts. Benchmark against a fixed crop on face loss and camera changes. Speaker identification will need separate evidence. Verify the model-specific licence before bundling weights. FFmpeg's licence depends on its build, including GPL-enabled encoders. [YuNet implementation and licence](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) · [FFmpeg licensing](https://ffmpeg.org/legal.html)
