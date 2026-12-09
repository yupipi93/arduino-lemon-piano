# Clipless touch on battery power: why it fails outdoors, and what capacitive sensing can do

Date: 2026-12-09. Scope: Arduino Nano (ATmega328P TQFP, 16 MHz, 5 V), seven keys on
A0..A6, each with a fixed external 1 MOhm pull-up to +5 V, an alligator clip to a nail
in a lemon, the player touching one lemon with one finger and holding nothing else.
Numbers marked *model* come from
[`clipless-battery-touch-model.py`](clipless-battery-touch-model.py) in this folder
(`python3 -I clipless-battery-touch-model.py --selftest` exits 0; run it without the
flag for the tables).

## Executive summary

The hypothesis is **confirmed in its mechanism, with one correction**. A resistive
divider needs current to flow from the pin, through the body, back to circuit GND. A
floating battery device offers no DC path, so outdoors nothing moves. The correction:
the repo's own clipless log shows that the "DC dip" is not DC even when it works. During
one held clipless touch the readings jump between about 822 and a full 1023 within
100 ms, which a steady resistive path cannot do. What the firmware has been detecting
clipless is **50 Hz hum injected through the body**. A phone charger supplies that hum
through its Y-capacitor; an earthed PC or house wiring supplies it more weakly; outdoors
on a battery there is no source and no return. Capacitive sensing (CVD through the
internal 0 V channel) does not need earth. But a touch on a floating device adds only the
body capacitance **in series with the device's own capacitance to earth**. For a small box
plus power bank that is about 1 to 10 pF, so the model gives **about 6 to 50 counts per
sample** at prescaler 32 (baseline electrode 30 pF). On a charger or earthed supply the
same touch gives 220 to 230 counts. That is detectable outdoors only if the samples are
taken correctly (the node must recover between samples) and the noise floor is small.
The cheapest strong lever is to raise the device's coupling to earth or to the player:
set the power bank on the ground, or let the player stand on a foil sheet clipped to the
existing GND pin J2-8. That sheet is not a clip in the hand.

## 1. The hypothesis, tested against physics and the repo's own data

**DC needs a galvanic return. CONFIRMED.** Atmel's conducted-immunity note says it
plainly: touch circuits are "not affected by CM noise until human interaction takes
place... as no return path is provided to the noise source reference (usually earth)";
once touched, "the user's finger now provides a return path and effectively couples
noise directly into the capacitive sensor"
([Atmel AVR3000](https://ww1.microchip.com/downloads/en/AppNotes/doc8425.pdf), §2).
A battery device has no conductor to earth, so the only path from body to circuit GND is
capacitive: body to earth (100 to 200 pF,
[Microchip AN2934 §1.1](https://onlinedocs.microchip.com/oxy/GUID-A8A0085D-58D1-4E41-A07D-B93BFDE11AFE-en-US-4/GUID-057D7429-BF1E-4084-A4BA-296ABD29CE00.html)),
then earth to device GND (Cg, "~1 pF in a small battery-powered device" up to a short
circuit when GND is earthed, same source). A capacitor carries no DC, so the divider sees
nothing.

**The clipless "dip" is AC. STRONGLY SUGGESTED by repo data, not yet proven.**
`pcb/validation/probe-v0.7.1-R1-1M-SOLVED-2026-09-13.txt` (USB path
`pci-0000:00:14.0`, so powered from the PC's USB; one discarded conversion, then one
reading every 100 ms). The first clipless press, key 1, 5.1 to 6.1 s:

```
1003 886 1023 936 972 1023 822 1023 1000 997
```

The finger stayed on the lemon, yet three of ten samples are a full 1023. A resistive
leak gives a steady level. A 50 Hz signal sampled at random phase, clipped at the top by
the pull-up and the pin's clamp diode, gives exactly this. In the "gripping ground"
phase (a real DC path, 20.5 to 21.4 s) the readings never return to 1023 (750 to 922).
The clipless readings in that log need a 4 to 7 MOhm path if read as DC. To close it,
capture one channel at 2 kHz or more during a held clipless touch and look for a 20 ms
period (see *Apply here*).

**On a charger the hum source is the charger. CONFIRMED in mechanism; magnitude
UNVERIFIED for Sergio's charger.** TI says Y-capacitor leakage degrades touchscreens and
that smaller Y-caps improve "the sensitivity and performance of touchscreens"
([TI SLYT804](https://www.ti.com/lit/pdf/slyt804)). The touch-IC literature describes
charger noise as common-mode on both output leads, entering through the earth-coupled
finger. It also reports OEM specs demanding "95Vpp immunity in the 50-60Hz range"
([eeNews Europe, "Noise wars"](https://www.eenewseurope.com/en/noise-wars-projected-capacitance-strikes-back-against-internal-noise/);
secondary, vendor-authored). With the body at earth and the device GND swinging tens of
volts at 50 Hz, the touch current through the ~21 MOhm reactance of 150 pF develops volts
across the 1 MOhm pull-up. So a touch on a charger reads as large dips. The charger does
not give a DC reference. Its Y-cap gives the circuit a strong **AC** tie to mains, and so
to earth.

**Indoors on battery: intermittent. CONSISTENT.** The body picks up 50 Hz from house
wiring, and the floating device picks up part of the same field. The difference that
reaches the node is small and varies with posture and position. That matches "works in
some rooms". Outdoors there is neither source nor return, so nothing moves. The exact
body voltage indoors is UNVERIFIED (no primary source read).

## 2. CVD with the internal 0 V channel on the ATmega328P

Facts from the
[ATmega328P datasheet DS40002061A](https://ww1.microchip.com/downloads/en/DeviceDoc/ATmega48A-PA-88A-PA-168A-PA-328-P-DS-DS40002061A.pdf):

- S/H capacitor **C_S/H = 14 pF** behind **1..100 kOhm** of input path (Fig. 24-8).
  The source "should" be 10 kOhm or less (§24.6.1). 1 MOhm is 100 times that, which is
  why charge sharing works here and is also why recovery is slow (§2.3).
- **MUX3..0 = 1111 selects 0V (GND)**, 1110 the 1.1 V bandgap (Table 24-4). A6/A7 are
  ADC inputs only (§1.1.9), so CVD works on A6 and the charge-time method does not.
- Sample-and-hold is **1.5 ADC clocks after the start of a normal conversion**, 13.5 for
  the first conversion after ADEN, 2 for auto-triggered conversions (Table 24-1).
  The 25-cycle "first conversion" happens **only when the ADC is switched on (ADEN)**,
  not after a channel change (§24.4). With ADEN left on, it does not break CVD. The
  "discard the first result" advice covers the bandgap and reference switches only
  (§24.4, §24.5.2). Neither applies to the 0 V channel with AVcc reference.
- ADMUX is "continuously updated until a conversion is started", and is locked once
  the conversion starts (§24.5). So writing ADMUX connects the S/H to the new channel at
  once. That is the moment charge sharing begins, and the mux write and ADSC must be back
  to back.
- Full 10-bit resolution needs 50 to 200 kHz; higher clocks are allowed "if a lower
  resolution than 10 bits is needed" (§24.4). The characteristics table lists the clock
  up to 1000 kHz.

**Precedent.** Atmel shipped this as **QTouchADC**: charge shared between "the ADC's
internal sample-and-hold capacitor (Cs) and the sense electrode capacitance (Cx)", in two
phases (Cx precharged, then Cs precharged). "The differential nature of the measurement
provides a level of low frequency noise rejection". "The value of Cx should be close to
that of Cs"; Cxt "should not be greater than ~60pF"; "full charge transfer" must be
ensured at every stage
([Atmel AVR3001](https://ww1.microchip.com/downloads/en/AppNotes/doc8497.pdf), §1, §2,
§2.1). Microchip's PIC version is the same idea
([AN1298](https://ww1.microchip.com/downloads/en/AppNotes/01298A.pdf)). It precharges
the S/H to VDD from a second pin, grounds the sensor, and a touch lowers the reading. It
recommends oversampling 4, 8 or 16 times. The Arduino **ADCTouch** library does the
single-ended form on AVR. It charges the pin through `INPUT_PULLUP`, sets `ADMUX |=
0b11111` and converts to empty the S/H, then sets the pin to `INPUT` and calls
`analogRead` ([source](https://raw.githubusercontent.com/martin2250/ADCTouch/master/src/ADCTouch.cpp)).
Its README reports about 390 counts for the bare board and about 500 with a single wire
([README](https://raw.githubusercontent.com/martin2250/ADCTouch/master/README.md)). That
puts the Nano pin's own capacitance near 9 pF (14 x 390 / 633). This is secondary and
empirical. The difference here: the 1 MOhm pull-up stays on during sampling, which the
model includes.

### 2.1 Reading vs capacitance and prescaler (model, R_pu = 1 MOhm, R_adc = 10 k)

| Cext | ideal | /16 (1.5 us) | **/32 (3 us)** | /64 (6 us) | /128 (12 us) |
|---|---|---|---|---|---|
| 20 pF | 602 | 623 | 640 | 672 | 729 |
| 30 pF | 697 | 710 | 720 | 740 | 776 |
| 40 pF | 758 | 766 | 773 | 786 | 811 |
| 60 pF | 829 | 834 | 838 | 845 | 859 |

With the worst-case R_adc = 100 k, prescaler 16 leaves charge sharing incomplete (549
counts instead of 640 at 20 pF), while /32 is nearly done. Slow clocks let the 1 MOhm
recharge during the window and compress the signal (/128 is about 20 % recharge).
**Prescaler 32 is the right choice** and agrees with the firmware. Estimated baseline
Cext: about 9 pF pin and board, a few pF header and trace, 8 to 15 pF clip lead
(UNVERIFIED, depends on bundling), 4 to 6 pF nail and lemon (a 3.5 cm sphere is about
3.9 pF). Total **about 25 to 40 pF**, above C_S/H. Sensitivity is
1023·Csh/(Cext+Csh)² counts per pF: about 7 at 30 pF and 18 at 14 pF. **Shorter clip
leads that are not bundled with the GND wire raise the delta.**

### 2.2 The touch delta when the device floats

A galvanic touch on the lemon adds Ch in series with Cg, plus any direct body to device
GND coupling (AN2934 Eq. 1-1, with Ct made infinite because the finger is on the
conductor). Counts at /32 (model):

| base Cext | Cg=1 | 3 | 5 | 10 | 20 | 50 pF | charger (Cg≈1 nF) | earthed |
|---|---|---|---|---|---|---|---|---|
| 20 pF | 10 | 28 | 44 | 76 | 122 | 191 | 298 | 307 |
| 30 pF | 6 | 18 | 28 | 50 | 82 | 134 | 222 | 230 |
| 40 pF | 4 | 12 | 19 | 35 | 59 | 99 | 174 | 181 |

What Cg is: AN2934 says "~1 pF in a small battery-powered device". TI's line-vs-battery
slides show the same series limit and recommend a larger local ground and less distance
to earth ([TI, Cap Touch Line vs Battery](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/166/3108.Cap-Touch-Line-vs-Battery-Powered-Application-Considerations.pdf)).
For this build, Cg counts everything AC-tied to GND within microseconds: rails through
the 470 uF caps, the power bank, the amp and speaker. The lemon leads do not count; they
sit behind 1 MOhm. A free-space estimate (sphere of equal surface, 4 to 5 cm) gives
**about 5 pF**, more if the bank lies on the ground. The direct coupling of the player's
arm to the box adds a few pF (UNVERIFIED). So expect **about 5 to 15 pF outdoors on a
table, 6 to 50 counts per sample**, and the user's 10 to 50 pF guess is optimistic unless
the box sits on the ground or near the player. Patent figures of about 5 pF for a device
on a table and about 50 pF on a lap were found in search results but **not read**, so
they are not used.

How others handle no earth: they do not create a return. They accept a smaller delta and
set thresholds for it (AN2934: threshold "often 50% of the maximum touch delta"). They
enlarge local ground (TI), or rely on the hand holding the device (phones), which is a
large direct body-to-GND coupling. This instrument has none of those unless one is added
(§5).

### 2.3 Recovery between samples on the same pin (the critical timing)

Each CVD sample pulls the electrode down by Vcc·Csh/(Cext+Csh) and it recovers through
1 MOhm with tau = 1 MOhm·(Cext+Csh) (model):

| Cext | tau | dip | back within 1 LSB |
|---|---|---|---|
| 30 pF | 44 us | 1.59 V | 255 us |
| 40 pF | 54 us | 1.30 V | 301 us |
| 60 pF (floating touch) | 74 us | 0.95 V | 390 us |
| 190 pF (charger/earthed touch) | 204 us | 0.34 V | 867 us |

If the next sample on the same pin comes before recovery, it starts low and the reading
drops. Because a touch makes tau longer, the drop **grows with touch, the opposite sign
to the capacitive rise**. At 50 us spacing and 30 pF, about 32 % of the 1.59 V dip
remains: roughly 0.5 V, about 100 counts lower on samples 2 to 4. A sample of a
*different* channel does not disturb this node, so round-robin across the seven keys
gives recovery time for free.

## 3. Charge-time method (b)

Release the pin from OUTPUT LOW and count until `digitalRead` is HIGH through 1 MOhm.
VIH is at most 0.6 Vcc and VIL at least 0.3 Vcc, with Schmitt hysteresis of about
0.05 Vcc (datasheet Table 30-1). So the threshold is not specified tightly but is stable
per pin. Model: 21 to 46 us for 30 to 50 pF, so a tight polling loop resolves about
0.3 us. Benefits: a resistive leak to GND **and** extra capacitance both lengthen the
rise, so it fuses DC and capacitive effects with one sign. Costs: impossible on A6; it
needs the digital input buffer on, while the datasheet says analog pins should keep it
off (DIDR0); interrupts must be off during the count; hum shifts the crossing. Use it
only as a cross-check on A0..A5, not as the main method.

## 4. Noise and filtering

- **Spread over the mains period.** Hum is 20 ms (50 Hz). Spread the N samples of one
  reading evenly over 20 ms (or a whole multiple), so the hum averages out instead of
  aliasing. Four samples in 150 us all see the same hum phase.
- **Hum is clipped, so it does not average to zero.** The node cannot rise above Vcc
  plus a diode drop, so hum shows only as dips. In CVD those dips lower the reading, the
  opposite sign to a touch. Use a median (or a trimmed mean) of groups, not a plain mean.
- **Differential CVD** (AVR3001 phase 2: S/H precharged high, electrode low) cancels
  low-frequency noise. Here the electrode cannot be driven low on A6. On A0..A5 it is
  possible (OUTPUT LOW into 1 MOhm is 5 uA), using a pin driven HIGH as the S/H
  precharge source. Optional.
- **Charger common-mode** only enters on touch (AVR3000). Untouched, the charger is
  quiet; touched, the DC path fires anyway.
- **Baseline drift** (the lemon drying, temperature, a moved lead): track slowly, and
  only while no key is touched. Keep separate baselines for DC and CVD.
- **Wetness and lemon conductivity**: juice on the table between lemons couples
  neighbouring keys. The lemon and the skin contact are in series with the body
  capacitance; if that RC is near the 3 us window, part of the delta is lost
  (UNVERIFIED, not measured).
- **Crosstalk**: a hand above one lemon raises its neighbours a little by proximity.
  The existing strongest-key logic should keep deciding.

## 5. Fusion of the two signals

With a grounded or earth-coupled body, DC lowers the node, and CVD shares from that
lower level: V_cvd ≈ V_node·Cext/(Cext+Csh). So **a DC dip pulls the CVD reading down
by the same fraction**, hiding the capacitive rise. Two sound ways to fuse:

1. **OR of two detectors**, each against its own noise-derived margin: DC dip below
   baseline_dc, or CVD rise above baseline_cvd. Each one is valid in its own regime
   (DC: clip, charger, earthed; CVD: floating battery).
2. **Ratio-metric CVD** (preferred): measure the settled DC level D right before the
   CVD sample (hum changes about 1 % of its amplitude in 30 us), then use
   r = V_cvd / D. It depends only on Cext/(Cext+Csh) (and the Thevenin recharge, which
   also aims at D). So the DC dip cancels out of the capacitive channel and both
   channels can be thresholded on their own.

Subtracting the rise from the DC reading (the firmware's current fusion) adds two
signals that do not have the same units or noise. Under a strong DC dip the measured
rise can itself go negative (clamped to 0), which is safe but means the capacitive
channel contributes nothing in exactly the mixed cases.

## Apply here

1. **Accept the diagnosis and record it.** In the V5.x HARDWARE or REVIEW doc, say that
   clipless play on a charger or PC is hum detection through the Y-cap or earth, not a
   DC divider, citing the 5.1 to 6.1 s samples above. No machine change.
2. **Prove the AC claim (10 minutes, firmware probe only).** Sample key 1 alone at 2 kHz
   or more for 200 ms during a held clipless touch, on the charger and then on the power
   bank indoors. A 20 ms periodicity confirms it; a flat dip refutes it.
3. **Fix the CVD timing (contradicts the current firmware, see the hand-off).** Never
   take two CVD samples on the same pin less than about **400 us** apart (60 pF floating
   touch to 1 LSB). Interleave the seven keys round-robin. About 35 us per conversion at
   /32 gives a 7-key round of about 250 us, so add about 150 us idle per round, or
   interleave the DC reads there.
4. **Spread samples over 20 ms.** For example 32 rounds of about 0.6 ms (19 ms) gives 32
   CVD samples per key. Take the median of 4 means of 8, threshold at max(4,
   3 x idle noise) counts. Latency is about 20 to 40 ms, inside the 70 ms note floor.
5. **Keep prescaler 32 and the atomic mux write and ADSC.** Both are confirmed by the
   datasheet timing and the model. Keep ADEN on, so the 25-cycle first conversion never
   recurs. Set DIDR0 for A0..A5 if the charge-time method is not used.
6. **Fuse ratio-metrically or by OR, not by subtraction** (§5).
7. **Raise Cg without rework** (biggest lever outdoors): put the power bank on the
   ground, or clip a foil sheet to **J2 pin 8 (G)** and lay it where the player stands.
   Through shoe soles that is roughly ε0·3·0.05 m²/1 cm ≈ 130 pF of direct body-to-GND
   coupling (estimate). That moves a floating touch from the "Cg=5" column toward the
   "earthed" one.
8. **Shorten and separate the clip leads**; do not bundle them with the GND wire. A
   lower baseline Cext means a bigger delta (20 pF vs 40 pF doubles it).

## Sources actually read

ATmega328P datasheet DS40002061A; Atmel AVR3001 (QTouchADC); Atmel AVR3000 (conducted
immunity); Microchip AN1298; Microchip AN2934 §1.1 (online); Microchip TB3198 CVD pages
(online, general CVD description only); TI SLYT804; TI "Line vs Battery" slides; eeNews
Europe "Noise wars" (secondary); ADCTouch source and README; this repo's probe logs and
firmware.
