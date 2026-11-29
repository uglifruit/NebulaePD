/*
13_sc_west: a west-coast voice: complex oscillator -> wavefolder -> low-pass gate. Built 2026-11-29 while the owner
was away (they picked the idea from the norns round; every decision is in docs/SC_WEST.md for review). After the
norns script passersby (ideas only, no code). MIT.

An oscillator (sine -> triangle -> saw) frequency-modulated by a sine at a harmonic ratio, folded by a smooth sine
folder, then through a low-pass gate: a filter and a level that open together when struck and close slowly, like a
vactrol. Each strike also opens the folds and the FM a little, so a note blooms and darkens as it dies.

  Reset (gate)    strike: ping the low-pass gate
  Pitch + V/oct   the note (click = C3)
  Start           FM ratio: 1/4, 1/2, 3/4, 1, 5/4, 3/2, 2, 5/2, 3, 7/2, 4, 5, 6, 7, 8 (stepped)
  Size            FM index: none -> deep
  Density         folds: none -> many
  Overlap         decay of the gate: 30 ms -> 4 s
  Window          shape before the folder: sine -> triangle -> saw
  Blend           peak: how bright the gate opens (400 Hz -> 18 kHz)
  Speed           left of the centre: drift (the pitch wanders, up to 25 cents); right: glide (up to 2 s)
  Freeze          hold the gate open: a drone
  Record          auto-strike on an internal clock (alt Start = its rate)
  Source          the input instead of the oscillator: your sound through the folder and the gate
  File            not used
  alt (hold Source): Start = auto-strike rate (1 .. 16 a second), Size = fold symmetry (odd -> even harmonics),
    Density = modulator detune (beating), Overlap = attack (a ping -> a swell), Window = stereo width,
    Blend = reverb
*/
~neb = ();
~neb.name = \sc_west;
~neb.controls = [\speed, \pitch, \start, \size, \density, \overlap, \window, \blend, \freeze, \source, \record,
	\start_alt, \size_alt, \density_alt, \overlap_alt, \window_alt, \blend_alt];
~neb.ratios = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 7, 8];
~neb.def = SynthDef(\sc_west, { |out = 0, speed = 0.5, pitch = 0.6, start = 0.2, size = 0.15, density = 0.3,
	overlap = 0.4, window = 0.35, blend = 0.6, freeze = 0, source = 0, record = 0, t_reset = 0,
	start_alt = 0, size_alt = 0, density_alt = 0, overlap_alt = 0, window_alt = 0, blend_alt = 0|
	var ratios = ~neb.ratios;
	// Speed: left = drift, right = glide
	var glide = ((speed - 0.53) / 0.47).clip(0, 1).squared * 2;
	var drift = ((0.47 - speed) / 0.47).clip(0, 1) * 0.25 * LFNoise2.kr(0.3);
	var note = Lag.kr(48 + ((pitch - 0.6) * 60), glide) + drift;
	var f = note.midicps;
	// the gate's envelope: strikes from Reset and from the auto clock (Record), held open by Freeze
	var rate = start_alt.linexp(0, 1, 1, 16);
	var trig = Trig1.kr(t_reset, 0.001) + (Impulse.kr(rate) * (record > 0.5));
	var att = overlap_alt.linexp(0, 1, 0.001, 0.5);
	var dec = overlap.linexp(0, 1, 0.03, 4);
	var env = EnvGen.kr(Env.perc(att, dec, 1, -4), trig);
	var envE = env.max(freeze.lag(0.02));
	// the oscillator: linear FM from a sine at a stepped harmonic ratio (alt Density detunes it)
	var ratio = Select.kr((start * 14.99).floor.clip(0, 14), ratios) * (1 + (density_alt * 0.03));
	var fm = f * ratio;
	var index = size.squared * 8 * (0.3 + (0.7 * envE));
	var fi = f + (SinOsc.ar(fm) * fm * index);
	var w = window.clip(0, 1) * 2;
	var osc = (SinOsc.ar(fi) * (1 - w).clip(0, 1))
		+ (VarSaw.ar(fi, 0, 0.5 + ((w - 1).clip(0, 1) * 0.48)) * w.clip(0, 1));
	// the input instead (Source): levelled, so the folder sees the same drive
	var inp = Mix(SoundIn.ar([0, 1])) * 0.5;
	var lvl = Amplitude.kr(inp, 0.01, 0.3);
	var src = Select.ar(source > 0.5, [osc, inp * (0.7 / (lvl + 0.01)).clip(0, 20)]);
	// the folder: a smooth sine folder; the strike opens it a little more; alt Size = symmetry
	var gain = 1 + (density * 9 * (0.35 + (0.65 * envE)));
	var folded = sin((src * gain * 0.5pi) + (size_alt * 0.5pi));
	// the low-pass gate: the filter and the level open together; Blend = how bright at the peak
	var peak = blend.linexp(0, 1, 400, 18000);
	var cut = (30 + (envE.squared * peak)).clip(30, 20000);
	var lpg = RLPF.ar(LeakDC.ar(folded), cut, 0.9) * (envE ** 1.2) * 0.35;
	var wide = window_alt.lag(0.1);
	var sig = [lpg, DelayC.ar(lpg, 0.03, (0.005 + (SinOsc.kr(0.23) * 0.003)) * wide.ceil) * (1 - (wide * 0.3))];
	var mid = (sig[0] + sig[1]) * 0.5, side = (sig[0] - sig[1]) * 0.5 * wide;
	var st = [mid + side, mid - side];
	var rev = FreeVerb2.ar(st[0], st[1], 1, 0.7, 0.5);
	Out.ar(out, Limiter.ar(LeakDC.ar(st + (rev * blend_alt * 0.7)), 0.95));
});

if(~nrtTest.isNil, {
	s.waitForBoot({
		~neb.def.add;
		s.sync;
		~nebSynth = Synth(~neb.name);
		~neb.controls.do { |name|
			OSCdef(("neb_" ++ name).asSymbol, { |msg| ~nebSynth.set(name, msg[1]) }, ("/neb/" ++ name).asSymbol,
				recvPort: 3000);
		};
		OSCdef(\neb_reset, { |msg| if(msg[1] > 0.5, { ~nebSynth.set(\t_reset, 1) }) }, '/neb/reset',
			recvPort: 3000);
		"13_sc_west running".postln;
	});
});
