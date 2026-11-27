# FrostByte02 AirPlay deployment runbook

## Status and baseline

Deployed November 14, 2026 to Debian 13 ARM64 at `192.168.0.96` as `joey`
(UID 1000). The existing KeyBridge connection configuration and saved IP host
key provided authenticated access; the short hostname itself had no saved key.
Never disable host-key verification or put connection credentials in this repo.

The live regression and reboot checks passed. The user confirmed iPhone AirPlay
discovery and correct audible Spotify playback through the speakers. See
`airplay-validation.md` for evidence and verification limits.

Actual arrangement:

- Existing PipeWire 1.4.2 and `pipewire-pulse` reused; no second audio server.
- Analog sink: `alsa_output.platform-3f00b840.mailbox.stereo-fallback`.
- Application and virtualenv: `/opt/joey/defrost` and its `venv` directory.
- Existing system units: `defrost.service`, `frostbyte-audio-manager.service`.
- New user unit: `/home/joey/.config/systemd/user/shairport-sync.service`.
- User receiver config: `/home/joey/.config/shairport-sync.conf`.
- System package receiver unit remains masked to prevent duplicate instances.
- Defrost drop-in: `/etc/systemd/system/defrost.service.d/airplay.conf`.
- Website Python override: `/etc/systemd/system/frostbyte-audio-manager.service.d/python.conf`
  selects `/opt/joey/defrost/venv/bin/python`, where Paho MQTT is installed.
- `joey` lingering enabled, keeping the authenticated user audio session at boot.
- Private rollback files: `/home/joey/defrost-airplay-backup-20261114`.

Before repeating this deployment on another host, collect a fresh baseline:

Run these as the existing Defrost account (audio-session commands require that
account's actual user session):

```bash
hostname
uname -m
cat /etc/os-release
systemctl cat defrost.service
systemctl status defrost.service --no-pager
aplay -l
aplay -L
pactl info
pactl list short sinks
systemctl --user status pipewire pipewire-pulse pulseaudio --no-pager
```

Trigger a known MQTT alert and listen at the physical speaker. Save the working
source, config, service units and audio configuration before proceeding. Preserve
ownership and permissions. Identify any existing `defrost` ALSA alias; the
speaker manager selects direct ALSA and should not be rerun to configure Pulse.

## Packages and mixer

Reuse PipeWire's PulseAudio-compatible server or an existing PulseAudio server.
Do not install a competing server. On an ALSA-only host, evaluate the distribution
PulseAudio package. Inspect candidate versions first:

```bash
apt-cache policy shairport-sync pulseaudio pulseaudio-utils mpg123
apt-cache show shairport-sync
```

Installed versions are pinned in `airplay-packages.txt`; the install added four
packages with zero upgrades/removals. Raspberry Pi's PulseAudio utility version
must match its existing `libpulse0`; Debian's `+b1` utilities were incompatible
and were not installed. The downstream changelog dates `+rpt1` to March 17, 2025.
Debian security trackers list only resolved issues for Shairport and PulseAudio;
version-specific Snyk pages were unavailable. This is not a clean Snyk scan or a
complete independent audit of Raspberry Pi downstream patches. Record these
limits and recheck advisories before future installations. The new system
receiver unit was masked before package installation to prevent autostart.

Use one persistent non-root user audio session. Enable lingering only for the
chosen account if necessary. Verify analog sink selection with `pactl`; do not
guess card numbers. Establish a conservative fixed hardware/sink volume and
leave sufficient mixing headroom. Do not expose Pulse TCP sockets or disable
authentication. Verify WAV and MP3 mixer playback under the service account.

## Configure clients

In Defrost's existing JSON config set `audio_backend` to `pulse` and optionally
`pulse_sink` to the verified sink name. Both website and listener must use the
same absolute `alerts_settings_path`; its parent must be writable by the website
account and the file readable by the listener. The default is
`alerts_settings.json` beside the scripts. Do not manually reset its generation.

Check `shairport-sync -V`, `shairport-sync -h`, and `mpg123 --list-modules` for
the installed PulseAudio backends. Back up `/etc/shairport-sync.conf` and merge:

```conf
general = {
    name = "FrostByte02";
    output_backend = "pa";
};
```

This snippet requires a build that supports `pa`. Select the same analog sink
through the verified user session's default sink. Check Avahi/mDNS locally; do
not open WAN ports or broaden unrelated network rules.

Shairport runs as a `joey` user unit ordered after `pipewire-pulse` and
WirePlumber. Its `pa` configuration explicitly selects the local socket and
analog sink. Defrost retains its existing system unit, account, working directory
and virtualenv command. Its drop-in sets `XDG_RUNTIME_DIR=/run/user/1000`,
`PULSE_SERVER=unix:/run/user/1000/pulse/native`, orders after `user@1000.service`,
and waits up to 20 seconds for `pactl info` before starting. There is no Defrost
dependency on Shairport. No TCP/anonymous audio access was enabled.

From a `joey` session, actual management commands are:

```bash
sudo systemctl restart defrost.service frostbyte-audio-manager.service
systemctl --user restart shairport-sync.service
systemctl --user status shairport-sync.service
sudo journalctl -u defrost.service -u frostbyte-audio-manager.service
```

This host's user journal is unavailable; receiver warnings appear in user-unit
status. It reports optional system-bus D-Bus/MPRIS registration warnings, which do
not prevent AirPlay advertisement. Those optional integrations are not used.

The website's original unit selected `/usr/bin/python3.13`, which lacked Paho
MQTT even though the listener's virtualenv had it. A later website-queue failure
was repaired with the Python override above, without installing dependencies or
restarting the listener. For future reinstallations, invoke `audio_manager.py
--install` using the same virtualenv Python. Inspect `systemctl cat
frostbyte-audio-manager.service` to include overrides when diagnosing this error.
The pre-fix unit snapshot is in `/home/joey/defrost-web-python-backup-20261114`.

## Acceptance and rollback

### Automatic alert dismissal

In the receiver's user configuration, add the following top-level group.
Use the installed application path and run the listener and receiver as the
same user.

```conf
sessioncontrol = {
    run_this_before_play_begins = "/usr/bin/python3 /opt/joey/defrost/airplay_activity.py start";
    run_this_after_play_ends = "/usr/bin/python3 /opt/joey/defrost/airplay_activity.py stop";
    wait_for_completion = "yes";
};
```

Under `[Service]` in the Shairport user unit, add both lines so a restart or
unexpected receiver exit clears the active state.

```ini
ExecStartPre=/usr/bin/python3 /opt/joey/defrost/airplay_activity.py stop
ExecStopPost=/usr/bin/python3 /opt/joey/defrost/airplay_activity.py stop
```

Reload the user unit and restart the receiver and listener. While playing music
with the manual alerts switch enabled, send a known alert. Confirm it is
recorded as skipped and never plays. Disconnect AirPlay and send a fresh alert.

### Website name control

The deployed receiver's `general` section now includes a dedicated file:

```conf
general = {
    @include "/opt/joey/defrost/airplay-name.conf"
    output_backend = "pa";
};
```

That fragment contains only `name = "FrostByte02";` (or the saved custom name).
The website's JSON config sets `airplay_name_path` to that absolute file path.
Both website and receiver run as `joey`. A saved name atomically replaces the
fragment and restarts only `joey`'s Shairport user service. No sudo or arbitrary
unit/config editing is exposed. A failed application attempts to restore the
previous fragment and receiver; the website reports failure rather than success.
Refresh name after any unconfirmed save. Legacy deployments without this opt-in
keep normal alerts and display name control as unavailable. Do not point this
setting at the complete Shairport configuration.

Names are trimmed, limited to 50 UTF-8 bytes, and exclude control characters and
Shairport's percent substitution syntax. Quotes and backslashes are escaped as
libconfig strings. Saving a different name disconnects current AirPlay playback;
reselect the new name in the iPhone picker. Repeatedly saving the same name does
not restart playback. Names persist because the receiver reads the fragment on
every start. Audio routing, hostnames, MQTT topics, alert preferences and the
Defrost worker remain unchanged.

To roll back only name control, restore the saved pre-rename receiver config and
website/config files from `/home/joey/defrost-name-backup-20261114`, restart the
website system service and the Shairport user service. Do not restart Defrost.

### Playback checks

1. Verify a normal alert and its configured volume/gain with AirPlay idle.
2. Turn alerts off in Settings; send requests and verify skipped activity.
3. In iPhone Control Center choose `FrostByte02`; play Spotify through the amplifier.
4. Disconnect music, enable alerts, and confirm only newly submitted clips play.
5. Confirm current-clip completion and queued-clip invalidation on disable.
6. Restart each service independently. Reboot; verify remembered preference,
   receiver discovery and real playback without interactive login.

If routing fails, stop/disable the new Shairport unit in its actual scope, restore
the backed-up audio configuration and Defrost unit/config, set the backend back
to `alsa`, reload the appropriate systemd manager and restart Defrost. Restore
the prior fixed/ALSA volume configuration. Send a known alert and listen. Do not
blindly uninstall mixer packages or delete the saved alerts preference; enable
alerts explicitly when testing recovery.

For this host, rollback routing by stopping/disabling the **user** Shairport
unit, restoring the saved `config.json` and Python files under
`/opt/joey/defrost`, and removing only the added
`/etc/systemd/system/defrost.service.d/airplay.conf`. Reload the system manager
and restart Defrost. The original config selects the direct Headphones ALSA
device. Restore `Linger=no` with `sudo loginctl disable-linger joey` only after
returning audio clients to their original arrangement. The package receiver
unit should remain disabled/masked to avoid taking exclusive output. No global
PipeWire configuration was changed. Full rollback has not been exercised.

An approved repair restored missing BLAS/LAPACK master linker symlinks with
`update-alternatives --auto libblas.so.3-aarch64-linux-gnu` and the corresponding
`liblapack` group, followed by `ldconfig`. Existing library payloads and versions
were retained; do not undo this repair when rolling back the AirPlay feature.

If settings cannot be read, the listener skips alerts and logs the failure rather
than silently enabling a previously disabled speaker. Repair file permissions or
restore a valid backup; then verify the website toggle and send a fresh request.

## References

- [Shairport service and build guidance](https://github.com/mikebrady/shairport-sync/blob/master/BUILD.md)
- [paplay arguments](https://manpages.debian.org/trixie/pulseaudio-utils/paplay.1.en.html)
- [mpg123 arguments](https://manpages.debian.org/trixie/mpg123/mpg123.1.en.html)
- [Debian Shairport security tracker](https://security-tracker.debian.org/tracker/source-package/shairport-sync)
- [Debian PulseAudio security tracker](https://security-tracker.debian.org/tracker/source-package/pulseaudio)
