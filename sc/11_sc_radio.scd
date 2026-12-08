/*
11_sc_radio: a radio whose stations are your files. Built 2026-11-29 after a 3-step walk-through with the owner
(engine, sound, panel, buttons); the alt layer and the details were decided while they were away (docs/SC_RADIO.md).
After the norns scripts ortf / pirate-radio / uhf (ideas only, no code). MIT.

Every audio file in the stick's radio/ folder is a station (uf2_4 copies it to /home/alarm/radio; before uf2_4, root
files named radio_*.wav are used). Each station plays all the time on its own clock, so tune away and back and it
has moved on. Between stations: static, with the nearest ones fading in and out of it, whistling and warbling as
you near them. The dial also has your live input (Source) and four slots for stations you record (Record).

  Start           the dial: sweep through the stations and the static between them
  Size            fine tune (half a station either way); while frozen: the stuck loop's length
  Speed           scan: between and on the clicks = still; past a click the dial sweeps by itself, faster further out
  Pitch + V/oct   varispeed every station (tape-style: pitch and speed together; the live input is not changed)
  Density         signal: weak (static swamps everything) -> strong (clean)
  Overlap         fading: how much reception drifts and swells by itself
  Window          band: AM (mono, narrow, hum) -> FM (wide stereo, hiss) -> shortwave (whistles, phasing, SSB voice)
  Blend           static level, against the stations
  Freeze          stuck signal: a short loop of what you hear, static and all (Size = its length)
  Reset           jump to a random station (button or gate: a clock channel-hops in time)
  File            seek: jump to the next station up the dial
  Source          the live input on the dial (its slot is the first, at the far left) or off it
  Record          press to start, press to stop: what you hear becomes a new station (up to 60 s, 4 slots at the far
                  right, the oldest replaced; kept until the next instrument load)
  alt (hold Source): Start = dial drift, Size = crackle, Density = speaker (line -> small transistor speaker),
                  Overlap = fading speed, Window = interference whistles, Blend = room
After Reset, File or a scan, the dial is wherever it landed; turn Start more than a little and the knob takes over
again (the dial glides back to the knob's place).
*/
~neb = ();
~neb.name = \sc_radio;
~neb.nfiles = 16;                          // file stations (the first 16 files, sorted)
~neb.nrec = 4;                             // recorded stations
~neb.nmax = 1 + ~neb.nfiles + ~neb.nrec;   // slot 0 = live input, then the files, then the recordings
~neb.recSeconds = 60;
~neb.maxSeconds = 600;                     // each file station plays at most its first 10 minutes
~neb.budget = 1200 * 48000 * 2;            // samples held for all file stations together (20 min of 48 kHz stereo,
                                           // about 460 MB as floats): mono files and lower rates get longer
~neb.controls = [\speed, \pitch, \start, \size, \density, \overlap, \window, \blend, \freeze,
	\start_alt, \size_alt, \density_alt, \overlap_alt, \window_alt, \blend_alt];

// every station is levelled (a slow AGC, as a receiver has), so files of any loudness sit together
~radioAgc = { |sig|
	var lvl = Amplitude.kr(Mix(sig) * 0.5, 0.4, 3);
	sig * Lag.kr((0.3 / (lvl + 0.01)).clip(0, 4), 0.5) * Line.kr(0, 1, 0.5)
};

~neb.stationDefs = [
	SynthDef(\sc_radio_st2, { |out = 0, buf = 0, rbus = 0, startpos = 0|
		Out.ar(out, ~radioAgc.(PlayBuf.ar(2, buf, BufRateScale.kr(buf) * In.kr(rbus), 1, startpos, 1)))
	}),
	SynthDef(\sc_radio_st1, { |out = 0, buf = 0, rbus = 0, startpos = 0|
		Out.ar(out, ~radioAgc.(PlayBuf.ar(1, buf, BufRateScale.kr(buf) * In.kr(rbus), 1, startpos, 1) ! 2))
	}),
	// a recorded station: loops the first `frames` of its buffer
	SynthDef(\sc_radio_rst, { |out = 0, buf = 0, rbus = 0, frames = 48000|
		Out.ar(out, ~radioAgc.(BufRd.ar(2, buf, Phasor.ar(0, In.kr(rbus), 0, frames), 1, 4)))
	}),
	SynthDef(\sc_radio_live, { |out = 0, on = 0|
		Out.ar(out, ~radioAgc.(SoundIn.ar([0, 1])) * on.lag(0.05))
	}),
	// records what you hear (the tuner's output before the room) until gate 0 or maxf frames, then reports the length
	SynthDef(\sc_radio_rec, { |in = 0, buf = 0, gate = 1, maxf = 2880000|
		var n = A2K.kr(Sweep.ar(0, SampleRate.ir));
		var tr = Trig1.kr(((gate < 0.5) + (n >= maxf)) > 0, 1);
		RecordBuf.ar(In.ar(in, 2), buf, loop: 0);
		SendReply.kr(tr, '/sc_radio_rec', n);
		FreeSelf.kr(TDelay.kr(tr, 0.02));
	})
];

~neb.def = SynthDef(\sc_radio, { |out = 0, stbus = 4, recbus = 46, rbus = 0, nslots = 5,
	speed = 0.5, pitch = 0.6, start = 0.5, size = 0.5, density = 0.7, overlap = 0.3, window = 0.3, blend = 0.5,
	freeze = 0, start_alt = 0, size_alt = 0, density_alt = 0, overlap_alt = 0, window_alt = 0, blend_alt = 0,
	offset = 0, olag = 0.06, t_jump = 0|
	var nmax = 21;
	var occ = \occ.kr(0 ! 21);
	var x = In.ar(stbus, nmax * 2);
	var rate = (2 ** (((pitch - 0.6) * 60).clip(-24, 24) / 12)).lag(0.02);
	var frz = freeze > 0.5;
	// the dial: Start + fine tune (held while frozen) + the offset Reset/File/scan leave + drift (alt Start)
	var fine = (Gate.kr(size, 1 - frz) - 0.5) / nslots;
	var drift = LFNoise2.kr(0.07) * start_alt * 0.7 / nslots;
	var dial = (start.lag(0.03) + fine + Lag.kr(offset, olag) + drift).wrap(0, 1);
	// each slot sits at (k + 0.5) / nslots; d = how far the dial is from it, in station spacings
	var d = nmax.collect { |k| ((dial - ((k + 0.5) / nslots) + 0.5).wrap(0, 1) - 0.5) * nslots };
	var g = nmax.collect { |k| exp((d[k] / 0.28).squared.neg) * occ[k].lag(0.05) * (k < nslots) };
	var q = g.reduce(\max);                                     // how well tuned the best station is
	var g4 = g.collect { |v| v.squared.squared };
	var e = (g4 * d).sum / (g4.sum + 1e-6);                     // the strongest station's offset (signed)
	var ae = e.abs;
	var off = (ae * 8).clip(0, 1);                              // 0 on the station .. 1 an eighth of a spacing off
	var main = [0, 1].collect { |c| nmax.collect { |k| x[2 * k + c] * g[k] }.sum };
	var wAM = (1 - (window * 2)).clip(0, 1);
	var wSW = ((window * 2) - 1).clip(0, 1);
	var wFM = 1 - wAM - wSW;
	var frate = overlap_alt.linexp(0, 1, 0.12, 2.5) * (1 + (wSW * 1.5));
	var fade = (1 - (overlap * (((LFNoise2.kr(frate) * 0.5) + 0.5).clip(0, 1) ** 0.8))).max(0.03);
	var clar = (q * fade * density.linlin(0, 1, 0.25, 1)).clip(0, 1);
	// a jump (Reset, File) retunes: the station dips under a soft, muffled swell of static (a white-noise burst
	// sounded like a hi-hat; owner, 2026-12-08)
	var jump = Decay2.kr(t_jump, 0.02, 0.22);
	var swell = LPF.ar(LPF.ar(PinkNoise.ar, 2200), 2200) * jump * 0.5;
	var sigIn = main * fade * density.linlin(0, 1, 0.35, 1) * (1 - (jump * 0.85));
	var nAmt = blend * (1 - (0.92 * clar));                     // a strong station quiets the static
	var crackle = Decay2.ar(Dust.ar(20 + (size_alt * 400)), 0.0003, 0.003) * WhiteNoise.ar * (0.5 + size_alt);
	var crash = Decay2.ar(Dust.ar(0.12 + (size_alt * 0.6)), 0.004, 0.35) * LPF.ar(WhiteNoise.ar, 2500) * 0.6;
	var whistles = Mix.fill(3, { SinOsc.ar(LFNoise1.kr(0.04).exprange(450, 3500)) }) * 0.012;
	var inter = Mix.fill(4, { SinOsc.ar(LFNoise1.kr(0.03).exprange(300, 5000)) * LFNoise2.kr(0.2).range(0, 1) })
		* 0.02 * window_alt;
	var am, fm, sw, mid, side, sig, sp, lbuf, wp, len, lp, loop, fz, pre, rev;
	// AM: mono, 110 Hz - 4.5 kHz, muffled and whistling off tune, mains hum, crackle and crashes
	am = LPF.ar(HPF.ar(Mix(sigIn) * 0.6, 110), (4500 * (1 - (ae * 1.4)).clip(0.2, 1)).lag(0.05));
	am = am + (SinOsc.ar(((ae * 2500) + 40) * rate) * q * off * 0.06)
		+ ((SinOsc.ar(50) + (SinOsc.ar(100) * 0.5) + (SinOsc.ar(150) * 0.3)) * 0.006 * blend)
		+ (((LPF.ar(PinkNoise.ar, 3500) * 0.35) + crackle + crash) * nAmt);
	// FM: stereo, full range, distorted off tune, mono when weak, bright hiss
	fm = (sigIn * (1 - off)) + ((sigIn * (1 + (ae * 30))).tanh / (1 + (ae * 30)) * 1.5 * off);  // follows the level
	mid = (fm[0] + fm[1]) * 0.5;
	side = (fm[0] - fm[1]) * 0.5 * clar.squared.lag(0.1);
	fm = [mid + side, mid - side] + (((HPF.ar(WhiteNoise.ar([1, 1]), 1200) * 0.3) + (crackle * 0.3)) * nAmt);
	// shortwave: mono, 300 Hz - 3 kHz, off tune = shifted (the SSB voice), selective fading, whistles
	sw = FreqShift.ar(Mix(sigIn) * 0.6, e * 600 * rate);
	sw = sw + (DelayC.ar(sw, 0.01, LFNoise2.kr(0.25).range(0.0006, 0.005)) * 0.8 * overlap);
	sw = LPF.ar(HPF.ar(sw, 300), 3000);
	sw = sw + (SinOsc.ar(((ae * 1800) + 60) * rate) * q * off * 0.05) + (whistles * blend)
		+ (((BPF.ar(PinkNoise.ar, 1400, 1.4) * LFNoise2.kr(0.6).range(0.55, 1)) + (crackle * 0.5)) * nAmt);
	sig = ([am, am] * wAM) + (fm * wFM) + ([sw, sw] * wSW) + inter + swell;
	// the speaker (alt Density): line out -> a small transistor speaker
	sp = density_alt;
	sig = BPeakEQ.ar(LPF.ar(HPF.ar(sig, 40 + (sp * 400)), 20000 - (sp * 16000)), 1100, 1, sp * 8);
	sig = (sig * (1 + (sp * 3))).tanh / (1 + (sp * 2));
	// Freeze: a stuck signal. The last 2.2 s are kept; frozen, the loop of `len` before the freeze plays
	lbuf = LocalBuf(105600, 2);
	wp = Phasor.ar(0, 1 - frz, 0, 105600);
	BufWr.ar(Select.ar(frz, [sig, BufRd.ar(2, lbuf, wp, 1, 1)]), lbuf, wp);
	len = (size.linexp(0, 1, 0.04, 1.5) * SampleRate.ir).min(100000);
	lp = Phasor.ar(K2A.ar(Trig1.kr(frz, 0.01)), frz, 0, len);
	loop = BufRd.ar(2, lbuf, (wp - len + lp).wrap(0, 105600), 1, 2) * (lp.min(len - lp) / 200).clip(0, 1);
	fz = frz.lag(0.01);
	pre = (sig * (1 - fz)) + (loop * fz);
	Out.ar(recbus, pre);
	// the room (alt Blend)
	rev = FreeVerb2.ar(pre[0], pre[1], 1, 0.5, 0.6);
	Out.ar(out, Limiter.ar(LeakDC.ar(pre + (rev * blend_alt * 0.8)), 0.95));
	Out.kr(rbus, rate);
});
~neb.allDefs = ~neb.stationDefs ++ [~neb.def];

// the stations: the audio files in radioDir (/home/alarm/radio, the stick's radio/ folder since uf2_4); if there
// are none, the files named radio_* in audioDir (the stick's root, /home/alarm/audio). Sorted, at most 16.
~radioFindFiles = { |radioDir, audioDir|
	var isAudio = { |p| [".wav", ".aif", ".aiff", ".flac"].any { |x| p.toLower.endsWith(x) } };
	var f = (radioDir +/+ "*").pathMatch.select(isAudio);
	if(f.isEmpty, { f = (audioDir +/+ "radio_*").pathMatch.select(isAudio) });
	f.sort.keep(~neb.nfiles)
};

if(~nrtTest.isNil, {
	s.waitForBoot({
		var files, t0;
		~neb.allDefs.do(_.add);
		files = ~radioFindFiles.(~radioDir ? "/home/alarm/radio", ~radioAudioDir ? "/home/alarm/audio");
		~nslots = 1 + files.size + ~neb.nrec;
		~recBase = 1 + files.size;
		~occ = 0 ! ~neb.nmax;
		~stations = nil ! ~neb.nmax;
		~stBus = Bus.audio(s, ~neb.nmax * 2);
		~recBus = Bus.audio(s, 2);
		~rateBus = Bus.control(s, 1).set(1);
		~recBufs = ~neb.nrec.collect { Buffer.alloc(s, ~neb.recSeconds * s.sampleRate, 2) };
		~recNext = 0;
		~recSynth = nil;
		s.sync;
		~stGroup = Group.head(s);
		~nebSynth = Synth.after(~stGroup, ~neb.name, [\stbus, ~stBus.index, \recbus, ~recBus.index,
			\rbus, ~rateBus.index, \nslots, ~nslots]);
		~stations[0] = Synth.head(~stGroup, \sc_radio_live, [\out, ~stBus.index]);
		~sendOcc = { ~nebSynth.set(\occ, ~occ, \nslots, ~nslots) };
		~cur = (start: 0.5, size: 0.5, speed: 0.5);
		~offset = 0;
		~startRef = 0.5;
		t0 = Main.elapsedTime;
		~settled = { Main.elapsedTime - t0 > 1.0 };          // edges in the first second after load are ignored

		// the dial as sclang sees it (without the drift), and jumps
		~dialNow = { (~cur[\start] + ((~cur[\size] - 0.5) / ~nslots) + ~offset).wrap(0, 1) };
		~slotPos = { |k| (k + 0.5) / ~nslots };
		~nearest = { ((~dialNow.() * ~nslots) - 0.5).round.asInteger.wrap(0, ~nslots - 1) };
		~jumpTo = { |k|
			~offset = ~offset + (~slotPos.(k) - ~dialNow.()).wrap(-0.5, 0.5);
			~startRef = ~cur[\start];
			~nebSynth.set(\offset, ~offset, \olag, 0, \t_jump, 1);
			("sc_radio tuned to slot " ++ k).postln;
		};
		~occupied = { (0..(~nslots - 1)).select { |k| ~occ[k] > 0 } };

		~neb.controls.do { |name|
			OSCdef(("neb_" ++ name).asSymbol, { |msg|
				~cur[name] = msg[1];
				~nebSynth.set(name, msg[1]);
			}, ("/neb/" ++ name).asSymbol, recvPort: 3000);
		};
		// scan (Speed) and the knob taking over again, 25 times a second
		~scan = Routine {
			loop {
				// still between and on the two clicks (Speed carries over from the last instrument, often on a
				// click); past a click, dial widths per second: 0.01 just past it .. 0.24 at the end (4x)
				var kd = (~cur[\speed] - 0.5) / 0.125, ad = kd.abs;
				var a = ((ad - 1) / 3).clip(0, 1);
				var r = if(ad < 1.01, 0, { kd.sign * (0.01 + (a.squared * 0.23)) });
				if(r != 0, {
					~offset = ~offset + (r * 0.04);
					~startRef = ~cur[\start];
					~nebSynth.set(\offset, ~offset, \olag, 0.06);
				}, {
					if((~offset != 0) and: { (~cur[\start] - ~startRef).abs > 0.03 }, {
						// first the same dial place within half a turn (no lag: the dial doesn't move), then
						// a 0.4 s glide back to where the knob is
						~nebSynth.set(\offset, ~offset.wrap(-0.5, 0.5), \olag, 0);
						~offset = 0;
						SystemClock.sched(0.03, { ~nebSynth.set(\offset, 0, \olag, 0.4); nil });
					});
				});
				0.04.wait;
			}
		}.play(SystemClock);

		OSCdef(\neb_reset, { |msg|
			var opts;
			if((msg[1] > 0.5) and: { ~settled.() }, {
				opts = ~occupied.().reject { |k| k == ~nearest.() };
				if(opts.size > 0, { ~jumpTo.(opts.choose) });
			});
		}, '/neb/reset', recvPort: 3000);
		~lastFile = 0;
		OSCdef(\neb_filestate, { |msg|
			var here, opts;
			if((msg[1] > 0.5) and: { ~lastFile < 0.5 } and: { ~settled.() }, {
				here = ~nearest.();
				opts = ~occupied.();
				if(opts.size > 0, {
					~jumpTo.(opts.detect { |k| k > here } ? opts[0]);
				});
			});
			~lastFile = msg[1];
		}, '/neb/filestate', recvPort: 3000);
		OSCdef(\neb_source, { |msg|
			var on = (msg[1] > 0.5).binaryValue;
			if(on != ~occ[0], {
				~occ[0] = on;
				~stations[0].set(\on, on);
				~sendOcc.();
				("sc_radio live input " ++ ["off", "on"][on]).postln;
			});
		}, '/neb/source', recvPort: 3000);
		~lastRec = nil;
		OSCdef(\neb_record, { |msg|
			var v = msg[1] > 0.5, slot;
			if(~lastRec.notNil and: { v != ~lastRec } and: { ~settled.() }, {
				if(v, {
					if(~recSynth.isNil, {
						slot = ~recBase + ~recNext;
						if(~stations[slot].notNil, { ~stations[slot].free; ~stations[slot] = nil });
						~occ[slot] = 0;
						~sendOcc.();
						~recSlot = slot;
						~recBuf = ~recBufs[~recNext];
						~recNext = (~recNext + 1) % ~neb.nrec;
						~recSynth = Synth.after(~nebSynth, \sc_radio_rec, [\in, ~recBus.index, \buf, ~recBuf,
							\maxf, ~neb.recSeconds * s.sampleRate]);
						("sc_radio recording into slot " ++ slot).postln;
					});
				}, {
					if(~recSynth.notNil, { ~recSynth.set(\gate, 0) });
				});
			});
			~lastRec = v;
		}, '/neb/record', recvPort: 3000);
		OSCdef(\sc_radio_rec, { |msg|
			var frames = msg[3].asInteger, slot = ~recSlot;
			~recSynth = nil;
			if(frames > (0.25 * s.sampleRate), {
				~stations[slot] = Synth.head(~stGroup, \sc_radio_rst, [\out, ~stBus.index + (2 * slot),
					\buf, ~recBuf, \rbus, ~rateBus.index, \frames, frames]);
				~occ[slot] = 1;
				~sendOcc.();
				("sc_radio recorded station in slot " ++ slot ++ " (" ++ (frames / s.sampleRate).round(0.1)
					++ " s)").postln;
			}, { "sc_radio recording too short, dropped".postln });
		}, '/sc_radio_rec');

		~sendOcc.();
		("11_sc_radio running (" ++ files.size ++ " files, " ++ ~nslots ++ " slots)").postln;
		// the file stations, one at a time: each joins the dial as it loads
		files.do { |path, i|
			var sf = SoundFile.openRead(path), ch, nf, b, slot = i + 1;
			if(sf.notNil, {
				ch = sf.numChannels;
				nf = sf.numFrames.min((~neb.maxSeconds * sf.sampleRate).asInteger)
					.min((~neb.budget / files.size.max(1) / ch.min(2)).asInteger);
				sf.close;
				b = if(ch > 2, { Buffer.readChannel(s, path, 0, nf, [0, 1]) }, { Buffer.read(s, path, 0, nf) });
				s.sync;
				~stations[slot] = Synth.head(~stGroup, if(ch == 1, \sc_radio_st1, \sc_radio_st2),
					[\out, ~stBus.index + (2 * slot), \buf, b, \rbus, ~rateBus.index, \startpos, nf.rand]);
				~occ[slot] = 1;
				~sendOcc.();
				("sc_radio station " ++ slot ++ " " ++ path.basename ++ " (" ++ (nf / sf.sampleRate).round(0.1)
					++ " s)").postln;
			}, { ("sc_radio could not read " ++ path.basename).postln });
		};
		"sc_radio all stations loaded".postln;
	});
});
