# V5.5 — filtered 5 V supply + amplified speaker (2026) — newest board

The V5 board plays exactly as before — this version exists because of how it was
**powered**. Fed raw USB from a PC or a wall wart, flipping a light switch
anywhere in the house made the piano play by itself, and on a socket shared with
many other devices it went haywire. That is not a software bug: the V5 keyboard's
touch margin is **3–4 ADC counts ≈ 15–20 mV** ([why](../v5-led-bar/HARDWARE.md)),
so any conducted transient bigger than that *is indistinguishable from a key
press*. V5.5 puts a **transient clamp + LC pi filter** between the 5 V source and
the board, so what reaches the rail — which is also the ADC's reference — is
clean.

**Hardware delta vs [V5](../v5-led-bar/):**

- **on** the board: a **power-entry filter** feeding the +5 V rail —
  **P6KE6.8A** TVS across the input, **1N5817** Schottky in series, then a
  **CLC pi filter**: 470 µF ‖ 100 nF → **100 µH** power choke → 470 µF ‖ 100 nF
  (fc ≈ 700 Hz, 2nd order);
- also on the board: an **amplified speaker** on the D13 sound line — a
  10 kΩ / 1 kΩ divider (≈ ÷11) → 1 µF DC block → **LM386** module → **4 Ω 3 W**
  speaker, with the on-board piezo left in parallel on D13. The amp is fed from
  the **unfiltered** 5 V (tapped before the TVS): its audio-rate current must not
  cross the filter, which is also AVcc, the ADC reference the 3–4-count touch
  margin rides on. That is why the `+5 V` rail in the diagram stops short of the
  amp block;
- the keyboard, LED bar and SENS ± buttons are byte-for-byte V5. **The firmware
  was too, until 2026-09-09**, when V5.5 gained FREE PLAY and the MODE WHEEL
  (below). V5 itself is unchanged and still builds — the two have simply
  diverged, which is what separate version directories are for;
- powering rule that comes with it: feed the filter from a **USB wall charger or
  bench supply**, not from a PC loaded with other devices, and don't power the
  board over its mini-USB in normal play (that connector bypasses the filter —
  it stays for flashing only; the Schottky keeps it from back-feeding the filter).

<div align="center">
<img src="images/wiring-v5.5.png" alt="V5.5 wiring diagram" width="92%"/>
</div>

## Why a light switch played the piano

Three coupling paths deliver a mains transient to the keyboard, in order of
strength when powered from a shared/noisy source:

1. **Conducted** — the spike rides the 5 V supply straight onto the rail. The
   rail tops the seven 220 Ω pull-ups *and* is AVcc, the ADC reference. The DC
   levels are ratiometric (a slow sag cancels out of the comparison), but a fast
   edge is not: the pin node and the reference don't move together, and a
   >20 mV difference for a few milliseconds is a phantom note. **This is the
   path V5.5 kills.**
2. **Common-mode** — house wiring ↔ supply ↔ board ground bounce. A series
   filter can't touch this one alone; the note on the diagram says it: loop the
   input lead **3–4 turns through a clip-on ferrite**.
3. **Radiated** — into the lemon wires and the player's body itself. Much
   weaker, but if ghosting persists, [HARDWARE.md](HARDWARE.md#still-ghosting)
   documents the next step (10 nF per key pin).

## How it plays

The game is [V5's](../v5-led-bar/README.md#how-it-plays), unchanged —
auto-calibration on boot with the bar as progress meter, noodling until the
first scored note, ten LEDs to a win, auto-advance through the four levels,
ending loop after level 4, SENS ± buttons and the smart-adjust gesture. The
filter is invisible to it; what changes is that calibration's measured noise
stays honest on a noisy mains, so the auto-margin stays tight instead of
widening to swallow the hum.

**Playing it, rather than reading about it: [the printed instruction sheet](../../docs/USER-GUIDE.md)**
([en español](../../docs/GUIA-DE-USO.es.md)).

### Playing on a battery, with no clip (2026-12-09)

**The problem.** Sergio plays with no ground clip, one finger on the lemon. On a
mains charger that always worked. On a battery it worked in some rooms and
never outdoors.

**Why.** Until 2026-12-09 every key was read as a DC voltage divider: the 1 MΩ
pull-up against the player's body. A divider only moves if the body has a way
back to the circuit's GND, and with no clip that way is **earth**. A mains
charger ties the circuit to the house wiring (through its Y-capacitor) and the
floor ties the player to it. On a battery the circuit floats, and the only path
is capacitive, which carries no DC. Indoors the walls still put 50 Hz hum on
the player, which shakes the node and sometimes fires a note. Outdoors there is
neither hum nor earth, and nothing moves. The research also showed that the old
clipless "dips" were hum all along: in the 2026-09-13 log a held finger jumps
back to 1023 mid-touch.

**The fix: a second sense, capacitance.** No new part and no soldering, on the
same 1 MΩ pull-ups. `readKey()` now also measures each key's capacitance with
the ADC alone (charge sharing, also called CVD):

1. convert the ADC's internal 0 V channel, which empties the sample-and-hold
   cap (~14 pF);
2. switch the mux to the key, held at 5 V by its pull-up, and convert at once.
   The key's charge is shared with the empty cap, so **more capacitance
   (lemon + finger + body) reads higher**. Capacitance is measured against the
   circuit itself, so it needs no earth.

It works on A6 (key 7), which has no digital buffer, so a charge-time method
could not. How it is sampled, and why:

| choice | value | why |
|---|---|---|
| ADC clock for these conversions | 500 kHz (prescaler 32) | 3 µs sampling window: the share completes, the 1 MΩ barely refills the node |
| mux write + start of conversion | atomic (`cli()`) | an interrupt in between lets the node refill for ~5 µs: a fake touch about once a second |
| order | one share per key per round, round-robin | a share pulls the node ~1.6 V down and it needs ~400 µs to recover; two shares on one pin close together read low by an amount that grows with the touch |
| rounds | ≥ 1.25 ms apart, then 350 µs settle | the next DC read finds every node home again |
| per-key reading | **median** of the last 16 shares (one 20 ms mains period) | hum clips at the rail, so it only pulls shares down; a median ignores a minority of dips |
| combining | noise-scaled capacitive rise subtracted from the DC reading, clamped ≥ 0 | everything downstream (margin, SENS ±, smart adjust, chords, stuck-key recovery) keeps its units; with a clip the share can fall, and a fall never cancels a DC touch |
| capacitive baseline | follows drift (kept ×16), refuses a big upward jump, always follows a fall | never learns a touch from the lag after a release; never left stuck high |

**Status.** Flashed 2026-12-09 at 17:52 (boot log: capacitive baselines
762-804, idle noise 1-4 on all seven keys). Then played on the battery: *"Parece
que funciona"* ("it seems to work", Sergio). Where he played and the size of
the outdoor signal were not recorded.

**If it is ever weak outdoors**, try these in order. None needs rework:

1. press **+** a few times (more sensitive);
2. put the power bank / battery **on the ground**: more capacitance from the
   circuit to its surroundings = a bigger touch signal;
3. keep the lemon leads short and away from the GND wire;
4. a sheet of foil on J2 pin 8 (`G`) **under the player's feet**. Not in the
   hand: the player never holds a clip.

To measure instead of guess, flash `firmware/probe/`. Its `cap:` column and its
`CAP UP: rise/noise` line every 10 s show the capacitive signal per key. The
game needs a rise of about 4× the idle noise.

**Never lower the pull-ups back towards 220 Ω.** At 220 Ω the node refills before
the sample is held, and the capacitive sense goes blind.

Full record: [CHANGELOG](../../CHANGELOG.md) (three entries on 2026-12-09) and
the cited research with its model,
[docs/research/clipless-battery-touch.md](../../docs/research/clipless-battery-touch.md).

### FREE PLAY, and the MODE WHEEL (2026-09-09, reshaped 2026-09-13)

Two additions, on the two buttons that were already there. No hardware changed.

> **What changed on 2026-09-13, after the first real session on the v0.7.1
> board.** Free play came off the wheel and onto its own button; neither button
> ramps the sensitivity any more; the LED bar counts sensitivity instead of
> margin; a lemon held down sounds once instead of machine-gunning; and the
> locked-key rattle is gone — a repeated lemon sounds its note and is marked by
> a backwards LED sweep instead. Each is Sergio's own report from playing it,
> and each has a named test.

### A repeated lemon, in the GAME (2026-09-13)

Pressing the same lemon twice in a row is **not a mistake**. It is just not a
move: the game is already waiting for a *different* lemon. Until 2026-09-13 the
piano said that by going silent and then playing `sfxKeyStuck`, a low rattle —
and a rattle reads as "you got it wrong". Sergio asked for both halves to go.

Now the repeat **sounds its note at full voice** (a piano before it is a game),
scores nothing, costs nothing, and is marked in **light**.

**That light changed on 2026-09-15.** From 09-13 until then it was one LED
running right to left — a flick of motion. Motion is now what free play's wave
uses, on the same ten LEDs, and two moving cues on one bar is one too many. So
Sergio asked for this one to stand still: *"se encienden todos los LEDs a la vez
y cuando la suelta se apagan"*. **The whole bar lights, for exactly as long as
the lemon is held, and goes back to the score when you let go.** Which is a
better shape anyway:

- ten lit LEDs is the one thing this bar does that is **not a count** — a score
  of ten is a win, and a win never leaves you still holding the lemon;
- it lasts **as long as the finger does**, so it reads as "this is about what
  you are doing right now", not as an event that happened;
- it **ends on the identical bar it started from**, which is the actual message.
  A wrong note, by contrast, blanks the bar and *leaves* it blank.

The animation is pinned by a test, not just its end state: the fake board records
a frame per change to the bar (`ledFrames`), so `piano_sim_test` asserts the
shape of the motion in between — a cue that starts and ends on the same picture
is invisible to anything that only reads the final pin states.

**FREE PLAY** is the piano with the game taken out. The seven lemons become
**do re mi fa sol la si** — C5 D5 E5 F5 G5 A5 B5, one octave of plain white
keys — and that is all they are: no secret code, no wrong note, no penalty, and
crucially **the same lemon may be played over and over**. That last point is the
whole feature. The game does not SCORE a repeated key, and that rule is exactly
backwards for an instrument, so free play does not have it at all — here a
repeat is simply another note, with no bar animation and nothing to ignore.

**Over and over means one note per touch, not one per flicker** (2026-09-13).
Resting a finger on a lemon is a single note that lasts as long as the finger
does. The contact underneath is not a switch — through the 1 MΩ pull-ups it
breaks for a few milliseconds at a time without the finger moving — so a release
is only believed after `RELEASE_CONFIRM_MS` (90 ms) of silence. Let go properly
and touch again and it sounds again; four deliberate taps are still four notes.

**Every note breaks a wave** (2026-09-15). Touching a lemon sends a wavefront
out from that lemon's own place on the bar: key 1 runs 1 → 7, key 7 runs 7 → 1,
and key 4 opens in **both directions at once** — *"como un efecto ola hacia
ambos lados"*. One shape, seven readings of it: the end keys only have one side
to travel down, which is why they read as a run across the whole bar, and no key
is special-cased. It is the motion that used to mark a repeated lemon in the
game, moved to where an instrument can use it.

**And the wave is the whole display.** For an hour it was followed by a pitch
meter — key 1 holding one LED lit, key 7 holding all ten — and the two read as
one confused thing: a wave that runs, then a block of light that stays.
*"Están solapados."* The static half is gone, so in free play the bar **only
ever moves**: dark, a wave, dark again. It also means the chord's two lone LEDs
are the one standing shape left in the mode, which is exactly the shape worth
keeping still (2026-09-15). It used to show its two ends lit, as a badge for the mode
— but that badge never went away: it sat inside every pitch reading, looking
like part of it. Now every LED that is lit was lit by a finger, and the mode
announces itself **once, as an animation**: on the way in, two lights walk in
from the ends of the bar, meet in the middle, open back out until all ten are
lit, and then empty to nothing — after which do-re-mi-fa-sol-la-si plays and the
bar is left dark for the player.

**TWO LEMONS AT ONCE SOUND AS TWO NOTES** (2026-09-15) — free play only. Hold a
second lemon with the first and both notes sound. There is one buzzer and
`tone()` makes exactly one square wave, so the two voices take turns every
`CHORD_SWAP_MS` (10 ms): fast enough that the ear stops hearing an alternation
and starts hearing an interval — the same arpeggio trick every mono sound chip
has used for chords since 1983. The **bar shows two lone LEDs**, one at each
note's place, which is a shape one finger cannot draw. Let either lemon go and
what is left is simply the note that is left.

The hard part is not the sound, it is **deciding that there really are two
fingers**: the channels are coupled, so one finger already drags its neighbours
part of the way down, and a single note that warbles like two would ruin every
note anyone plays. So the second lemon has to pass three gates — it must be a
touch at all, its dip must be at least 70 % of the one the first finger is
making, and it must be the *only* key that does both (three lemons' worth of
signal is a hand laid across the fruit, not a chord) — and then hold still for
24 ms.

**Gate 1 was stricter for half a day and that was wrong.** It asked the second
finger to dip *deeper* than a lone touch has to, and Sergio played it and
reported the chord barely came — *"puede ser que sea una limitación de
hardware"*. It is a fact about the return path rather than a limitation: every
lemon's current goes home through **one shared element**, the player's body and
the GND clip in their other hand. Two fingers are pulling that same node up
together, so each of them sits **shallower** than a single touch would. Asking
the second one to dip deeper was asking for the one thing two fingers cannot do.
The ratio gate is untouched by any of that — both dips shrink together, so their
ratio does not move — which is exactly why it is the gate that does the work.
The free-play log prints both dips every time a chord opens, so the real ratio
on real fruit can be read off a serial monitor rather than guessed at twice.
The game is deliberately untouched: it recognises a guess by comparing one
frequency against the secret sequence, so a chord there is not a richer guess,
it is an unanswerable question.

Free play is **not a level**. Winning never advances into it.

**The way in and out is to hold + for 3 s** (2026-09-13). It is a switch, not a
menu entry: the first hold swaps the game for the instrument, the next one puts
the game back — **restarting the level it interrupted**, which for anyone who
never touched the wheel is level 1. The arming meter and the rising chirp are
the same as −'s, so the two holds feel like one gesture with two destinations.

**The MODE WHEEL** is how you choose — the game-select switch that V5 removed,
brought back as a gesture:

| | |
|---|---|
| **Open** | hold **−** for 3 s (from free play it opens on the level free play interrupted). From 1 s the bar becomes a charge meter and a chirp climbs with it, so the gesture is never a mystery; let go early and a bump says "cancelled" |
| **Turn** | tap **+** / **−**. Four items — level 1, 2, 3, 4 — and it **wraps** both ways. Free play is **not** on it: it is a hold on **+** |
| **Preview** | each stop plays the opening of its own theme and shows itself on the bar: **level n = n LEDs, blinking**. Blinking is a question, steady is a score |
| **Accept** | **both buttons at once**, in any order, any overlap |
| **Leave** | hold either button 3 s, or wait 20 s. Nothing changes — the game keeps its level and its progress bar |

A preview is cut off the instant the wheel turns again, so browsing runs at the
speed of the hand, not of the tunes.

### "Play me that tune again" — ONE lemon, five times (2026-09-15)

The theme **is** the clue: the ten-note code is hidden in the tune the level
opens with, so a player who half-remembers it had to reset the board or win the
level to hear it again.

**This gesture moved once, and why is the interesting part.** It shipped as
*hold the two END lemons together for two seconds* — a good gesture built on the
one thing this keyboard cannot do. Sergio, after playing it: *"creo que es
físicamente imposible detectar correctamente la pulsación de varias teclas a la
vez. Por lo cual vamos a cambiar el paradigma."* He is right, and the reason is
the same shared return path that makes the chord hard: two fingers are in each
other's way, so each dips shallower than one.

So it is built out of the one input this piano has read perfectly since 2019:
**one lemon, pressed and released.** Press the same lemon **five times in a row**
and the level plays its theme again. **The note you just played is press one** —
so in practice it is four more taps on the lemon under your finger.

- **Nothing simultaneous, nothing to disambiguate.** No thresholds beyond the
  ones that already work.
- **It changes nothing about the game.** Presses two to five are repeats, which
  already score nothing and cost nothing; the first is an ordinary press,
  because the player chose to touch a lemon. Afterwards the progress bar comes
  back exactly as it was — *"el juego continúa por donde estaba"*.
- **There is an obvious free move**: drum the lemon the game has *just
  accepted*. Then every one of the five is a repeat and the hint costs nothing
  at all.
- **The keys are dead while it plays**, because `playLevelIntro()` is blocking,
  and the lemon still under the finger has to be let go before it counts as
  anything again.
- **A pause resets it.** More than `THEME_REPEAT_GAP_MS` (1.5 s) between two
  presses and the count starts over, so drumming is a decision rather than an
  accident, and a lemon poked twice a minute apart never adds up to a request.

**Game only, and that is not an omission.** Free play exists precisely so the
same lemon can be played over and over — it is the mode's whole point and the
one rule the game has that an instrument must not — so counting repeats there
would take the mode away to give it a hint it has no use for.

**And the widest chord is back.** With the gesture off the two end lemons,
lemon 1 + lemon 7 is once again available as a chord in free play.

### The overlaps, and why they do not collide

Four gestures now share two buttons, which is where this sort of thing normally
goes wrong. The four collisions and their resolutions are documented at the top
of [`firmware/include/ui_gestures.h`](firmware/include/ui_gestures.h) and each
one is a named test case. The whole map, at the keyboard:

| gesture | while playing | in the wheel |
|---|---|---|
| **tap +** | one step **more** sensitive — one LED **on** | next level, wraps |
| **tap −** | one step **less** sensitive — one LED **off** | previous level, wraps |
| **hold + 3 s** | **free play ⇄ the level** | (3 s leaves the wheel) |
| **hold − 3 s** | **the level wheel** | (3 s leaves the wheel) |
| **both, 1 s** | smart adjust: learn the margin from a real touch | accept, at any overlap |

…and one gesture that is not on the buttons at all: **the same lemon five times
in a row replays the level's theme** (game only). It shares nothing with the
list above — different limb of the instrument entirely — which is exactly why it
was moved onto the keyboard after the two-lemon version proved undetectable.

The two worth knowing:

- **A tap is a step. A hold is a mode.** Holding a button no longer ramps the
  knob — it used to fire a step every 120 ms, which meant every mode change also
  re-tuned the keyboard by thirty counts. The nudge still fires on press, because
  a knob that waits for the release feels broken, so the gesture that fires
  **puts that one step back**: reaching for a mode must not leave the keyboard
  somewhere else.
- **Both buttons for 1 s is smart adjust; one button alone for 3 s is a mode.**
  They live in different states and cannot be reached from each other by
  accident: press the other button while one is charging and the charge cancels
  and hands over to smart adjust, out loud.

**The bar counts sensitivity, not margin.** More LEDs lit = more sensitive = a
smaller margin, so **+ adds light and − takes it away**. It was the other way
round until 2026-09-13, and it read as a lie: a button labelled "more" that puts
lights out is a button that says "less" from across the room.

## Build, test & flash

```bash
cd firmware
pio run -e nanoatmega328        # old-bootloader Nano clones
pio run -e nanoatmega328new     # 2018+ bootloader
pio run -e nanoatmega328-debug  # + raw ADC logging per accepted press
pio run -e emulation            # Velxio build
pio run -e emulation-freeplay   # Velxio build that boots into free play
test/run.sh                     # the host tests — run these before committing
```

`test/run.sh` is the deterministic check for everything above, and it needs
neither hardware nor the emulator: plain `g++`, two binaries, exit 0.
`ui_gestures_test` drives the button state machine through every overlapping
timeline; `piano_sim_test` compiles **the real `src/main.cpp`** against a fake
board (`test/arduino/Arduino.h`) and plays the piano — note mapping, free-play
repeats, the wheel, winning, cancelling. It is the only regression test that
reaches the wheel at all: the browser emulation has no pins left for the two
buttons.

Flash over the mini-USB as always. While *playing*, though, don't leave the PC
attached: its ground noise re-enters through the USB common ground and sidesteps
the whole filter.

## Verification status

| Check | Status |
|---|---|
| Diagram renders, 0 DRC violations | ✅ `python3 tools/wiring_diagrams.py v5.5` — 64 nets, 0 hard violations (2026-09-06) |
| Firmware builds (all five envs) | ✅ `pio run` per env, 2026-09-15 — 562 B RAM (27.4 %), 17 806 B flash (58.0 %) |
| Host tests: gestures + whole firmware | ✅ `firmware/test/run.sh`, 2026-09-15 — **107 + 162 checks, 0 failed**. Mutation-checked: breaking the free-play scale, dropping the margin restore, or moving the arming line each turns it red |
| Flashed to the board | ✅ 2026-09-15, `/dev/ttyUSB0` env `nanoatmega328` — 17 806 bytes written **and verified** by avrdude; boots, calibrates seven baselines, announces `Level 1` |
| Every level's lemons are in its own key | ✅ `test_every_level_plays_in_its_own_key` — every one of the 28 key notes must be a note that level's own theme plays, and the four codes must still resolve to the numbers the booklet prints |
| Emulation, the game | ✅ V5's circuit and specs, verified there ([emulation/README.md](emulation/README.md)); the filter itself is analog supply hardware and **not emulatable** |
| Emulation, free play (`emulation/piano-mode.yaml`) | ⬜ **written, not yet run** — the Velxio harness is not installed on the machine this was written on. Compile-checked (`pio run -e emulation-freeplay`) and the spec parses, but no `--mode verify` has passed on it |
| The mode wheel in the browser | ⛔ **impossible on purpose** — ten LEDs + buzzer + key 7 use every digital line, so the two buttons have no pins. Covered by the host tests instead |
| Free play / the wheel on real hardware | 🔄 **in progress** — played on 2026-09-15 and four rounds of his reports acted on (the idle badge, the repeat cue, the wave, the level tunings, and the theme-reminder gesture moving off two simultaneous lemons). Still open: whether the chord comes reliably now that gate 1 is fixed, and whether 14 ms/frame makes the wave feel syrupy |
| Firmware builds (capacitive sense) | ✅ 2026-12-09, all five envs: 831 B static RAM, 19 380 B flash; the probe 7 052 B |
| Host tests (capacitive sense) | ✅ 2026-12-09: **107 + 196 checks, 0 failed**: battery outdoors, hum indoors, charger, clip, drift, a sudden fall. Mutation-checked: removing the capacitive term, the clamp, the median, the ×16 baseline, or making the tracking band symmetric each turns it red |
| Capacitive sense on the board | ✅ 2026-12-09 17:52, flashed and verified (19 380 B). Boot log: capacitive baselines 762-804, idle noise 1-4, all seven keys |
| Played on a battery, no clip | ✅ 2026-12-09, Sergio: *"Parece que funciona"*. ⬜ The outdoor signal size is not measured; `firmware/probe/` measures it |
| Filter measured on the real board | ⬜ pending — build it and re-run the [V5 bench sampler](../v5-led-bar/HARDWARE.md#why-the-keyboard-is-pulled-up-again-measured-2026-07-27--28) during a switch-flipping session |
