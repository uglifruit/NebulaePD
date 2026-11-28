// SpecSnap: a polyphonic spectral pitch quantiser (sc/ugens/specsnap, docs/SC_SNAP.md).
//   SpecSnap.ar(inL, inR, mask, root, strength, transients, mix, fftSize) -> [left, right]
// mask: 12-bit pitch-class set relative to root (bit 0 = the root, bit 7 = its fifth; 4095 = chromatic)
// root: 0..11 (0 = C); strength 0..1 (how far each peak moves to its note); transients 0..1 (how much of the
// percussive part bypasses the shifter); mix 0..1 dry/wet (the dry is delayed to match); fftSize 2048 or 4096
// (fixed when the synth starts). Latency: SpecSnap.latency(fftSize) samples, wet and dry alike.
// glide: seconds a peak takes to follow a change of its target (0 = at once); harmonic 1 = partials on a harmonic
// of a lower peak move with it (keeps notes harmonic), 0 = every peak snaps on its own.
// transients 0..1: the share of the percussive part (causal median HPSS) that bypasses the shifter, unshifted.
// split (Hz): partials below are left as played (0 = all snap); tune (cents): reference offset from A4 = 440;
// freeze 1: the output spectrum is held and rings on (crossfaded in and out over 4 hops), 0 = live.
SpecSnap : MultiOutUGen {
	*ar { |inL, inR, mask = 4095, root = 0, strength = 1, transients = 0, mix = 1, fftSize = 4096, glide = 0,
		harmonic = 1, split = 0, tune = 0, freeze = 0|
		^this.multiNew('audio', inL, inR, mask, root, strength, transients, mix, fftSize, glide, harmonic, split,
			tune, freeze)
	}
	// common masks (relative to root)
	*chromatic { ^4095 }
	*major { ^2741 }        // 0 2 4 5 7 9 11
	*minor { ^1453 }        // 0 2 3 5 7 8 10
	*majorPent { ^661 }     // 0 2 4 7 9
	*minorPent { ^1193 }    // 0 3 5 7 10
	*maskOf { |degrees| ^degrees.inject(0, { |m, d| m | (1 << (d.asInteger % 12)) }) }
	*latency { |fftSize = 4096| ^fftSize }
	init { |... theInputs|
		inputs = theInputs;
		^this.initOutputs(2, rate)
	}
	checkInputs {
		if(inputs[0].rate != 'audio' or: { inputs[1].rate != 'audio' }, {
			^"SpecSnap: inL and inR must be audio rate (use DC.ar(0) for silence)"
		});
		if(inputs[7].isNumber.not, { ^"SpecSnap: fftSize must be a number (2048 or 4096)" });
		^this.checkValidInputs
	}
}
