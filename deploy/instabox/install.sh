#!/bin/sh
# Install or remove the Clipr keep-alive on an Instabox server (INF-010). Run on the server:
#   sh install.sh            install (idempotent)
#   sh install.sh --remove   uninstall; the box goes back to plain idle auto-pause
set -eu
here=$(cd "$(dirname "$0")" && pwd)
probe_dir=/usr/local/lib/instabox/activity.d
state=/var/lib/clipr-keepalive
user=$(id -un)

if [ "${1:-}" = "--remove" ]; then
    sudo rm -f "$probe_dir/clipr-activity-probe" /usr/local/bin/clipr-keepalive
    sudo rm -rf "$state"
    echo "Removed the Clipr keep-alive."
    exit 0
fi

sudo install -d -m 0755 "$probe_dir"
sudo install -m 0755 "$here/clipr-activity-probe" "$probe_dir/clipr-activity-probe"
sudo install -m 0755 "$here/clipr-keepalive" /usr/local/bin/clipr-keepalive
# The probe may run as root (guest agent) and the helper as the login user: both need the state folder.
sudo install -d -m 0775 -o "$user" -g "$user" "$state"
echo "Installed. Check with: clipr-keepalive status"
