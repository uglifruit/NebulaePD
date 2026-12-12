# drip: an organic percussive ecosystem

A Csound generative percussion instrument. Eight small objects live together, each with its own size, place, pace
and temper. An **ecosystem** decides when they sound: rain filling buckets, leaking taps, bouncing stones, a
contagious flock, a chorus of frogs, passing weather. A **material** decides what they sound like: water, wood,
stone, glass or metal, made from resonant modes struck by contact pulses, noise and real recorded drips. **Order**
draws the whole ecosystem towards a rhythm, from independent and irregular, through rhythms that form and dissolve,
to a repeating pattern locked to a clock. You set the conditions; the rhythm grows on its own.

**Inspired by:** BioMimicry, the owner's Workshop Computer card (its ecosystem models are adapted here). Our own
design.

**Bank:** Csound user (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = RATE  pace + tempo
 start                  size               (a clock: its ratios)
                                 start   = SPREAD  pitches apart
 density    [ pitch ]  overlap   size    = DECAY  how long it rings
                                 density = POPULATION  1 .. 8
       blend     window          overlap = ORDER  free -> locked
                                 window  = MATERIAL  water -> metal
                                 blend   = SPACE  dry -> hall
                                 pitch   = ROOT  C4 at the click

 [record]  [file]    [source]  [reset]   [freeze]
  SPOOK     ECOSYSTEM EARS      CLOCK     LOOP
  (held)    (6)       (on/off)  (or tap)  (on/off)
```

## Controls
| Control | Does |
|---|---|
| **Pitch** + 1 V/oct | The root: C4 at the click. Every object is tuned from it |
| **Speed** | The pace of the ecosystem, and the tempo of its rhythmic reference (100 BPM at noon, 12.5 to 800 across the knob). With a clock on Reset it picks a ratio of the clock instead: ÷8, ÷6, ÷4, ÷3, ÷2, ×2/3, ×3/4, **×1 at noon**, ×4/3, ×3/2, ×2, ×3, ×4, ×6, ×8 (the right-hand click = ×3/2, the left = ×2/3) |
| **Start** | Spread: how far apart the objects are tuned, up the scale chosen with alt Start. Fully left = all on the root; right = across three octaves |
| **Size** | How long things ring (about ×0.2 to ×6 of the material's own decay) |
| **Density** | Population: 1 to 8 objects, joining from the centre of the stereo field outwards, fading in and out |
| **Overlap** | **Order**. Left: each object goes its own way, irregularly. Towards noon: coincidences, then rhythms that emerge and dissolve. Towards the right: strong rhythm with a little life left. Fully right: a repeating, clock-related pattern (not everyone on the beat: each object has its own place in the bar) |
| **Window** | Material: water, wood, stone, glass, metal, morphing between them. It changes the resonances themselves (how many, where, how long, how hard the strike), not a tone control |
| **Blend** | The space: dry on the left, a room around noon, a hall on the right |

| Button / jack | Does | LED |
|---|---|---|
| **File** | Next ecosystem (the six below). Hold 1 s = back to Rain | — |
| **Reset** (button or gate) | A clock: the rhythmic reference follows it (Speed picks the ratio). Two taps set a tempo; a single tap puts the beat where you tapped. When the clock stops, the tempo glides back to Speed's and the rhythm loosens, then re-forms | flashes |
| **Freeze** (button or gate) | Loop: the last bar of events (with a clock: one bar of the clock; free: about two seconds) repeats through the live synth, so Material, Size, Pitch and Space still play it. Press again and the ecosystem carries on from where it was, with no rush of catching up | on = looping |
| **Record** (button or gate) | Spook: a disturbance, different for each ecosystem (below). Keep holding it (or a long gate) and it keeps going; let go and the ecosystem recovers on its own. While looping, a spook re-rolls part of the loop | on while held |
| **Source** | Ears on/off: the input stirs or hushes the ecosystem. Off at load. The Nebulae's input gain (alt Speed) is the sensitivity | on = ears |
| **Pulse** out | A 10 ms gate per event (alt Window picks which), never held high however busy it gets | — |

## Ecosystems (File)
| # | Ecosystem | When things sound | Order draws it | Spook |
|---|---|---|---|---|
| 1 | **Rain** | Buckets fill with drops of random sizes and leak; full ones tip, and a splash runs on to the next bucket downwind | the inflow comes on the beat | a gust: every bucket fills (held: it keeps pouring) |
| 2 | **Tap** | Leaking taps, each with its own slowly drifting period, falling in and out of step | frequencies first, then phases | the periods wobble |
| 3 | **Bounce** | Dropped objects bounce sooner and softer each time, then rest and are dropped again | only the first impact lands on the grid; the bounces stay physical | a new object falls (held: another every half second or so) |
| 4 | **Contagion** | Now and then one sounds, and that makes its neighbours more likely to; tiredness ends each cascade | sparks become likelier near the beats | a cascade |
| 5 | **Chorus** | Oscillators (frogs) that pull each other into step; alt Overlap sets how strongly | the reference acts as one more, very strong voice | everyone scatters |
| 6 | **Weather** | A slowly wandering density: quiet spells, gathering showers, storms that pass across the field | at mid Order and up, the weather changes on bar lines; events lean to the beats | a storm (held: it stays stormy) |

## Materials (Window)
| Window | Material | Sound |
|---|---|---|
| left | **Water** | Short rounded plinks with a small upward chirp, struck by the owner's recorded drips |
| 1/4 | **Wood** | Dry and short, the high resonances damped fast (a free bar's spacing) |
| 1/2 | **Stone / ceramic** | Hard attack, hollow, slightly irregular resonances |
| 3/4 | **Glass** | Bright, delicate, long inharmonic ringing |
| right | **Metal** | Near-unison pairs that beat, long decay |

## Pulse modes (alt Window)
| alt Window | The jack fires on |
|---|---|
| first sixth (default) | every event |
| 2nd | the first object (the one in the centre, always present) |
| 3rd | loud impacts only |
| 4th | coincidences: two different objects within 12 ms |
| 5th | thinned: at most one per sixteenth of the reference |
| last | the reference beat itself (Speed's tempo, or the clock × ratio) |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Scale for the spread, eight zones: pentatonic, octaves + fifths, major, minor, harmonic series, just intonation, membrane (a drum's own modes), free (unquantised) | pentatonic |
| alt **Size** | Damping: the high resonances shorter and quieter, like a hand on the object | off |
| alt **Density** | Variation from strike to strike (loudness, a little pitch, place). Zero = every object exactly in tune | a little |
| alt **Overlap** | Coupling between the objects (splashes, knocks, contagion, the chorus's pull), separate from Order | about a third |
| alt **Window** | Pulse mode (table above) | every event |
| alt **Blend** | Stereo width (never mono) | wide |
| alt **Pitch** | Fine tune, up to +1 semitone | in tune |

## Quick start
1. Load `drip`. Rain falls on water: drips here and there.
2. Turn **Density** up for more buckets, **Speed** for heavier rain.
3. Sweep **Window** through wood, stone, glass and metal; **Size** lets them ring.
4. Turn **Overlap** slowly to the right: the drips start to fall together, rhythms appear, and at the far right a
   pattern repeats. Turn it back and it dissolves.
5. Press **File** for the other ecosystems: Tap and Chorus find rhythms of their own; Bounce, Contagion and Weather
   come and go.
6. Patch a clock into **Reset** and the rhythm follows it; **Speed** then picks a ratio (try the clicks).
7. Like what you hear? Press **Freeze** to loop it, play with Material and Size, press again to let it go.
8. Hold **Record** to stir things up. Press **Source** to let the input stir them too.

## Some settings
| Scene | Ecosystem | Speed | Density | Overlap | Window | Size | alt Start |
|---|---|---|---|---|---|---|---|
| A few drips in a cave | Rain | 10 o'clock | 9 o'clock | left | left | noon | — |
| Downpour on a tin roof | Rain | 4 o'clock | right | left | right | 9 o'clock | free |
| Wind chimes | Weather | noon | right | left | 3 o'clock | 3 o'clock | pentatonic |
| Marimba groove | Tap | noon | 2 o'clock | 3 o'clock | 9 o'clock | noon | minor |
| Frog pond | Chorus | 1 o'clock | right | noon | 10 o'clock | 9 o'clock | free, alt Overlap 2 o'clock |
| Gamelan in the rain | Contagion | noon | right | 1 o'clock | 4 o'clock | 2 o'clock | membrane |

## Notes
- The eight objects keep their character across ecosystems: the same object sounds from the same place with the
  same tuning and size, whatever the ecosystem asks of it.
- The Water material uses short, filtered extracts of the drip recordings from BioMimicry (Pixabay Content
  License) as part of its excitation; everything else is synthesised.
- Not the factory "Dripping Water" instrument (a V1 port: one filtered drip on a timer).
