# Frostbyte02 boot failure: root cause analysis

Incident reported and recovery performed: November 13, 2026 (America/Chicago).

Status: **bootability restored, confirmed by the user; initiating cause and final card checksum discrepancy unresolved.**

## Summary

Frostbyte02 stopped at the Raspberry Pi OS startup screen. SSH was unavailable,
and the device did not appear in UniFi. Offline examination found widespread
loss of installed system files from their expected paths, including the ARM64
dynamic loader required to execute systemd. This missing loader was independently
sufficient to prevent normal startup.

The filesystem was structurally consistent when examined, but its installed OS
contents were incomplete. Many missing files survived under inode-number names
in `lost+found`. Restoring exact-version package contents and damaged package
records in a working image, then applying the changes to the original microSD,
restored bootability. The user subsequently reported, “That fixed it.”

**The initiating cause is undetermined.** Neither a failing card, a power event,
an update, nor a particular earlier repair operation has been established as the
cause. The card's final whole-device checksum also differed from the repaired
image; a successful boot does not resolve that discrepancy.

## Impact and scope

- Normal startup, SSH access, and network presence were unavailable during the
  incident. Frostbyte could not be operated normally on the affected host.
- Exact outage start, duration, and any missed playback requests were not measured.
- The affected host used Raspberry Pi OS / Debian 13, ARM64, on a 15,728,640,000-byte
  microSD. WSL Ubuntu was the recovery environment, not the installed Pi OS.
- Post-repair boot success is user-confirmed. Independent checks of production
  MQTT connectivity, audio playback, and sustained service operation were not run.
- No application source changes or dependency upgrades were required for recovery.

## Evidence and causal assessment

| Observation | What it establishes | What it does not establish |
| --- | --- | --- |
| Startup stopped after the visible `rootfs: clean` message; keyboard console shortcuts did not help | Normal startup was not completing | The last printed message identifies the failing operation |
| Original image passed all five `e2fsck -fn` passes; over 7 GiB was available | No structural ext4 errors were detected; disk exhaustion was not the blocker | OS files were complete or the card was physically healthy |
| `/usr/lib/aarch64-linux-gnu`, `/usr/lib/python3`, and `/usr/lib/os-release` were absent | Essential installed system paths were missing | Which event removed or disconnected them |
| Systemd's ELF interpreter was `/lib/ld-linux-aarch64.so.1`; its symlink target was absent | Normal execution of systemd was blocked by the missing loader | Every other startup problem was identified |
| Installed checksum manifests identified 24,326 absent regular-file paths | Damage extended well beyond one executable | Files without surviving checksum metadata were unaffected |
| 22,969 missing paths had checksum-identical recovered files; 1,357 did not | Much of the content remained recoverable, but simple renaming was insufficient | Every unmatched file was physically unrecoverable |
| `lost+found` contained 31,436 regular files and 788 top-level directories | Recovery/orphaned-file content already existed in the first captured image | When it appeared, who performed recovery, or whether an earlier repair caused the incident |
| FAT boot partition had a dirty flag | It was not recorded as cleanly unmounted | A power failure caused the original outage; troubleshooting shutdowns could also contribute |

The confirmed failure chain is:

1. Essential installed files were absent from their required paths.
2. The missing ARM64 loader prevented normal execution of systemd.
3. Normal initialization could not bring up networking, SSH, and application services.

The first step's initiating event is unknown. The repair changed several things
together, so the successful boot is not a controlled experiment isolating one
change. The loader finding nevertheless demonstrates a sufficient boot blocker.

### Initiating hypotheses still open

These possibilities are unranked because the evidence does not distinguish them:

- **SD media/controller or write-path malfunction.** Consistent with extensive
  damage and worth investigating, but no controlled media test or captured MMC
  error establishes it. A successful read and boot do not prove reliability.
- **Interrupted writes or a power problem.** Plausible, but incident-time power
  history and undervoltage evidence were not captured.
- **An earlier recovery operation reconnecting orphaned files without their
  original paths.** Consistent with `lost+found`; its timing and initiating damage
  are unknown. This is a possible intermediate event, not a proven original cause.
- **Software or human activity damaging directory entries or removing files.**
  Not established by the available logs. No specific update, command, or actor is
  implicated, and no evidence establishes malicious activity.

## Recovery sequence

| Phase | Action and result |
| --- | --- |
| Initial diagnosis | Revealed boot text, confirmed lack of SSH/network presence, and moved to offline examination |
| Preservation | Created a complete original-card image and a separate Frostbyte/settings archive; verified their integrity |
| Examination | Mounted the original image read-only without journal replay; checked ext4, installed manifests, recovered files, and startup requirements |
| Staging | Created a separate working image; recorded 29,342 package-path restorations in `restored-files.jsonl`, plus three checksum-matched HEIF files and their library symlink |
| Package repair | Restored 137 package control files and 27 file lists, including missing/truncated records; replaced 54 checksum-mismatched non-configuration files with exact-version package copies |
| Boot diagnostics | Cleared the FAT dirty flag and enabled visible startup status in `cmdline.txt` |
| Offline validation | Package audit was clean; package verification reported no missing files; ext4 and FAT checks passed after all mount references were released |
| Write-back | Checked and wrote 2,062 changed 1 MiB blocks, totaling 2,162,163,712 bytes; original contents of every planned block matched the backup before writing |
| Verification exception | Whole-card read-back checksum did not match the repaired image; no verified-success result was produced |
| Boot test | At the user's request, stopped further work and released the card; the user tested it in the Pi and confirmed recovery |

Exact installed versions were retained. Indexed downloads were checked against
signed repository metadata; other sources included exact cached archives and
official HTTPS archives checked for package identity and installed payload
checksums. ARM maintainer scripts were not executed during reconstruction.

Existing configuration-like files were preserved. A comparison of 2,304 existing
regular files across `/etc`, `/opt/joey`, and `/home/joey` found no content changes
in the working image; existing file symlinks were checked too. This comparison
preceded write-back and is not proof of byte-for-byte preservation on the card.

## Validation and unresolved exception

ARM64 QEMU checks in a temporary chroot passed for systemd, Bash, NetworkManager,
SSH configuration, Python standard libraries, Frostbyte Python syntax, the
listener's virtual environment and Paho MQTT import, and mpg123. The MQTT client
loaded and printed help/version; its help command returned status 1. These checks
did not exercise the Pi kernel, hardware, live MQTT connections, or audio output.

The final package audit was empty. Package verification retained 14 differences
in configuration or configuration-like files rather than overwriting settings.
Both final unmounted filesystem checks returned zero.

The original backup was rehashed successfully before write-back:

```text
Original image: 4cc83f4bbfc65f5cb7d3426ffe2353f0033c5c055335c733ad8ed427b0eb8f47
Repaired image: 57884a7da780f4fdeec2b2a2847c47a8b3ed10264ee7882e57a267a9feda753b
Card read-back: f52d0371067cba4bdfe664a8c4bd17929382013eb81d690c8730e645287979b2
```

The write tool verified the original baseline only for planned changed blocks.
Differences elsewhere, filesystem metadata changes, a write problem, or another
unmeasured discrepancy could explain the final mismatch. No subsequent block
comparison located it. **It must not be described as a verified whole-card write
or dismissed as harmless metadata.** The earlier recovery summary has been
corrected to reflect this result.

## Follow-up actions

These are recommendations, not changes already made.

| Priority | Action | Completion evidence |
| --- | --- | --- |
| Next operational check | Confirm SSH, networking, `defrost.service`, the audio manager, a normal MQTT request, and actual audio playback | Recorded results for each check; boot alone is insufficient |
| Before discarding recovery artifacts | Retain both images, the application/settings archive, checksums, and repair logs | Readable backups with verified checksums and a documented restore procedure |
| Next maintenance window | Move to known-good replacement storage after taking a fresh backup | Successful boot and application checks on replacement media; this mitigates uncertainty without declaring the old card defective |
| If investigating the mismatch | Compare the old card by block against the repaired image, classify differences, and check repeat-read stability | A documented explanation or a reproducible storage error; account for legitimate changes from the now-running system |
| Routine operation | Maintain application/configuration backups and a tested replacement image | A successful restore rehearsal |
| Routine operation | Review power supply/cable suitability and clean shutdown practices | Findings recorded; take corrective power action if evidence warrants it |
| Diagnostics improvement | Consider bounded persistent or remote boot/kernel logs | Incident-time evidence survives reboot without unbounded SD writes |

Destructive capacity/write testing should wait until data is preserved and the
suspect card is out of service. No live-server or additional card investigation
was performed for this RCA.

## Evidence and independent review

Recovery artifacts are stored locally in `D:\PiRecovery-20261113`, outside this
repository. Images and the settings archive contain private data and should not
be committed or published.

Key artifacts: `inventory.json`, `ext4-check.txt`, `ext4-check-repaired.txt`,
`fat-check-repaired.txt`, `restored-files.jsonl`, `metadata-restoration.jsonl`,
`replaced-damaged-files.jsonl`, `dpkg-verify-ready.txt`, `dpkg-audit-ready.txt`,
`preserved-data-check.json`, `runtime-checks.json`, `write-plan.json`, and
`write-card.log`. `diagnosis.txt` is a historical pre-repair assessment.

An independent read-only consultant reviewed the causal conclusions and
verification limits. The primary investigator checked numerical claims against
the saved artifacts. The consultant's central distinction is retained: missing
essential OS files explain the boot failure; the initiating cause remains unknown.

The separate tool review identified standard
[dpkg verification/audit](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html),
[debsums](https://manpages.debian.org/trixie/debsums/debsums.1.en.html),
[Debian package recovery](https://www.debian.org/doc/manuals/debian-reference/ch02.html#_rescue_with_the_dpkg_command),
and [QEMU user-mode testing](https://www.qemu.org/docs/master/user/) as applicable
tools. It did not identify a credible turnkey GitHub reconstruction tool for this
incident. Details are in the local `recovery-tools.md`.
