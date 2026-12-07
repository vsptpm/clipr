#!/bin/sh
# Native macOS/Linux counterpart of start.cmd; arguments pass through.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if [ "$(uname -s)" = Darwin ]; then
    # Homebrew's minimal ffmpeg lacks libass; prefer the caption-capable keg.
    for prefix in /opt/homebrew /usr/local; do
        if [ -x "$prefix/opt/ffmpeg-full/bin/ffmpeg" ]; then
            PATH="$prefix/opt/ffmpeg-full/bin:$PATH"
            export PATH
            break
        fi
    done
fi
if [ ! -x .venv/bin/python ]; then
    echo "Create the environment first; see docs/MACOS_SETUP.md" >&2
    exit 1
fi
exec .venv/bin/python -m studio "$@"
