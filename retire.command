#!/bin/bash
set -euo pipefail
domain="gui/$(id -u)"
for mode in update retry serve; do
  label="hk.radio.podcast.$mode"
  launchctl bootout "$domain/$label" 2>/dev/null || true
  file="$HOME/Library/LaunchAgents/$label.plist"
  if [[ -f "$file" ]]; then mv -f "$file" "$HOME/Library/Application Support/HKRadioPodcast/$label.retired.plist"; fi
done
ts=/Applications/Tailscale.app/Contents/MacOS/Tailscale
if [[ -x "$ts" ]] && "$ts" serve status --json | /usr/bin/python3 -c 'import json,sys; web=(json.load(sys.stdin) or {}).get("Web",{});sys.exit(not any(v.get("Handlers",{}).get("/",{}).get("Proxy","").rstrip("/")=="http://127.0.0.1:18766" for k,v in web.items() if k.endswith(":443")))'; then
 "$ts" serve --https=443 --set-path=/ off
fi
echo "Retired scheduled jobs on this Mac. Library files have been retained."
