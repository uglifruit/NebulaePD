/*
12_sc_series: Per Norgard's infinity series as a self-similar canon. Built 2026-11-29 while the owner was away
(they picked the idea from the norns round; every decision is in docs/SC_SERIES.md for review). After the norns
script norgard (ideas only, no code). MIT.

The infinity series: a(0) = 0, a(2n) = -a(n), a(2n+1) = a(n) + 1  ->  0 1 -1 2 1 0 -2 3 -1 2 0 1 2 -1 -3 4 ...
It contains itself: every 2nd note is the melody upside down, every 4th is the melody again. So voice v, playing
every 2^v-th note, plays the same tune 2^v times slower (and inverted on the odd voices): Norgard's canon, where the
voices always fit together.

  Reset           clock: one pulse = one note of the fastest voice (scheduled ahead of SC's 32 ms latency, as in
                  sc_pattern). No clock = its own tempo
  Pitch + V/oct   root (click = C3)
  Start           where in the series (0 .. 4095)
  Size            loop length, 2 .. 64 notes; fully clockwise = endless
  Density         voices 1 .. 4 (each one half as fast and lower)
  Overlap         the interval: one series step = 1, 2, 3 or 4 scale steps
  Window          timbre: soft mallet -> bell -> reed
  Blend           space (JPverb)
  Speed           free running: tempo, a note of the fastest voice every 1 s .. 1/16 s (a quarter second at the
                  centre: 8ths at 120 BPM); clocked: swing right of the right click
  Freeze          hold: the series stops; the voices repeat their notes
  Record          retrograde: the series runs backwards
  Source          inversion: the melody upside down
  File            back to the start of the loop
  alt (hold Source): Start = scale (major, minor, dorian, phrygian, lydian, mixolydian, major pent., minor pent.,
    chromatic), Size = note length, Window = voice spacing (octaves -> fifths -> unison), Blend = stereo (wide ->
    mono)
*/
~neb = ();
~neb.name = \sc_series;

// ---- state ---------------------------------------------------------------------------------------------------------
~ctl = IdentityDictionary[\pitch -> 0.6, \start -> 0, \size -> 0.5, \density -> 0.5, \overlap -> 0.0,
	\window -> 0.3, \blend -> 0.25, \speed -> 0.5, \freeze -> 0, \source -> 0, \record -> 0,
	\start_alt -> 0, \size_alt -> 0, \window_alt -> 0, \blend_alt -> 0];
~scales = [[0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 10], [0, 2, 3, 5, 7, 9, 10], [0, 1, 3, 5, 7, 8, 10],
	[0, 2, 4, 6, 7, 9, 11], [0, 2, 4, 5, 7, 9, 10], [0, 2, 4, 7, 9], [0, 3, 5, 7, 10], (0..11)];
~amps = [0.2, 0.22, 0.25, 0.28];
~pans = [-0.5, 0.5, -0.2, 0.2];
~k = 0;                                      // clock ticks since the start (the rhythm: voice v plays when k % 2^v == 0)
~pos = 0;                                    // where in the loop (stops while frozen, runs backwards in retrograde)

// ---- the series: pure functions of the state and the controls (the tests call these too) ---------------------------
// a(n) from n's bits, most significant first: a 1 adds one, a 0 negates
~norgard = { |n|
	var x = 0, b = n.asInteger.max(0), bits = [];
	while({ b > 0 }, { bits = bits.add(b & 1); b = b >> 1 });
	bits.reverseDo { |bit| x = if(bit == 1, { x + 1 }, { x.neg }) };
	x
};
~offset = { (~ctl[\start].clip(0, 1) * 4095).round.asInteger };
~len = { if(~ctl[\size] > 0.97, { inf }, { (2 + (~ctl[\size] * 62)).round.asInteger.clip(2, 64) }) };
~nvoices = { 1 + (~ctl[\density] * 3.99).floor.asInteger.clip(0, 3) };
~unit = { 1 + (~ctl[\overlap] * 3.99).floor.asInteger.clip(0, 3) };
~scale = { ~scales[(~ctl[\start_alt] * 9).floor.asInteger.clip(0, 8)] };
~root = { 48 + ((~ctl[\pitch] - 0.6) * 60) };
// voice v's note at loop position p: the series at the latest multiple of 2^v, in scale steps, folded into range
~degree = { |v, p|
	var step = 2 ** v;
	var n = (~offset.() + (p - (p % step))) % 65536;
	var d = ~norgard.(n) * ~unit.() * (if(~ctl[\source] > 0.5, { -1 }, { 1 }));
	var sc = ~scale.();
	var spacing = [sc.size, 4, 0][(~ctl[\window_alt] * 2.99).floor.asInteger.clip(0, 2)];
	(d.fold(-2 * sc.size, 2 * sc.size)) - (v * spacing) + sc.size     // voice 0 an octave above the root
};
~midi = { |deg|
	var sc = ~scale.();
	~root.() + sc.wrapAt(deg) + (12 * deg.div(sc.size))
};
// the events of tick k at loop position p: [[def, [args]], ...]
~sersEvents = { |k, p, dt|
	var out = [];
	var len = (0.5 + (~ctl[\size_alt] * 3.5));                      // note length in its voice's steps
	var width = 1 - ~ctl[\blend_alt];
	~nvoices.().do { |v|
		var step = 2 ** v;
		if(k % step == 0, {
			out = out.add([\sers_note, [\freq, ~midi.(~degree.(v, p)).midicps,
				\amp, ~amps[v] * (if(k % (4 * step) == 0, { 1 }, { 0.8 })),
				\dur, (dt * step * len).clip(0.05, 8), \timbre, ~ctl[\window], \pan, ~pans[v] * width]]);
		});
	};
	out
};
// one tick: k is the clock; the position moves unless frozen (backwards in retrograde) and wraps in the loop
~sersTick = { |dt = 0.25|
	var len = ~len.(), ev, dir;
	if(~k == 0, { ~pos = 0 });
	if(len != inf, { ~pos = ~pos % len });
	ev = ~sersEvents.(~k, ~pos, dt);
	if(~ctl[\freeze] < 0.5, {
		dir = if(~ctl[\record] > 0.5, { -1 }, { 1 });
		~pos = ~pos + dir;
		if(len != inf, { ~pos = ~pos % len }, { ~pos = ~pos % 65536 });
	});
	~k = ~k + 1;
	ev
};
~scpTick = { ~sersTick.(~dt ? 0.25) };     // the clock below is sc_pattern's; it calls ~scpTick

// ---- the voice -------------------------------------------------------------------------------------------------------
~neb.defs = [
	// timbre 0 = a soft mallet (sine + a little 2nd), 0.5 = an FM bell, 1 = a reed (filtered saw/pulse)
	SynthDef(\sers_note, { |out = 0, freq = 440, amp = 0.2, dur = 0.5, timbre = 0.3, pan = 0|
		var env = EnvGen.ar(Env.perc(0.004, dur, curve: -4), doneAction: 2);
		var w = timbre.clip(0, 1) * 2;
		var wa = (1 - w).clip(0, 1), wc = (w - 1).clip(0, 1), wb = 1 - wa - wc;
		var mallet = (SinOsc.ar(freq) + (SinOsc.ar(freq * 2) * 0.15 * env)) * 0.8;
		var bell = SinOsc.ar(freq + (SinOsc.ar(freq * 3.5) * freq * 2.2 * env)) * 0.6;
		var reed = RLPF.ar(Saw.ar(freq) + Pulse.ar(freq * 1.002, 0.3), (freq * (2 + (env * 8))).clip(40, 15000), 0.4)
			* 0.35;
		Out.ar(out, Pan2.ar(((mallet * wa) + (bell * wb) + (reed * wc)) * env * amp, pan));
	}),
	SynthDef(\sers_master, { |in = 16, out = 0, blend = 0.25|
		var dry = In.ar(in, 2);
		var mix = blend.lag(0.1);
		var wet = JPverb.ar(dry, 3, 0.5, 1.5);
		var sig = (dry * (1 - (mix * 0.5))) + (wet * mix);
		Out.ar(out, Limiter.ar(LeakDC.ar(sig), 0.95));
	})
];
~bus = 16;                                   // a private stereo bus (above the 2 outputs and 2 inputs)

// ---- live: the clock (sc_pattern's), the controls ---------------------------------------------------------------------
if(~nrtTest.isNil, {
	s.waitForBoot({
		~neb.defs.do(_.add);
		s.sync;
		~voices = Group.head(s);
		~nebSynth = Synth.after(~voices, \sers_master, [\in, ~bus, \blend, ~ctl[\blend]]);
		~lout = 0.032;                       // the module's output latency (jackd -p512 -n3, measured)
		~ahead = 0.030;                      // send each step this much before its latest moment (sclang stalls)
		~dt = 0.25;                          // seconds per note (external: measured; internal: from Speed)
		~ext = false;
		~lastPulse = nil;
		~nextGrid = SystemClock.seconds + 0.3;
		~lastFiredGrid = -100;
		~internalDt = { 60 / (120 * (2 ** ((~ctl[\speed] - 0.5).clip(-0.5, 0.5) * 4))) / 2 };
		~swing = { if(~ext, { ((~ctl[\speed] - 0.625) / 0.375).clip(0, 1) * 0.33 }, { 0 }) };
		~fire = { |grid|
			var k = ~k;
			var t = grid + (if(k.odd, { ~swing.() * ~dt }, { 0 }));
			var lat0 = t - ~lout - SystemClock.seconds;
			var lat = lat0.max(0);
			var ev = ~scpTick.();
			s.makeBundle(lat, {
				~lastNodes = ev.collect { |e| Synth.head(~voices, e[0], [\out, ~bus] ++ e[1]) };
			});
			~lastServerTime = SystemClock.seconds + lat;
			~lastFiredGrid = grid;
			if((~scpLog == true) and: { lat0 < 0 }, { ("SCPLOG late " ++ (lat0 * -1000).round(0.1)).postln });
			if(~scpLog == true, { ("SCPLOG fire " ++ k ++ " " ++ grid.round(0.0001) ++ " " ++ t.round(0.0001)
				++ " " ++ SystemClock.seconds.round(0.0001)).postln });
		};
		~onPulse = {
			var t = SystemClock.seconds, d;
			if(~lastPulse.isNil or: { (t - ~lastPulse) > max(2, 4 * ~dt) }, {
				~k = 0;                       // first pulse, or after a gap: the loop's start, now
				~ext = true;
				~pendDt = nil;
				if(~lastNodes.notNil and: { ~lastServerTime > SystemClock.seconds }, {
					var nodes = ~lastNodes;
					s.makeBundle(~lastServerTime - SystemClock.seconds, { nodes.do(_.free) });
					if(~scpLog == true, { ("SCPLOG cancel " ++ ~lastFiredGrid.round(0.0001)).postln });
					~fire.(t + ~lout);
				}, {
					if(~lastServerTime.notNil and: { (~lastServerTime + ~lout) > (t - 0.05) }, {
						~k = 1;
						~pos = 1;
						~lastFiredGrid = t;
						if(~scpLog == true, { "SCPLOG standin".postln });
					}, {
						~fire.(t + ~lout);
					});
				});
				~nextGrid = t + ~dt;
				~nPulse = 0;
			}, {
				// a phase-locked loop (sc_pattern's): each pulse nudges the tempo and the phase
				var e = t - ~lastFiredGrid;
				d = t - ~lastPulse;
				~ext = true;
				~nPulse = ~nPulse + 1;
				if(~nPulse == 1, {
					// the second pulse: the first interval measured sets the tempo at once (the free tempo
					// before it can be far off), and this pulse gets its step if none was sent for it
					~dt = d.clip(0.03, 2);
					~pendDt = nil;
					if(e > (0.5 * d), {
						~fire.(t + ~lout);
						~nextGrid = t + ~dt;
					}, {
						~nextGrid = ~lastFiredGrid + ~dt + (0.5 * e);
					});
				}, { if((e > (-0.4 * ~dt)) and: { e < (0.6 * ~dt) }, {
					if((d - ~dt).abs > (0.15 * ~dt), {
						if(~pendDt.notNil and: { (d - ~pendDt).abs < (0.1 * d) }, {
							~dt = d.clip(0.03, 2);
							~nextGrid = t + ~dt;
							~pendDt = nil;
						}, {
							~pendDt = d;
							~nextGrid = ~lastFiredGrid + ~dt + (0.25 * e.clip(-0.1 * ~dt, 0.1 * ~dt));
						});
					}, {
						~pendDt = nil;
						~dt = (~dt + (0.2 * (d - ~dt))).clip(0.03, 2);
						~nextGrid = ~lastFiredGrid + ~dt + (0.5 * e);
					});
				}, {
					~dt = d.clip(0.03, 2);
					~fire.(t + ~lout);
					~nextGrid = t + ~dt;
				}) });
			});
			if(~scpLog == true, { ("SCPLOG pulse " ++ t.round(0.0001)).postln });
			~lastPulse = t;
		};
		~runner = Routine({
			loop {
				var now = SystemClock.seconds;
				if(~ext and: { ~lastPulse.notNil } and: { (now - ~lastPulse) > max(2, 4 * ~dt) }, {
					~ext = false;             // the clock stopped: carry on at the Speed tempo
				});
				if(~ext.not, { ~dt = ~internalDt.() });
				if(now >= (~nextGrid - ~lout - ~ahead), {
					~fire.(~nextGrid);
					~nextGrid = ~nextGrid + ~dt;
				});
				0.003.wait;
			}
		}).play(SystemClock);

		[\pitch, \start, \size, \density, \overlap, \window, \speed, \freeze, \source, \record,
			\start_alt, \size_alt, \window_alt, \blend_alt].do { |n|
			OSCdef(("neb_" ++ n).asSymbol, { |msg| ~ctl[n] = msg[1] }, ("/neb/" ++ n).asSymbol, recvPort: 3000);
		};
		OSCdef(\neb_blend, { |msg| ~ctl[\blend] = msg[1]; ~nebSynth.set(\blend, msg[1]) }, '/neb/blend',
			recvPort: 3000);
		~lastFile = 0;
		OSCdef(\neb_filestate, { |msg|
			if(msg[1] > 0.5 and: { ~lastFile < 0.5 }, { ~pos = 0; "sc_series home".postln });
			~lastFile = msg[1];
		}, '/neb/filestate', recvPort: 3000);
		~lastReset = 0;
		OSCdef(\neb_reset, { |msg|
			if(msg[1] > 0.5 and: { ~lastReset < 0.5 }, { ~onPulse.() });
			~lastReset = msg[1];
		}, '/neb/reset', recvPort: 3000);
		"12_sc_series running".postln;
	});
});
