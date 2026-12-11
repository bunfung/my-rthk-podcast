#!/bin/bash
set -euo pipefail
domain="gui/$(id -u)"
case "${1:-status}" in
  update) launchctl kickstart "$domain/hk.radio.podcast.update"; echo "Requested. Check ./podcast.command status for completion." ;;
  status) for mode in serve update retry; do launchctl print "$domain/hk.radio.podcast.$mode" | grep -E 'state =|runs =|last exit code|Hour|Minute' ; done
    /Applications/Tailscale.app/Contents/MacOS/Tailscale serve status
    tail -n 15 "$HOME/Library/Application Support/HKRadioPodcast/service.log" ;;
  *) echo "Usage: ./podcast.command [status|update]" >&2; exit 2 ;;
esac
