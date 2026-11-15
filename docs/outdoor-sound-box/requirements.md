# Outdoor rock-speaker requirements

Revision 02 — 2026-10-23. All requirements remain unverified. Required means requested outcome; proposed means a design/reliability choice. See `plan.html` for diagrams, parts and open decisions.

## Playback

### F01 — Standalone operation (required)

Run without a PC, Linux host, MQTT broker, internet connection, or phone remaining connected.

Acceptance: Apply DC power with no network available; motion still starts a clip.

Status: not yet verified.

### F02 — Motion-triggered sound (required)

Use an outdoor motion sensor to trigger local MP3 playback.

Acceptance: Walk through the intended detection zone and hear a playable clip.

Status: not yet verified.

### F03 — Random track selection (required)

Choose an MP3 from the completed files on the memory card for each accepted trigger.

Acceptance: With several clips loaded, repeated trials exercise the available selection; do not require every adjacent choice to differ.

Status: not yet verified.

### F04 — Local removable storage (required)

Store MP3 files on a memory card that remains inside the dry enclosure.

Acceptance: Files remain present and playable after restart; card can be serviced with power disconnected.

Status: not yet verified.

### F05 — Wired rock speaker (required)

Use one passive outdoor rock speaker, connected by speaker wire to the electronics box.

Acceptance: The rock plays without Bluetooth pairing, batteries, charging, or its own DC power cable.

Status: not yet verified.

### F06 — Audible at approximately 10 feet (required)

Make the intended short clips clearly noticeable at the listening position; verify spoken clips are understandable if used.

Acceptance: Listen at 10 ft with the actual enclosure, rock placement, clips, and representative outdoor noise. This has not been demonstrated.

Status: not yet verified.

### F07 — One clip at a time (proposed)

Finish the current clip before accepting another motion-triggered clip.

Acceptance: Repeated motion during playback does not overlap, interrupt, or create a backlog of clips.

Status: not yet verified.

### F08 — Cooldown and re-arm (proposed)

Apply an adjustable cooldown and require the detector to clear before triggering again.

Acceptance: A held-active sensor does not loop playback continuously; verify the selected hold time. Default cooldown is still to be chosen.

Status: not yet verified.

### F09 — Persistent volume settings (proposed)

Provide adjustable volume and cooldown; retain settings across power cycles.

Acceptance: Save settings, restart, and confirm the same settings are applied with a safe volume limit.

Status: not yet verified.

## Uploads

### N01 — Device-hosted website (required)

Serve the MP3 management page directly from the ESP32 to a phone or laptop browser.

Acceptance: Open the page from a device connected to the sound box; no separate server serves the page.

Status: not yet verified.

### N02 — Direct Wi-Fi access (proposed)

Create a password-protected Frostbyte access point with a documented local address.

Acceptance: Join the device network and open the local page without internet. Access-point credentials are supplied during setup.

Status: not yet verified.

### N03 — Browser MP3 upload (required)

Transfer MP3 files from a browser onto the memory card.

Acceptance: Upload a supported MP3 and play it from the device after the transfer finishes.

Status: not yet verified.

### N04 — Simple file management (proposed)

List clips and provide delete and test-play actions with clear results.

Acceptance: Uploaded files appear in the list; test plays through the rock; delete requires confirmation and removes only the selected file.

Status: not yet verified.

### N05 — Incomplete upload isolation (proposed)

Write uploads to temporary files and publish them to the playable list only after success.

Acceptance: Disconnect Wi-Fi or power mid-upload; the partial file never plays and can be cleaned up after restart.

Status: not yet verified.

### N06 — Input and capacity limits (proposed)

Restrict filenames to the audio directory, prevent traversal/overwrite, check free space and file size, and reject unsupported content.

Acceptance: Try a duplicate name, invalid file, oversized file, full card, and path-like name; each produces an understandable error without changing other files. Size limit remains to be chosen.

Status: not yet verified.

### N07 — Predictable card access (proposed)

Pause motion playback during uploads and block conflicting delete/test actions.

Acceptance: Upload while moving near the sensor; the transfer completes without card corruption, overlapping access, or a queued sound burst.

Status: not yet verified.

## Hardware

### H01 — Separate C firmware (required)

Provide a separate embedded C firmware project that can be compiled and flashed to the ESP32.

Acceptance: Build from documented source, flash the selected board, and demonstrate operation. Firmware is not implemented in this plan.

Status: not yet verified.

### H02 — ESP32-S3 controller (proposed)

Use Waveshare ESP32-S3-Zero-M with 4 MB flash and 2 MB PSRAM as the proposed controller.

Acceptance: Confirm board variant, GPIO allocation, decoder memory use, and simultaneous Wi-Fi/storage operation on real hardware.

Status: not yet verified.

### H03 — FAT32 microSD interface (proposed)

Use a 16 or 32 GB microSDHC card and the Adafruit 4682 breakout with 3.3 V power/signals.

Acceptance: Mount the card, enumerate completed MP3s, upload files, and play without SD errors. Never apply 5 V to the SD board.

Status: not yet verified.

### H04 — Correct audio interface (proposed)

Decode MP3 in the ESP32 and send PCM over I2S to the amplifier.

Acceptance: Play the agreed MP3 formats and sample rates at normal speed. Supported encoding limits still need selection and testing.

Status: not yet verified.

### H05 — Single-channel amplifier baseline (proposed)

Use one MAX98357A channel into one 8 ohm rock, with a software volume ceiling.

Acceptance: Confirm clean volume at 10 ft. The 1.8 W rating at 10% distortion is a ceiling, not a clean-power target; upgrade if this test fails.

Status: not yet verified.

### H06 — DC-powered installation (required)

Power the unit from a regulated external DC supply with a jack or equivalent sealed cable entry.

Acceptance: Operate continuously from DC; after an outage, restart automatically without a button press.

Status: not yet verified.

### H07 — 12 V / 5 V / 3.3 V rails (proposed)

Supply the outdoor PIR at 12 V, use a 5 V UBEC for ESP32 and amplifier, and use 3.3 V for SD and GPIO signals.

Acceptance: Meter-check polarity and rails; Wi-Fi, SD writes, and allowed-volume audio cause no resets or rail excursions outside component limits.

Status: not yet verified.

### H08 — Safe signal connections (proposed)

Read isolated PIR contacts through the input filter; keep powered sensor outputs away from GPIO. Neither amplifier output is ground.

Acceptance: Check contact idle/trigger states and continuity before power-up. Do not join speaker negative to DC ground or AUX.

Status: not yet verified.

## Outdoors

### O01 — Rain-exposed use (required)

Design for outdoor rain under a tree; treat canopy coverage as shade rather than weather protection.

Acceptance: Install per the enclosure, cable, connector, sensor, and speaker environmental limits; verify the assembled system stays dry.

Status: not yet verified.

### O02 — Weatherproof electronics box (required)

Keep controller, card, amplifier and connections dry in a separate gasketed enclosure.

Acceptance: No speaker cutouts; inspect lid gasket, mounting holes, cable entries and interior after an unpowered rain/water test.

Status: not yet verified.

### O03 — Three sealed cable entries (proposed)

Use correctly sized glands for DC power, PIR cable and speaker cable, with downward entry and drip loops.

Acceptance: Pull gently on each cable and inspect compression seals; no cable movement or water path into the box.

Status: not yet verified.

### O04 — Outdoor motion sensor (required)

Use a PIR suitable for its actual rain exposure, with the correct supply and ESP32-compatible interface.

Acceptance: Verify environmental rating and detection at 10 ft. Exact affordable sensor remains open; IP54 Optex and unqualified IP65 lighting sensor are not interchangeable.

Status: not yet verified.

### O05 — Outdoor speaker wiring (required)

Use wet-location/UV-rated cable and sealed lead splices; use direct-burial-rated materials if buried.

Acceptance: No exposed copper or tape-only outdoor joints; cable and splice ratings match the installation.

Status: not yet verified.

### O06 — Condensation and temperature management (proposed)

Use a sealed hydrophobic pressure vent, shade, and component-appropriate temperature limits.

Acceptance: Test closed-box heat at permitted volume, inspect condensation, and document the final operating temperature range before year-round use.

Status: not yet verified.

### O07 — Stable placement (required)

Keep the rock intact, upright and above puddles; mount the PIR and electronics securely.

Acceptance: Rock grille faces listeners, wiring is strain-relieved, and movement/foliage/glare does not create persistent unwanted triggers.

Status: not yet verified.

### O08 — Dry mains power (required)

Keep the AC adapter and mains connections in an appropriate dry/protected location; run only low-voltage DC to the sound box.

Acceptance: Inspect the complete power route and voltage drop at the planned cable length before deployment.

Status: not yet verified.

## Verification

### V01 — Boot and fault behavior (proposed)

Handle PIR warm-up, missing/full card, missing MP3s, invalid audio, sensor held active and restarts.

Acceptance: No crash, unsafe volume burst, continuous trigger loop, or partial-file playback in the documented fault cases.

Status: not yet verified.

### V02 — Prove the listening goal (required)

Qualify the selected amplifier and rock using actual sound clips.

Acceptance: Pass the 10 ft audibility test before treating the amplifier as a final selection; record the volume setting and conditions.

Status: not yet verified.

### V03 — Prove the sensor interface (required)

Validate actual PIR power, output type, hold time, daylight mode and minimum-load behavior.

Acceptance: A compatible sensor drives the 3.3 V input correctly. Reject the budget lighting sensor unless low-load compatibility is established.

Status: not yet verified.

### V04 — Delivery and maintenance guide (proposed)

Document the final BOM, draw.io wiring, firmware build/flash steps, Wi-Fi setup, supported MP3s and outdoor servicing.

Acceptance: Another person can assemble, flash, upload clips, recover from errors and replace the card using the supplied guide.

Status: not yet verified.
