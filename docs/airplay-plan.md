# AirPlay and manual alerts: approved implementation scope

AirPlay is always available as `FrostByte02`. The user turns **Alerts enabled**
off in the website before music and back on afterward. No ducking, automatic
AirPlay detection, preemption, Spotify API, cloud service, or wiring changes.

- Default alerts on; remember the preference across service and host restarts.
- While off, record incoming requests as skipped without queueing them.
- Disabling invalidates pending requests, even after a rapid off/on transition.
- A clip already playing finishes. Reenabling accepts only new requests.
- Preserve the existing FIFO worker, payload formats, gain rules and browser playback.
- Add opt-in PulseAudio-compatible routing for both music and alerts; retain
  legacy ALSA as the default for existing installations.
- In shared mode, MQTT volume affects the alert alone. Accidental overlap may mix.
- Reuse the host mixer; otherwise evaluate PulseAudio. Verify package backends,
  service identity, authenticated local socket and analog sink before migration.
- Keep Shairport and Defrost independently restartable with headless boot startup.

## Acceptance evidence

| Requirement | Required check |
| --- | --- |
| Persistence and strict settings API | State-file and HTTP tests, malformed data and save failures |
| No stale alerts | FIFO, disabled receipt, generation invalidation, rapid toggles, task accounting |
| Current clip finishes | Toggle during blocked playback; next queued clip skipped |
| Existing alerts preserved | WAV/MP3, digital gain/fallback, default ALSA commands, worker failure recovery |
| Independent music level | Shared-mode commands do not call amixer; physical mixer check |
| Browser playback preserved | Soundboard JavaScript regression tests |
| Live operation | Baseline MQTT playback, iPhone discovery/music, independent restarts, reboot |
| Reversibility | Backups, recorded package versions and documented rollback; verify an alert if rollback is performed |

Automated evidence does not prove hardware acceptance. Follow the deployment
runbook in `airplay-deployment.md` and record pending checks honestly.
