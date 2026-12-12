# drip.instr: design notes

Built 2026-12-11/12. A Csound generative percussion instrument, "an organic percussive ecosystem", after the owner's
own design brief (DRIP): a small living acoustic system in three separate parts.
- **Ecosystem**: when events happen (six models).
- **Material**: what each event sounds like (modal synthesis, five anchors).
- **Environment**: where it sounds (pan, width, a small space).

The ecosystem models adapt the owner's **BioMimicry** (Workshop Computer card, `C:\Users\andyu\Documents\WorkshopBio`,
CC BY 4.0, Andy Jenkinson): Rain (leaky integrate-and-fire), Geese (contagion), Frogs (Kuramoto), Meteors
(inhomogeneous Poisson), Cicadas (fatigue), plus the norns-round `14_bounce` geometry.

Instrument `instr/drip.instr` (generated sample block: `tools/drip_samples.py`), tests `tools/drip_sim.py`, guide
`docs/manual/17ik_drip.md`. Stick `027_drip.instr` (Csound user, purple page, Record; Pearls moves to File).

Not the factory V1 "Dripping Water" demo (`instr/demos/drip_water.instr`: `dripwater` on a metro). Nothing of it is
used.

## Decisions
The brief fixed most of the panel. A walk-through on 2026-12-11 settled the conflicts and gaps. Rows marked *(mine)*
were my calls inside that frame.

| # | Decided | Alternatives offered |
|---|---|---|
| 1 | **The BioMimicry drip recordings = reference + exciters.** DRIP_1..8 are embedded in the .instr (never the stick's audio folder, which would change other instruments' File lists); Water is tested against them; agent *i* is struck with DRIP_*i*+1 near the Water end | reference only (nothing shipped); a sixth "creatures" material playing the frog/goose/cicada calls |
| 2 | **The companion display stays patch-agnostic**: standard help + map files only. The brief's live ecosystem view (§13) is not built | an opt-in exception (a state packet to the display, a DRIP page); decide later |
| 3 | **Everything before hardware**: all six ecosystems, five materials, scales, Freeze, Spook, Ears, Pulse routing | Phase 1 first (Rain + Chorus, three materials); Phases 1+2 |
| 4 | **Source short press = EARS** (latch, off at load). The Nebulae's own input gain (alt Speed, which never reaches an instrument) is the sensitivity | sensitivity on an alt knob; no ears |
| 5 | **Freeze = latching event loop**: the last bar (clocked) or ~2 s (free) of events replays through the live synth; release resumes with no burst | momentary loop; state lock (dynamics frozen, no exact repeat) |
| 6 | **Pulse mode on alt Window** (6 zones), so **Blend is the whole space** (dry → room → hall) | fixed "all events"; File held |
| 7 | **Root C4** at the Pitch click, 1 V/oct | C5; C3 |
| 8 | **Record = momentary Spook**: an onset disturbance plus a pressure that keeps going while held or a gate is high | latching (each edge one spook; the LED toggles meaninglessly) |
| 9 | *(mine)* **Csound, ksmps 32 = 1500 Hz k-rate**, BioMimicry's physics rate. The physics runs `round(ksmps·1500/sr)` fixed ticks per k-cycle, so it doesn't depend on ksmps | per-sample UDO (CPU); Pd |
| 10 | *(mine)* **Twelve always-on voices**, struck through global arrays (tanpura's pattern). The same object struck while it rings takes its own voice back (the tails add, physically right); otherwise the quietest voice, with a 2.7 ms choke (bandwidth ramp + fade) only if it is still above −60 dB | event-spawned instances with `turnoff` (6.18 crash risk, 6.09 tie rules, unpredictable CPU) |
| 11 | *(mine)* **`reson` modes (iscl 0)**, input scaled by A·sin(2πf/sr): exact pole radius and angle (measured 0.00 cents and τ 0.1999 for 0.2 s in 6.09 and 6.18), linear re-strikes | `mode` (goes sharp at high frequency); decaying sine banks (can't take a real exciter) |
| 12 | *(mine)* **Persistent identity** dealt at load from the seed, kept across ecosystems: period multiple {½,1,1,2,¾,3/2,1,4}, grid slot, pitch rank (a permutation, so pan neighbours aren't pitch neighbours), home pan (agent index across the field), natural rate ×0.5..2, leak, threshold, base energy, bounce height/restitution/restart, material offset ±0.1, contact and decay factors, drift | re-dealt per ecosystem |
| 13 | *(mine)* **Order** = a shared reference Φ (beats; Speed's tempo or the PLL'd clock × ratio) and, for each agent, its own grid point (offset on sixteenths inside its period). A von Mises bump narrows with Order (κ = 1 + 120·O², the same width in beats for long periods); **déjà vu** above 0.6 (random decisions reuse a per-bar table). Each model uses it its own way (table below) | a crossfade to a sequencer (the brief rules it out) |
| 14 | *(mine)* **Inter-agent coupling (alt Overlap)** is independent of Order: rain splashes, bounce knocks, contagion spread, chorus pull, weather fronts | one control |
| 15 | *(mine)* **Population (Density)** 1..8, centre-out, 0.4 s fades | random order |
| 16 | *(mine)* **Pulse**: 10 ms high, at least 8 ms low (the firmware polls every ~5 ms); requests while high merge; one request in the gap waits up to 20 ms; the counter always runs down, so it can't stick | longer pulses; retrigger-extend |
| 17 | *(mine)* **Rain**: Order thins the random drops and brings the rest of the water on the beat; at full Order each bucket gets 1.9× its threshold per period of its own, and what it can't hold after tipping spills until the bump passes, so it tips at the bump's centre, once a period | size-scaled drops (killed sparse rain); a 1.1× fill (tipped late, off the grid) |
| 18 | *(mine)* **Scales (alt Start)**: pentatonic first (Source + Pitch-click resets alts to 0), octaves + fifths, major, minor, harmonic, just, membrane (prism's), free | prism's eleven on File |

### Order per ecosystem
| Ecosystem | Without Order | What Order does |
|---|---|---|
| Rain | Poisson drops with Pareto sizes (u^−0.8, so one drop can tip a bucket); leak τ 0.34·2^lb s; splash 0.25·c downwind (wind flips every 15–40 s) | thins the drops; the rest arrives as the bump; leak slows (÷(1 − 0.8·O^0.8)) |
| Tap | each tap its own period (detune ±6 %, OU drift τ 8 s σ 4 %) | pulls the period to the agent's grid period (O²), then the phase (0.6·O³): locking comes and goes around noon |
| Bounce | T_{k+1} = T_k·e (e 0.55–0.9), energy ∝ interval; chains end below 8 ms and restart | the first impact moves to the next grid slot (O^1.5); the bounces stay physical |
| Contagion | sparks + excitation × coupling; refractory 167 ms; **fatigue** +0.25 per firing (τ 2.5 s) ends every cascade | hazard × ((1 − O) + O·bump) |
| Chorus | Kuramoto, K = 0.02·40^c on the mean field, noise | the reference as a strongly coupled virtual agent (0.4·O²) on each agent's on/off-beat |
| Weather | global and per-agent densities wander (targets every 3–12 s / 2–8 s), fronts travel (∝ c), fatigue | hazard × bump; from O 0.5 the weather changes only on bar lines |

### Spook per ecosystem (Record)
| Ecosystem | Onset | Held |
|---|---|---|
| Rain | a gust: every bucket +0.5..1 threshold | drops ×5 |
| Tap | phases and periods jolted | periods wobble (3 Hz noise) |
| Bounce | a new object dropped (h 0.9) | another every 0.5–1 s |
| Contagion | everyone excited | sparks ×21 |
| Chorus | phases scattered | phase noise, coupling ×0.3 |
| Weather | storm (density 1) | stays stormy |

### Materials (Window; 6 modes each, log-interpolated between anchors)
| | Water | Wood | Stone | Glass | Metal |
|---|---|---|---|---|---|
| ratios | 1, 1.53, 2.47, 3.9, 5.6, 7.7 | 1, 2.756, 5.404, 8.933, 13.34, 18.64 (free bar) | 1, 1.73, 2.52, 3.11, 4.07, 5.18 | 1, 2.32, 4.08, 6.26, 8.83, 11.79 | 1, 1.0065, 2.43, 2.447, 4.16, 6.37 (beating pairs) |
| mode-0 decay τ (Size noon) | 7 ms | 60 ms | 0.25 s | 1.6 s | 3.5 s |
| relative decays | 1 .45 .3 .2 .15 .1 | 1 .45 .22 .12 .07 .04 | 1 .7 .5 .4 .3 .22 | 1 .8 .65 .5 .4 .3 | 1 1 .75 .75 .5 .35 |
| amplitudes | 1 .1 .06 .035 .02 .012 | 1 .5 .25 .12 .06 .03 | 1 .7 .55 .45 .3 .2 | 1 .8 .6 .45 .35 .25 | 1 .8 .7 .6 .5 .35 |
| contact / noise | 0.9 ms / .12 | 1.5 ms / .15 | 0.12 ms / .30 | 0.08 ms / .05 | 0.10 ms / .08 |
| other | chirp +10 %·(0.4 + 0.6E) over 8 ms; the drip strikes it | — | irregular ±4 % | — | — |

- **Energy:** loudness E^1.4, higher modes E^(0.8m/5), contact time (1.6 − 0.9E), decay (0.85 + 0.3E), chirp.
- **Variation (alt Density):** energy ±15 %, pitch ±(8 + 200·water) cents, pan, mode amplitudes. At 0 every object
  is exactly in tune.
- **Damping (alt Size):** decays × ratio^(−1.5d), amplitudes × ratio^(−0.6d).
- **Water:** the agent's drip is read at f0/f_native through the same chirp. About ⅓ of a strike goes into the modes
  (a matched drip rings a mode ~27×) and the rest goes direct. The contact pulse fades to 30 % at full drip share.

## The drip recordings
`tools/drip_samples.py` processes `AnimalSFX/DRIP_1..8.wav` (48 kHz mono, 66–148 ms):
1. high-pass at 150 Hz (each sits on a 200–300 Hz rumble);
2. onset-align, cut to 50 ms with a 15 ms fade;
3. resample to 24 kHz and RMS-match;
4. lift the set so its loudest peak is 1.

It writes them as eight 1200-value GEN −2 tables between markers in the .instr (about 75 KB). Their dominant
frequencies are 977, 955, 970, 1059, 1422, 1163, 1055 and 3312 Hz.

**Licence:** the recordings are under the **Pixabay Content License** (BioMimicry's samples), not the repo's MIT
licence. They are used here in processed form, as part of an instrument. The .instr header says so.

## Engine notes
- **Instruments:** 1 launcher; 10 controls, clock, reference, Spook, Ears, population; 20 physics (all six models,
  identity at the first k-cycle); 30 dispatcher (finishing, freeze ring and loop, token bucket 150/s, voices, Pulse,
  auto-gain); 40.01–40.12 voices; 50 test harness; 60 ER taps + `reverbsc` + dcblock + tanh.
- **6.09/6.11 rules followed throughout:**
  - array elements read into scalars before arithmetic;
  - no loop inside `if/then` (labels + `kgoto`);
  - the block sample index comes from `tablera` on a 0..31 ramp (exact in both versions);
  - `rnd31` seeded per call site from `gkSeed` (`date` is missing in 6.09).
- **Clock:** expanse's period averaging. A pulse pulls Φ onto its grid: within 0.1 beat, half the error over 20 ms;
  otherwise all of it over 0.3 s. A single tap with no clock re-aligns the beat. When the clock stops, f_ref glides to
  Speed's tempo (τ 2 s) and Order dips to 40 % at 3 s, then re-forms by 6 s.
- **Level:** auto-gain at the strike from the event rate × decay (floor 0.15; tails never pump), plus per-material
  makeup and a tanh output (giOut 0.9).
- **A trap found on the way:** a scalar and an array with the same name (`gkDv`) gave a parse error ("Unable to find
  opcode entry for '='") pointing at an unrelated line.

## Tests (2026-12-12)
`wsl -u andy -- python3 /mnt/c/Users/andyu/Documents/NebulaePD/tools/drip_sim.py` (renders in `~/drip_sim`, the
native disk: /mnt/c made each render several times slower) and `python tools/drip_sim.py m609`.

**70/70 in 6.18 + the 6.09 check.** Key measurements (seed 7):

| Scenario | Result |
|---|---|
| sparse | Rain at Speed 0.15: 0.35 events/s, 90 % of gaps > 150 ms, every drip audible; Speed 0: 0.25/s |
| dense | 70 events/s flat out (8 agents, Metal, long decay): peak 0.81, RMS steady within 1.7 dB |
| independence / identity | Order 0, no coupling: 50 ms spike-train correlation 0.02–0.035 for every model; each agent one pitch, its own place (pan corr 1.00) and rate (0.33–1.85/s) |
| contagion | coupled: 48 cascades, mean 6.6 events, the longest 2.0 s (all end); uncoupled: mean cluster 1.6 |
| chorus | Kuramoto R 0.27 / 0.33 / 0.71 / 0.94 at coupling 0 / .3 / .6 / .9 |
| order (PLV to the reference at Order 0 / .25 / .5 / .75 / 1) | Rain .13 .02 .35 .87 1.00; Tap .07 .08 .27 .88 .92; Contagion .21 .21 .47 .80 .97; Chorus .14 .08 .43 .85 .98; Weather .13 .29 .45 .61 .98. At 1, Rain, Tap and Chorus repeat 100 % every 12 beats |
| clock | locked while it runs (PLV .89); when it stops, no burst and the tempo is back at Speed's by 12 s; Speed's ratios exact; ±2 ms jitter → ±0.1 %; two taps → the tempo |
| bounce | energies fall 100 %, interval ratio steady (sd 0.008); chains end and restart; at Order 1 first impacts on the grid (PLV 1.00), bounces 4+ physical (0.03) |
| materials | modes within 1.0–3.6 % of the table (jitter included); −30 dB at 0.03 / 0.26 / 1.1 / 6.6 / > 12 s (water → metal); metal beats 6 dB; the morph moves smoothly (largest step 0.12 of 0.64 octaves) |
| water vs DRIP_1-3 | peak 955–1055 Hz, chirp +3–10 %, −20 dB in 27–50 ms (recordings 31–38), spectrum 11 dB from the recordings (wood 27 dB) |
| pitch | mode 0 within 0.1 cent from Pitch 0.4 to 1.0; alt Pitch 0.5 = +50.07 cents; pentatonic steps exact |
| freeze | the loop repeats exactly (5 passes), no live events, no clicks, no burst after; clocked = one bar (49/49 events back 2.0 s later) |
| spook | every model reacts at once, keeps going while held, recovers (Chorus R 0.95 → 0.06 → 0.96) |
| ears | Rain 6.8 → 18.8/s under input, Chorus 13.2 → 5.3/s; Source off: no change; clicks draw events (50 % vs 24 % chance) |
| pulse | highs exactly 10.0 ms, lows ≥ 8 ms under 1000 events; all six modes deliver only their stream |
| level | the six ecosystems within 6.6 dB at the defaults |
| sweep / CPU | 60 s of extremes: bounded, no NaN, gate never over 10 ms. CPU vs the factory looper: 0.7–0.9x at the defaults, 1.2–1.4x worst (it varies between runs with the PC's load) |
| 6.09.1 | compiles, plays, mode 0 at C6 −0.01 cent, the Freeze loop repeats (corr 0.993), no NaN |


## Hardware questions
- CPU on the Pi at the worst case (dense, Metal, long Size, hall), against the factory looper.
- Does the middle of Order feel like rhythms forming, not sloppy quantisation? (Rain ~0.5–0.75 and Tap ~0.5 are the
  places to listen.)
- Clock follow and loss; the Speed ratios with a clock.
- Freeze: a groove captured and held; letting go.
- Pulse into another module in each mode.
- Ears with the input gain: how much gain is needed.
