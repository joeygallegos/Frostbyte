# Frostbyte outdoor rock-speaker box — hardware plan

Design proposal, checked 2026-10-23. This is a separate ESP32 firmware build; it does not change the existing Linux/MQTT player. Hardware has not been assembled or tested. Prices are USD before shipping/tax unless stated, and availability can change.

Open `architecture.drawio` in draw.io / diagrams.net. It contains an overview and a wiring-detail page. `architecture.svg` and `architecture.png` preview the overview.

For a visual plan with embedded diagrams, the full bill of materials and a filterable requirements breakdown, open [plan.html](plan.html). The requirements are also available in [requirements.md](requirements.md). All physical acceptance checks are still pending.

## Intended behavior

On motion, play a random completed MP3 from the microSD card through **one passive wired rock speaker**, with the ESP32, SD card and small amplifier in a separate weatherproof electronics box. Ignore motion during playback, apply a configurable cooldown, and re-arm after the detector clears. Start automatically after power returns. Allow the outdoor PIR approximately 60 seconds to warm up.

The baseline uses one Theater Solutions R4S from the 2R4S pair. The second rock is a spare; the purchase budget includes the whole pair. There are no bare speaker cones, speaker openings, or speaker gaskets in the electronics box. Run an outdoor speaker cable between the box and rock. The rock needs no separate power cable, Bluetooth pairing, charging, or wake-up button.

The ESP32 creates a password-protected Wi-Fi access point. A phone connects to Frostbyte and opens a local website to upload, list, delete, and test MP3s. No router, MQTT broker, internet, or Linux computer is needed. Initially pause motion playback during uploads. Stream uploads to a temporary file, enforce size/free-space/filename limits, and rename only after completion; unfinished uploads never enter the random selection. Store volume and cooldown in internal nonvolatile settings.

## Parts to buy

| Ref | Qty | Part / purchase reference | Price or budget | Selection notes |
| --- | ---: | --- | ---: | --- |
| U1 | 1 | [Waveshare ESP32-S3-Zero-M](https://www.waveshare.com/esp32-s3-zero.htm), header version, 4 MB flash / 2 MB PSRAM | $8–12 allowance | Compact Wi-Fi controller with USB-C programming. Match this exact board's pinout; do not substitute a C3 board. Price allowance, not a verified quote. |
| U2 | 1 | [Adafruit microSD SPI/SDIO breakout, PID 4682](https://www.adafruit.com/product/4682) | $3.50 listed | Power and signals are **3.3 V only**. Use SPI and keep wires short. |
| SD1 | 1 | Name-brand 16 or 32 GB microSDHC card, e.g. SanDisk High Endurance | $8–15 allowance | FAT32; buy from an authorized retailer. A playback device with infrequent uploads does not need a large card. |
| U3 | 1 | [Adafruit MAX98357A mono I2S amplifier, PID 3006](https://www.adafruit.com/product/3006) | $5.95 listed | Low-cost baseline for short, nearby sound effects. At 5 V into this 8 ohm rock it provides up to 1.8 W at 10% distortion, less for clean audio. Use the default mono mix. Audition at 10 ft before final deployment; see amplifier qualification below. |
| SP1 | 1 pair purchased; 1 rock used | [Theater Solutions by Goldwood 2R4S sandstone wired rock speakers](https://www.goldwood.com/theater-solutions-2r4s-outdoor-sandstone-rock-2-speaker-set-for-yard-patio-pool-spa/) | $73.99 per pair listed | Each is 8 ohm, 4.5-inch woofer, approximately 8 x 7.5 x 6.75 inches overall. Manufacturer describes weather-resistant sealed cabinets; no specific IP rating established here. Keep upright above puddles and follow placement instructions. Retain second rock as a spare. |
| PIR1 | 1 | [Optex LX-402 outdoor wired PIR](https://www.jmac.com/Optex_LX_402_p/OPTEX-LX-402.htm) | Obtain quote; allow $100–150 | Documented outdoor **IP54**, not IP65 or submersible. 10.8–13.2 V DC, up to 25 mA, isolated N.O./N.C. alarm output. Reliable interface example, but expensive for this project. See cheaper candidate below before ordering. |
| PS1 | 1 | Regulated, safety-listed 12 V DC adapter, at least 2 A, center-positive 5.5 x 2.1 mm plug | $15–25 allowance | Keep adapter and mains connections indoors/dry. Only low-voltage DC runs to the box. This supply powers PIR1 continuously and U5; the PIR must never switch the controller's power. |
| U5 | 1 | [Adafruit UBEC 5 V / 3 A step-down converter, PID 1385](https://www.adafruit.com/product/1385) | $9.95 listed | Lower-cost replacement for the previous regulator. 12 V input feeds the 5 V bus for ESP32 and U3. Identify IN/OUT before connecting, verify output with a meter, and test temperature and voltage under load. Its heat-shrink sleeve is not a weatherproof enclosure. |
| J1 | 1 | Female 5.5 x 2.1 mm DC jack to screw-terminal adapter, rated at least 2 A | $2–4 allowance | Place the mated barrel connection **inside** the enclosure; bring the cable through a gland. No exposed ordinary barrel jack in rain. |
| F1 | 1 set | 2 A time-delay fuse and inline holder, rated for DC | $3–5 allowance | In the positive 12 V lead after entry. Confirm fuse, wiring, and startup current together on the bench. |
| C1 | 1 | 470 uF, 10 V or higher electrolytic capacitor | $1 allowance | Across 5 V/GND near amplifier power connections; observe polarity. Keep each breakout's onboard bypass capacitors. |
| R1/R2/C2 | 1 each | 10 kohm resistor, 1 kohm resistor, 100 nF ceramic capacitor | $1 allowance | Dry-contact input pull-up, series resistor, and local filter shown on diagram page 2. Firmware still debounces the input. |
| ENC1 | 1 | UV-resistant polycarbonate IP65/IP66 junction box, nominal 120 x 120 x 90 mm; [Hammond 1554P2GY](https://www.hammfg.com/part/1554P2GY) is a named enclosure reference | $15–25 generic allowance; Hammond $30–45 allowance | Electronics only; no speaker cutouts. For a cheaper box, require a documented outdoor rating, lid gasket, mounting provisions and enough internal clearance; do not substitute an unrated craft/project box. Check physical fit before drilling. |
| G1/G2/G3 | 3 | IP68 nylon cable glands with sealing washers and locknuts | $6–12 total allowance | Separate entries for power, PIR cable and speaker cable. Size to cable outside diameter; unused holes need rated plugs. |
| V1 | 1 | Outdoor-rated hydrophobic pressure-equalization vent, IP67/IP68 with mounting seal | $5–10 allowance | Helps pressure equalization; does not eliminate condensation. Install per its instructions. Do not use an open ventilation hole. |
| M1 | 1 set | Stainless fasteners, nylon standoffs, mounting plate and UV-resistant shade/rain hood | $5–10 allowance | Mount electronics box and PIR on stable supports. No speaker mounting gaskets or grille fabrication required. Do not drill or modify the sealed rock cabinet. |
| W1 | 1 set | 22–24 AWG internal hookup wire, outdoor-jacketed four-core PIR cable, solder/perfboard or locking connectors | $8–15 allowance | Secure connections for deployment; no loose solderless breadboard. Separate audio output/power wiring from antenna and SD signals. |
| W2 | 1 run | 16 AWG two-conductor outdoor/wet-location speaker cable, UV-resistant; direct-burial rated if buried | $8–15 short-run allowance | Buy actual length plus service loops. CL3 alone does not mean suitable for direct burial or outdoor exposure. Keep speaker run short (target no more than 10 ft for this small class-D amp); qualify longer runs and EMC separately. |
| J2 | 2 splices | Gel-filled, outdoor/direct-burial-rated wire connectors sized for both cable and rock's lead gauge | $4–8 total allowance | Seal both speaker lead splices. Ordinary wire nuts, exposed terminals and tape-only joints are unsuitable in rain. Keep joints out of standing water. |
| USB1 | 1 | USB-C data cable | Reuse, or $3–6 | For programming inside/dry. Disconnect external DC before connecting computer USB to avoid tying together power sources on this board. |

**Budget:** approximately **$190–270 excluding the outdoor PIR**, or **$290–420 with the Optex allowance**, using the generic enclosure allowance. A named Hammond enclosure adds roughly $15–20. These rounded ranges include the entire $73.99 rock pair, short cable runs and small-item allowances; they are not cart quotes. Reusing a suitable adapter, SD card or enclosure reduces cost. The rain-exposed PIR remains the largest cost/selection tradeoff.

### Amplifier qualification and possible upgrade

The speaker manufacturer's recommended amplifier range is **10–125 W per channel**. Our $5.95 MAX98357A baseline is deliberately below that recommendation: its electrical 8 ohm load is supported, but this is a **low-power prototype for nearby sound effects**, not a manufacturer-matched full-output installation. Underpowering does not by itself damage a speaker; driving the amplifier into clipping is what we must avoid. A larger cabinet does not guarantee adequate volume with this amplifier, and the published 94 dB speaker sensitivity lacks enough measurement detail here for a dependable SPL prediction.

First audition one rock with the MAX98357A using the intended clips at 10 ft. If clean output is insufficient, replace U3 with an I2S line-output DAC and a 12 V amplifier specified to deliver approximately 10 W into 8 ohms. That upgrade needs verified parts, input/mute behavior, supply/fuse sizing and closed-box thermal checks before purchase. It is not included in the baseline budget or wiring diagram. Do not bridge channels, use a 70 V speaker, or attach the MAX98357A's speaker output to another amplifier's AUX input.

The second rock can be used later with its **own amplifier channel**. Do not connect it to the single baseline channel as an unreviewed wiring change. Start with one rock to keep the box and power needs small.

## Waterproof PIR choice and cost tradeoff

The low-risk interface is an outdoor wired PIR with **isolated dry contacts**, powered separately from its alarm contact. Connect only the contact to 3.3 V logic. The Optex example above is weatherproof IP54 and outdoor-rated; it is not an IP65 match. Follow its installation limits and add a rain hood where practical.

A cheaper candidate is [Sunbright Lighting DC12V-Motion-Sensor](https://www.sunbrightlighting.com/products/pir-and-motion-sensor-dc12v-low-voltage-for-outdoor-security-flood-lights-ip65-waterproof), listed at **$25.99 and IP65**. It has a **switched positive 12 V output**, not a dry contact or ESP32-safe logic output. Its listing specifies **5–30 W LED loads** and approximately 1/3/10 minute delay settings. A tiny optocoupler input is far below that stated load range. It is therefore **not a purchase-ready substitute**: obtain manufacturer confirmation of low-load operation, daytime motion mode, minimum hold time, off-state leakage and output type, or bench-qualify a sample first. Do not add a hot dummy load merely to satisfy the lighting specification. Never connect its output directly to a GPIO.

If that candidate is validated, retain the 12 V supply and 5 V buck and replace the dry-contact interface with a correctly rated 12 V optocoupler input. Firmware must account for the sensor remaining active for a minute or more. This option is shown as conditional on draw.io page 2.

An [Adafruit PID 189 hobby PIR](https://www.adafruit.com/product/189) costs $9.95, runs from 5 V and has a 3.3 V output, but is **not weatherproof**. It is useful for an indoor prototype only unless a separate validated weatherproof optical mounting is designed. It can use a 5 V supply without U5. It is not the proposed rain-exposed sensor.

## Electrical architecture

12 V DC splits to the outdoor PIR and the fixed 5 V regulator. The 5 V output branches independently to the ESP32 board's 5 V input and the single amplifier board. The ESP32's onboard 3.3 V regulator supplies the SD breakout and the input pull-up. All internal DC grounds are common; the PIR alarm contacts remain electrically separate from its supply terminals.

The ESP32 decodes MP3 in C firmware (ESP-IDF plus a compatible decoder to be selected during implementation) and sends PCM over I2S. U3 does not decode MP3; it converts PCM and drives the rock with its default (L + R) / 2 mono mix. Set a software volume ceiling below clipping. The relevant advertised maximum is **1.8 W at 8 ohms / 5 V with 10% distortion**, not the 3.2 W figure for a 4 ohm speaker.

The rock's two leads connect **only between U3's + and - speaker output**, through W2 and sealed J2 splices. Neither output is ground. No mains, DC power lead or 3.5 mm AUX connection goes to the passive rock. This baseline has no 3.5 mm line output; an external amplifier with AUX input would instead require a line-output DAC.

### Proposed GPIO allocation — confirm against board revision before assembly

| ESP32-S3 GPIO / rail | Connect to | Direction / constraint |
| --- | --- | --- |
| GPIO4 | U3 BCLK | I2S clock output |
| GPIO5 | U3 LRC/LRCLK | I2S frame clock output |
| GPIO6 | U3 DIN | I2S PCM data output |
| GPIO7 | Filtered PIR alarm contact input | Active-low; external 10 kohm pull-up to 3.3 V |
| GPIO10 | SD CS | SPI chip select output |
| GPIO11 | SD DI/CMD | SPI MOSI output |
| GPIO12 | SD CLK | SPI clock output |
| GPIO13 | SD DO/DAT0 | SPI MISO input |
| 5V | Regulated 5 V branch | Board power input; never apply 12 V here |
| 3V3 | SD 3V and R1 | Keep SD and GPIO signals at 3.3 V |
| GND | SD, U3, regulator, input filter | Common DC return, not speaker negative |

For the Optex contact: COM goes to controller GND. N.O. goes through R2 (1 kohm) to GPIO7. R1 (10 kohm) connects GPIO7 to 3.3 V; C2 (100 nF) connects GPIO7 to GND. The isolated contact closes on motion. Confirm terminal labels from the actual detector manual, not cable color. The sensor supply +12 V and 0 V are separate terminals. Do not attach 12 V to COM/N.O. in this design.

## Outdoor assembly and validation

Keep the electronics in a separate plastic enclosure so the ESP32 antenna can work. Leave the sealed rock cabinet intact. Position the rock upright on well-drained ground, slightly elevated above puddles/irrigation runoff, with its grille facing the intended listener; do not bury it. Keep the speaker-lead splices protected and use cable glands on the underside of the electronics box with drip loops. Card and USB access stay inside the gasketed lid; uploads remove the need for an external SD slot. A tree is not rain protection. Three cable entries and the vent are the only planned enclosure penetrations. Their seals and drilling quality determine the modified box's protection. Use a vent and inspect for condensation; a desiccant pack cannot replace sealing and thermal design. Electronics/card temperature limits determine the finished operating range. Neither the rock's weather-resistant description nor an enclosure rating makes the entire installation certified IP65.

Mount PIR on a stable bracket aimed at the path, away from moving sun-heated foliage and direct glare. Apply firmware debounce/cooldown and allow it to clear before retriggering. Verify detection at approximately 10 ft in hot and cold conditions. The previous SPL estimate was for a different speaker and **does not apply to this rock**. Verify the actual clips through one rock at 10 ft, including wind/rain/background noise, before treating the amplifier choice as final.

Before unattended deployment: verify 12 V input polarity and 5 V output with a meter; test Wi-Fi upload plus playback transitions for brownouts; check regulator/amp temperature at maximum allowed volume in the closed box; interrupt an upload and cycle power; check card-full and no-file behavior; check dry-contact idle/trigger levels; water-test the unpowered enclosure and inspect internally after drying the exterior. None of these physical tests have been performed yet.

## Sources and status

- [Goldwood 2R4S manufacturer listing](https://www.goldwood.com/theater-solutions-2r4s-outdoor-sandstone-rock-2-speaker-set-for-yard-patio-pool-spa/): pair price, 8 ohm impedance, dimensions, weather-resistant construction and recommended 10–125 W/channel amplifier range. Weather resistance is not a documented numerical IP rating here.
- [Adafruit mono amp](https://www.adafruit.com/product/3006) and [SD board](https://www.adafruit.com/product/4682): interface/power limits and listed prices.
- [Waveshare documentation](https://docs.waveshare.com/ESP32-S3-Zero) and [schematic](https://files.waveshare.com/wiki/ESP32-S3-Zero/ESP32-S3-Zero-Sch.pdf): controller configuration and power arrangement.
- [Optex manufacturer documentation](https://www.optex.co.jp/e/download-file/intrusion-detection/tdphtg0000002vo2-att/tdphtg0000002voi.pdf): IP54, supply, contact output and warm-up. Price is an allowance, not a verified supplier quote.
- [Adafruit UBEC](https://www.adafruit.com/product/1385): 5 V output, 12 V input suitability and price.
- [Hammond series](https://www.hammfg.com/electronics/small-case/plastic/1554): polycarbonate enclosure selection and dimensions. Enclosure/accessory prices are allowances.
- [Sunbright candidate](https://www.sunbrightlighting.com/products/pir-and-motion-sensor-dc12v-low-voltage-for-outdoor-security-flood-lights-ip65-waterproof): IP65 claim, switched output, load and delay restrictions. Compatibility unresolved as described above.

No software dependencies were added or upgraded. No firmware, mains wiring, PCB layout, or production weatherproof certification is included in this planning deliverable.
