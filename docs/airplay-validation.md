# AirPlay/manual alerts validation — November 14, 2026

## Local implementation evidence

- Baseline: `python -m unittest discover -v` ran 23 tests, zero failures,
  one Windows symlink privilege skip.
- Final: the same command ran 49 tests, zero failures, the same one skip.
  This includes the shipped JavaScript executed by Node, not just markup checks.
- `git diff --check` passed. All nine Python source/test files parsed successfully.
  Bytecode-cache generation was unavailable due directory permissions; importing
  and executing the tested modules succeeded. No formatter/linter is configured.
- Comment pass completed on changed production code and relevant tests rerun.
- Two engineering workstreams implemented website/state and listener/audio;
  a read-only project-manager review tracked scope and acceptance evidence.
- Fresh independent read-only consultant review reproduced a pre-dispatch race,
  then verified the fix produced zero playback calls after disabling. Final
  review closed local findings, including consistent state-path resolution and
  executed settings load/save/failure/recovery coverage.

| Contract | Evidence |
| --- | --- |
| Enabled first-run default and persistence | `test_alert_settings.py`: load/save, malformed state, atomic replace, concurrent disables |
| Existing FIFO/payload/volume/gain behavior | `test_defrost_listener.py`: mixed payload formats in order; legacy ALSA command checks |
| No disabled backlog or rapid-toggle replay | Listener receipt skip and generation invalidation tests |
| Current request finishes, later requests discarded | Threaded blocked-player test with setting changed during playback |
| Disable during setup prevents dispatch | Tests disable from volume setup and activity persistence |
| Playback failure does not kill worker | Failed first item followed by next item; balanced queue task accounting |
| Shared mode avoids hardware-volume changes | Pulse worker test plus WAV/MP3/gained playback command assertions |
| Narrow settings API and safe failure feedback | HTTP tests reject arbitrary settings/types; Node settings script exercises errors/recovery |
| Browser-local playback preserved | Existing soundboard destination/error script regression checks |

The dispatched request, including its optional gain decoding, counts as the
current clip. Disabling does not interrupt that request. Pending queue entries
are invalidated immediately by generation and removed when the worker drains;
they cannot replay after reenable.

## Live deployment evidence

Authenticated access was resolved through the existing KeyBridge configuration
and the trusted host key saved for `192.168.0.96`. Credentials were never printed
or copied into this repo. Live OS is Debian 13 ARM64; Defrost runs as `joey` from
`/opt/joey/defrost`.

- A quiet one-second generated WAV traversed the original MQTT queue before
  deployment; activity recorded trigger, playing and completion.
- Existing PipeWire 1.4.2 and its PulseAudio-compatible user server were reused.
  The real analog sink is `alsa_output.platform-3f00b840.mailbox.stereo-fallback`.
- Installed four exact-version packages from `airplay-packages.txt`, with zero
  upgrades/removals. Verified installed Shairport `pa` and mpg123 `pulse` backends.
- Deployed the reviewed source. Raspberry Pi regression suite: 49 tests, zero
  failures, one skip because Node is not installed. The symlink test passed on
  Linux; the Node script coverage passed on the local Windows test run.
- Live HTTP settings off caused a real MQTT request to be recorded as skipped.
  Reenabling did not replay it. WAV/MP3 requests completed in FIFO order.
- Each client could be stopped independently while the other stayed running.
- Reboot changed the boot ID. Defrost, website, PipeWire and Shairport all started
  automatically. `Linger=yes`; saved alerts-off state survived reboot.
- After reboot, the local authenticated Pulse socket was working. A fresh MQTT
  WAV/MP3 sequence with digital gain completed in order. Real gain decoding and
  Pulse playback returned success independently of the mocked unit tests.
- AirPlay mDNS queries returned `FrostByte02` both before and after reboot.
  A separate LAN computer also received `RTSP/1.0 200 OK` from its AirPlay
  listener on port 5000, proving receiver reachability beyond the Pi itself.
  A follow-up multicast discovery query from that separate LAN computer also
  returned the FrostByte02 advertisement. At that check the receiver had no
  established AirPlay control connection and its output stream was corked.
  Final alerts preference was restored to enabled. Two generated test clips were
  removed; existing sound files and MQTT settings were preserved.
- Private rollback source/config/unit snapshots are at
  `/home/joey/defrost-airplay-backup-20261114`. Full rollback was not exercised.

A final independent read-only consultant review found no concrete remaining
machine-verifiable deployment defect in the recorded evidence. That review did
not reconnect to the host and does not replace the physical acceptance below.

The first live gain test exposed missing BLAS and LAPACK master linker symlinks.
The user explicitly approved repair. Existing library contents and versions
were intact; restoring their registered alternatives and running `ldconfig`
repaired FFmpeg without reinstalling or upgrading packages. Subsequent gained
playback succeeded.

An initial live observer incorrectly sliced the bounded activity log by list
length. Inspection showed playback had completed correctly; the observer was
changed to timestamp filtering and the live assertions passed. This was a test
observation error, not an application queue failure.

## Physical acceptance and security limits

### Follow-up: website speaker-name control

Added Settings → AirPlay speaker name, independently of alert settings. Exact
name configuration is stored in `airplay-name.conf`, included by the receiver.
The website has a narrow name-only API; saves restart only the same user's
Shairport service. No Python/system dependencies were added for this follow-up.

- Local and Pi regression suites each ran 58 tests with no failures. Local skip:
  Windows symlink privileges; Pi skip: Node unavailable. Executed browser script
  checks passed locally for rename load/save/error/recovery and existing playback.
- Tests cover name validation, safe quotes/backslashes/Unicode, atomic writes,
  failed-restart restoration, unavailable configuration and unchanged-name saves.
- Live API saves to **Backyard speakers** and **Front yard** both produced the
  expected AirPlay mDNS advertisement. The Defrost PID and saved alert state
  remained unchanged throughout. Saving an unchanged name did not restart AirPlay.
- Restored **FrostByte02** after acceptance so the user can choose the final name.
- Updated-code comment pass, Python syntax checks and `git diff --check` passed.
  Pre-rename source/config/receiver backups are in
  `/home/joey/defrost-name-backup-20261114`.

### Follow-up: website MQTT interpreter repair

The website reported MQTT publishing unavailable because its original system
unit used `/usr/bin/python3.13`, which could not import `paho`. The existing
Defrost virtualenv imported `paho.mqtt.publish` successfully. A reversible systemd
drop-in now selects `/opt/joey/defrost/venv/bin/python` for the website. No package
or application code changes were necessary.

Live verification posted a generated silent WAV through the actual website
`/api/queue` endpoint: HTTP 202, followed by triggered, playing and ended events
from the listener. The listener PID stayed unchanged, and the AirPlay name
endpoint still returned the user's saved name. The generated clip was removed.
Both relevant existing installer/import-error regression tests passed locally.

### Original physical playback acceptance

The user confirmed that FrostByte02 appears in the iPhone Control Center AirPlay
output list. This resolves the earlier report that it was absent from Spotify's
ordinary device list: the receiver is an AirPlay destination, not a Spotify
Connect endpoint. The user then confirmed that selecting it and playing Spotify
produced correct audible music through the speakers. End-to-end iPhone discovery,
connection and physical audio acceptance are therefore user-confirmed.

No Python dependencies were added or upgraded. Debian security trackers list
only resolved Shairport/PulseAudio issues. Snyk version-specific pages and the
libconfig tracker were inaccessible, and Raspberry Pi downstream patches were
not independently audited. The installed downstream changelog and exact-version
compatibility were inspected; do not describe these limits as a clean security
scan. See `airplay-deployment.md` for actual units and rollback details.
