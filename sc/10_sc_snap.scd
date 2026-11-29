/*
10_sc_snap: a polyphonic spectral pitch quantiser. Every pitched partial of the input is pulled onto the notes of a
scale or chord; drums and noise pass as they are (docs/SC_SNAP.md, guide docs/manual/19b_sc_snap.md). Our own
SpecSnap UGen: needs the sc_runtime.tgz that carries it.

  Start           scale: chromatic, major, minor, harmonic minor, dorian, major pent, minor pent, whole tone,
                  major chord, minor chord, sus4, 7th, fifths (13 zones, one per entry of ~snapScales)
  Pitch + V/oct   root (click = C, a semitone per step)
  Density         snap strength: none -> every partial on its note
  Size            glide: how fast a note slides to its target (CCW = at once .. 2 s)
  Window          bass split: below it the sound is left as played (CCW = everything snaps; 30 Hz .. 2 kHz)
  Overlap         transients: how much of the drums / clicks bypass the shifter
  Blend           dry / wet (the dry is delayed to match)
  Speed           mode: the scale's step pattern rotated round the root (each click = the scale as listed)
  Freeze          hold: the snapped sound rings on as it is
  Reset           sample the root: with pulses into Reset, V/oct is read only at each pulse (none for 2 s = live)
  Record          raw: every partial snaps on its own (harmonics bend: metallic)
  Source          low latency: FFT 2048 (43 ms) instead of 4096 (85 ms)
  File (held)     bypass: the plain input, same delay
  alt Window      fine tune +-50 cents (noon = A4 440), once it moves

How it is built: OSC /neb/<name> (port 3000) goes to ~snapHandle, a function of the control state that returns the
synth settings to change; with ~nrtTest set, only the functions and SynthDefs are defined (tools/sc_snap_patch_tests.py).
*/
~snapCls = \SpecSnap.asClass;
~snapScales = [
	["chromatic", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]],
	["major", [0, 2, 4, 5, 7, 9, 11]],
	["minor", [0, 2, 3, 5, 7, 8, 10]],
	["harmonic minor", [0, 2, 3, 5, 7, 8, 11]],
	["dorian", [0, 2, 3, 5, 7, 9, 10]],
	["major pent", [0, 2, 4, 7, 9]],
	["minor pent", [0, 3, 5, 7, 10]],
	["whole tone", [0, 2, 4, 6, 8, 10]],
	["major chord", [0, 4, 7]],
	["minor chord", [0, 3, 7]],
	["sus4", [0, 5, 7]],
	["7th", [0, 4, 7, 10]],
	["fifths", [0, 7]]
];
~snapMaskOf = { |degs| degs.inject(0, { |m, d| m | (1 << (d.asInteger % 12)) }) };
// the k-th mode: the scale's steps rotated so its k-th degree sits on the root (C major, k = 1 -> C dorian)
~snapRotate = { |degs, k|
	var d = degs[k % degs.size];
	~snapMaskOf.(degs.collect { |x| (x - d) % 12 })
};
// Start -> scale index: one zone per scale; the current zone holds until the knob is 0.1 zone past either of its
// edges (CV jitter at an edge can't flicker between two scales)
~snapZone = { |v, cur|
	var n = ~snapScales.size, x = (v.clip(0, 1) * n).clip(0, n - 0.001);
	if(x < (cur - 0.1) or: { x > (cur + 1.1) }, { x.floor.asInteger }, { cur })
};
// Speed -> mode offset: zones of 0.025 counted from the nearer click (0.625 or 0.375), either way
~snapModeOf = { |speed| var c = if(speed >= 0.5, 0.625, 0.375); ((speed - c) / 0.025).round.asInteger };
~snapRootOf = { |pitch| ((pitch - 0.6) * 60).round.asInteger % 12 };
~snapGlideOf = { |v| if(v < 0.03, 0, { 0.01 * (200 ** ((v - 0.03) / 0.97)) }) };
~snapSplitOf = { |v| if(v < 0.03, 0, { 30 * ((2000 / 30) ** ((v - 0.03) / 0.97)) }) };
~snapTuneOf = { |v| var d = v - 0.5; if(d.abs < 0.03, 0, { (d - (0.03 * d.sign)) / 0.47 * 50 }) };

~snapReset = {
	~snapState = (scale: 1, mode: 0, root: 0, pitch: 0.6, strength: 1, glide: 0, split: 0, transients: 0.5,
		mix: 1, raw: false, freeze: false, low: false, bypass: false, tune: 0, lastReset: -100,
		tuneBase: nil, tuneLive: false);
};
~snapReset.value;

// the synth settings for the current state
~snapArgs = {
	var st = ~snapState, sc = ~snapScales[st[\scale]][1];
	[\mask, ~snapRotate.(sc, st[\mode]), \root, st[\root], \strength, st[\strength], \glide, st[\glide],
		\split, st[\split], \transients, st[\transients], \mix, st[\mix], \harmonic, if(st[\raw], 0, 1),
		\tune, st[\tune], \freeze, if(st[\freeze], 1, 0), \bypass, if(st[\bypass], 1, 0)]
};

// one control value in; returns the synth settings that change (and \fft if the FFT size changes), at time `now`
~snapHandle = { |name, v, now|
	var st = ~snapState, before = ~snapArgs.value, fft = if(st[\low], 2048, 4096), after, out = [];
	switch(name,
		\start, { st[\scale] = ~snapZone.(v, st[\scale]) },
		\speed, { st[\mode] = ~snapModeOf.(v) },
		\pitch, { st[\pitch] = v; if(now - st[\lastReset] > 2, { st[\root] = ~snapRootOf.(v) }) },
		\density, { st[\strength] = v.clip(0, 1) },
		\size, { st[\glide] = ~snapGlideOf.(v) },
		\window, { st[\split] = ~snapSplitOf.(v) },
		\overlap, { st[\transients] = v.clip(0, 1) },
		\blend, { st[\mix] = v.clip(0, 1) },
		\freeze, { st[\freeze] = v > 0.5 },
		\record, { st[\raw] = v > 0.5 },
		\source, { st[\low] = v > 0.5 },
		\filestate, { st[\bypass] = v > 0.5 },
		\reset, { if(v > 0.5, { st[\lastReset] = now }) },
		\sample, { st[\root] = ~snapRootOf.(st[\pitch]) },    // 12 ms after a Reset pulse (the CV has settled)
		\window_alt, {
			// pickup: a stored alt value from another instrument does nothing until the knob moves
			if(st[\tuneBase].isNil, { st[\tuneBase] = v });
			if(st[\tuneLive].not and: { (v - st[\tuneBase]).abs > 0.02 }, { st[\tuneLive] = true });
			if(st[\tuneLive], { st[\tune] = ~snapTuneOf.(v) });
		}
	);
	after = ~snapArgs.value;
	after.pairsDo { |k, val, i| if(val != before[i + 1], { out = out ++ [k, val] }) };
	if(if(st[\low], 2048, 4096) != fft, { out = out ++ [\fft, if(st[\low], 2048, 4096)] });
	out
};

~snapDefs = {
	[2048, 4096].collect { |n|
		SynthDef(("snap" ++ n).asSymbol, { |gate = 1, fadein = 0, mask = 2741, root = 0, strength = 1, glide = 0,
			split = 0, transients = 0.5, mix = 1, harmonic = 1, tune = 0, freeze = 0, bypass = 0|
			var in = SoundIn.ar([0, 1]);
			// welch = equal-power fades: the two synths of an FFT swap play the same notes with unrelated phases,
			// so a linear crossfade dipped by an amount that depended on luck
			var env = EnvGen.kr(Env([0, 0, 1, 0], [fadein, 0.03, 0.03], \welch, releaseNode: 2), gate, doneAction: 2);
			var m = mix.lag(0.05) * (1 - bypass.lag(0.03));
			var sig = ~snapCls.ar(in[0], in[1], mask, root, strength.lag(0.05), transients.lag(0.05), m, n, glide,
				harmonic, split.lag(0.1), tune.lag(0.05), freeze);
			Out.ar(0, Limiter.ar(sig, 0.98, 0.005) * env);
		})
	};
};

// the running synth: one at a time, swapped (crossfaded after the new one's latency) when the FFT size changes
~snapSynth = nil;
~snapStartSynth = { |fft, fadein = 0|
	var args = ~snapArgs.value;
	if(fadein > 0, { args = args.copy; args[args.indexOf(\freeze) + 1] = 0 });   // a new synth's first frames are empty
	Synth(("snap" ++ fft).asSymbol, args ++ [\fadein, fadein]);
};
~snapApply = { |changes|
	var fft = nil, set = [];
	changes.pairsDo { |k, v| if(k == \fft, { fft = v }, { set = set ++ [k, v] }) };
	if(set.notEmpty and: { ~snapSynth.notNil }, { ~snapSynth.set(*set) });
	if(fft.notNil, {
		var old = ~snapSynth, wait = fft / 48000;
		~snapSynth = ~snapStartSynth.(fft, wait);
		SystemClock.sched(wait, { if(old.notNil, { old.set(\gate, 0) }); nil });
		// a hold resumes once the new synth has sound to hold
		SystemClock.sched(wait + 0.15, { if(~snapState[\freeze], { ~snapSynth.set(\freeze, 1) }); nil });
		("SNAP fft " ++ fft).postln;
	});
};

if(~nrtTest.isNil, {
	s.waitForBoot({
		if(~snapCls.isNil, {
			"SNAP SpecSnap class MISSING: put the sc_runtime.tgz that carries it on the stick".postln;
			{ Out.ar(0, SoundIn.ar([0, 1])) }.play;
			Routine({ loop { { Out.ar(0, (SinOsc.ar(110) * EnvGen.kr(Env.perc(0.005, 0.5), doneAction: 2) * 0.2) ! 2) }.play;
				2.wait } }).play;
		}, {
			~snapDefs.value.do(_.add);
			s.sync;
			~snapSynth = ~snapStartSynth.(4096);
			[\start, \speed, \pitch, \density, \size, \window, \overlap, \blend, \freeze, \record, \source,
				\filestate, \window_alt].do { |name|
				OSCdef(("snap_" ++ name).asSymbol, { |msg|
					~snapApply.(~snapHandle.(name, msg[1], Main.elapsedTime))
				}, ("/neb/" ++ name).asSymbol, recvPort: 3000);
			};
			OSCdef(\snap_reset, { |msg|
				~snapApply.(~snapHandle.(\reset, msg[1], Main.elapsedTime));
				if(msg[1] > 0.5, { SystemClock.sched(0.012, {
					~snapApply.(~snapHandle.(\sample, 0, Main.elapsedTime)); nil }) });
			}, '/neb/reset', recvPort: 3000);
			"10_sc_snap running".postln;
		});
	});
});
