---
name: rthk-podcast
description: Install, migrate, run or diagnose the private RTHK 講東講西 podcast on a Mac with its external audio library, Tailscale subscription and Telegram status reports.
---

Use the Mac that has the library mounted. A cloud agent needs authorized local execution on that Mac. Cloning the repository alone gives no access to the disk or Telegram credentials.

## Install or move

From the repository root, run `./install.command`. Connect the existing library disk and sign the standalone Tailscale app into the intended private network first. See the [migration checklist](../../README.md) for the folder override, Telegram setup and verifying playback. Preserve the MP3s, `feed.xml` and `last-scan.json` together. The installer rewrites the host for the new Mac and retains episode GUIDs. Keep the old scheduler off once the new one takes over. Do not copy or commit tokens.

## Update now

Run `./podcast.command update` on the installed Mac. This triggers the same launchd job as the 08:00 run. It returns after requesting the run. Use `./podcast.command status` to check the schedule, job state and latest Telegram acceptance or error. A message ID confirms API acceptance only. External-volume consent belongs to the dedicated HKRadioPodcast app. If the disk is absent, reconnect it instead of creating an empty replacement folder on the internal disk.

## Diagnose

Test the private feed on the iPhone over cellular with Tailscale connected. On the Mac, request `http://127.0.0.1:18766/feed.xml` and request a byte range on an enclosure path. The private service exposes the feed, artwork and numbered MP3s. It does not list the disk. A failed update keeps the previous feed. Pending notifications and failed updates retry at ten-minute intervals. Inspect the service log before forcing another run. Do not run the legacy IA uploader or GitHub publisher for this workflow.
