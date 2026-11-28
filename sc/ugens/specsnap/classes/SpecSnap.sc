// SpecSnap: a polyphonic spectral pitch quantiser (sc/ugens/specsnap, docs/SC_SNAP.md).
//   SpecSnap.ar(inL, inR, mask, root, strength, transients, mix, fftSize) -> [left, right]
// mask: 12-bit pitch-class set relative to root (bit 0 = the root, bit 7 = its fifth; 4095 = chromatic)
// root: 0..11 (0 = C); strength 0..1 (how far each peak moves to its note); transients 0..1 (how much of the
// percussive part bypasses the shifter); mix 0..1 dry/wet (the dry is delayed to match); fftSize 2048 or 4096
// (fixed when the synth starts). Latency: SpecSnap.latency(fftSize) samples, wet and dry alike.
// Step 0/1: the STFT engine runs and mix works; mask/root/strength/transients are not used yet.
SpecSnap : MultiOutUGen {
	*ar { |inL, inR, mask = 4095, root = 0, strength = 1, transients = 0, mix = 1, fftSize = 4096|
		^this.multiNew('audio', inL, inR, mask, root, strength, transients, mix, fftSize)
	}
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
