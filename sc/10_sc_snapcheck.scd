/*
10_sc_snapcheck: the hardware check of the SpecSnap UGen (docs/SC_SNAP.md). A test patch, not an instrument
(the real panel comes after a walk-through): the input goes through SpecSnap, and Record writes a CPU report line
to snapcheck.txt on the stick.

  Audio in    through SpecSnap, about 85 ms late (FFT 4096) or 43 ms (2048)
  Window      snap strength: CCW = none (it should sound exactly like the input), CW = every partial on its note
  Overlap     transients: CCW = everything through the shifter, CW = drum hits / clicks bypass it (stay sharp)
  Start       scale: chromatic, major, minor, major pentatonic, minor pentatonic (CCW -> CW, five zones)
  Pitch       root (V/oct; the click = C, one semitone per step)
  Blend       dry / wet. Both are delayed the same: with Window CCW, turning it changes nothing (no phasing)
  Density     how many SpecSnap units run: 1 (CCW) .. 8 (CW); the extra seven snap the input silently (CPU load:
              chromatic, full strength)
  Freeze      FFT size: off = 4096, on = 2048
  Source      on = no SpecSnap at all, a plain pass-through (the CPU baseline)
  Record      each press: write a report line (CPU over the last 10 s) to snapcheck.txt; a high blip = written,
              a low tone = the write failed
  If the SpecSnap class is missing (an old sc_runtime.tgz), a low tone sounds every 2 s.

The report: time since start, FFT size, units, scsynth's average and peak CPU (mean and max over 10 s), whether the
synth is alive (its output level), and any server failure messages.
~snapLog / ~snapWriteFile may be set before loading (the PC test writes to a local file instead of the stick).
*/
~snapCls = \SpecSnap.asClass;
~snapLog = ~snapLog ? "/mnt/memory/snapcheck.txt";
~snapStart = Main.elapsedTime;
~snapFft = 4096;
~snapCount = 1;
~snapOff = false;
~snapMix = 1;
~snapStrength = 0;
~snapTrans = 0;
~snapScale = 0;
~snapRoot = 0;
~snapMasks = [4095, 2741, 1453, 661, 1193];    // chromatic, major, minor, major pent, minor pent
~snapScaleNames = ["chromatic", "major", "minor", "major-pent", "minor-pent"];
~snapLoads = List[];
~snapMain = nil;
~snapCpu = List[];
~snapFails = List[];
~snapAliveAt = -100;
~snapRms = [0, 0];
~snapRecord = nil;
~snapLines = 0;

// one line appended to the log. On the module: mount the stick only if the firmware hasn't, and unmount only
// what this mounted (the firmware mounts /dev/sda1 itself at each instrument load and tolerates a mount)
~snapCmd = { |line|
	var sh = "m=0; grep -q ' /mnt/memory ' /proc/mounts || { mount /dev/sda1 /mnt/memory && m=1; }; "
		++ "echo " ++ line.shellQuote ++ " >> " ++ ~snapLog ++ " && sync; r=$?; "
		++ "[ $m = 1 ] && umount /mnt/memory; exit $r";
	"sh -c " ++ sh.shellQuote
};
~snapWrite = { |line|
	if(~snapWriteFile.notNil, {
		var f = File(~snapLog, "a");
		if(f.isOpen, { f.write(line ++ "\n"); f.close; 0 }, { 1 })
	}, {
		~snapCmd.(line).systemCmd
	})
};

~snapBlip = { |freq, dur|
	{ Out.ar(0, (SinOsc.ar(freq) * EnvGen.kr(Env.perc(0.005, dur), doneAction: 2) * 0.2) ! 2) }.play;
};

~snapDefs = {
	[2048, 4096].do { |n|
		SynthDef(("snapMain" ++ n).asSymbol, { |mix = 1, mask = 4095, root = 0, strength = 0, transients = 0|
			var in = SoundIn.ar([0, 1]);
			var sig = ~snapCls.ar(in[0], in[1], mask, root, strength.lag(0.05), transients.lag(0.05), mix.lag(0.05),
				n);
			SendReply.kr(Impulse.kr(2), '/snapalive', [Amplitude.kr(sig[0], 0.01, 0.5), Amplitude.kr(sig[1], 0.01, 0.5)]);
			Out.ar(0, sig);
		}).add;
		SynthDef(("snapLoad" ++ n).asSymbol, { |bus|
			var in = SoundIn.ar([0, 1]);
			Out.ar(bus, ~snapCls.ar(in[0], in[1], 4095, 0, 1, 1, 1, n));     // the worst case: HPSS on too
		}).add;
	};
	SynthDef(\snapBypass, {
		var sig = SoundIn.ar([0, 1]);
		SendReply.kr(Impulse.kr(2), '/snapalive', [Amplitude.kr(sig[0], 0.01, 0.5), Amplitude.kr(sig[1], 0.01, 0.5)]);
		Out.ar(0, sig);
	}).add;
};

// the extra units, to the private bus, so that `count` SpecSnaps run in all (none when Source = baseline)
~snapSetLoads = {
	var want = if(~snapOff, 0, { ~snapCount - 1 });
	while({ ~snapLoads.size > want }, { ~snapLoads.pop.free });
	while({ ~snapLoads.size < want }, {
		~snapLoads.add(Synth.after(~snapMain, ("snapLoad" ++ ~snapFft).asSymbol, [\bus, ~snapBus.index]));
	});
};

~snapRebuild = {
	~snapLoads.do(_.free);
	~snapLoads = List[];
	if(~snapMain.notNil, { ~snapMain.free });
	~snapMain = if(~snapOff, { Synth(\snapBypass) }, {
		Synth(("snapMain" ++ ~snapFft).asSymbol, [\mix, ~snapMix, \mask, ~snapMasks[~snapScale],
			\root, ~snapRoot, \strength, ~snapStrength, \transients, ~snapTrans])
	});
	~snapSetLoads.value;
	~snapCpu = List[];      // the 10 s window starts again
	("SNAPCHECK build fft=" ++ ~snapFft ++ " units=" ++ if(~snapOff, 0, ~snapCount)).postln;
};

~snapReport = {
	var now = Main.elapsedTime, avg = ~snapCpu.collect(_[0]), pk = ~snapCpu.collect(_[1]);
	// (format: every % is a value; CPU figures are percent of the audio period)
	var line = "snapcheck t=%s fft=% units=% snap=% % root % trans % | avgCPU mean % max % | peakCPU max % | alive=% out %/% dB | class=% | fails=%".format(
		(now - ~snapStart).round(1).asInteger,
		~snapFft,
		if(~snapOff, "0 (baseline)", ~snapCount),
		~snapStrength.round(0.01), ~snapScaleNames[~snapScale], ~snapRoot, ~snapTrans.round(0.01),
		if(avg.size > 0, { avg.mean.round(0.1) }, "?"),
		if(avg.size > 0, { avg.maxItem.round(0.1) }, "?"),
		if(pk.size > 0, { pk.maxItem.round(0.1) }, "?"),
		if(now - ~snapAliveAt < 2, "yes", "NO"),
		~snapRms[0].ampdb.round(1), ~snapRms[1].ampdb.round(1),
		if(~snapCls.notNil, "yes", "MISSING"),
		if(~snapFails.isEmpty, "none", { ~snapFails.asArray.join(" / ") })
	);
	var rc = ~snapWrite.(line);
	~snapLines = ~snapLines + 1;
	~snapFails = List[];        // the next line shows only new failures
	("SNAPCHECK report rc=" ++ rc ++ " " ++ line).postln;
	if(rc == 0, { ~snapBlip.(1760, 0.08) }, { ~snapBlip.(110, 0.8) });
};

s.waitForBoot({
	OSCdef(\snap_fail, { |msg|
		var text = msg[1..].collect(_.asString).join(" ");
		if(~snapFails.size < 6 and: { ~snapFails.includesEqual(text).not }, { ~snapFails.add(text) });
	}, '/fail');
	OSCdef(\snap_alive, { |msg| ~snapAliveAt = Main.elapsedTime; ~snapRms = msg[3..4] }, '/snapalive');
	if(~snapCls.isNil, {
		"SNAPCHECK SpecSnap class MISSING (old sc_runtime.tgz?)".postln;
		~snapOff = true;            // only the baseline can run
		Routine({ loop { ~snapBlip.(110, 0.5); 2.wait } }).play;
	});
	~snapBus = Bus.audio(s, 2);
	if(~snapCls.notNil, { ~snapDefs.value }, {
		SynthDef(\snapBypass, {
			var sig = SoundIn.ar([0, 1]);
			SendReply.kr(Impulse.kr(2), '/snapalive', [Amplitude.kr(sig[0], 0.01, 0.5), Amplitude.kr(sig[1], 0.01, 0.5)]);
			Out.ar(0, sig);
		}).add;
	});
	s.sync;
	~snapRebuild.value;

	// scsynth's CPU, every 0.5 s, the last 10 s kept
	Routine({ loop {
		~snapCpu.add([s.avgCPU ? 0, s.peakCPU ? 0]);
		while({ ~snapCpu.size > 20 }, { ~snapCpu.removeAt(0) });
		0.5.wait;
	} }).play;

	OSCdef(\snap_blend, { |msg|
		~snapMix = msg[1].clip(0, 1);
		if(~snapOff.not and: { ~snapMain.notNil }, { ~snapMain.set(\mix, ~snapMix) });
	}, '/neb/blend', recvPort: 3000);
	OSCdef(\snap_overlap, { |msg|
		~snapTrans = msg[1].clip(0, 1);
		if(~snapOff.not and: { ~snapMain.notNil }, { ~snapMain.set(\transients, ~snapTrans) });
	}, '/neb/overlap', recvPort: 3000);
	OSCdef(\snap_window, { |msg|
		~snapStrength = msg[1].clip(0, 1);
		if(~snapOff.not and: { ~snapMain.notNil }, { ~snapMain.set(\strength, ~snapStrength) });
	}, '/neb/window', recvPort: 3000);
	OSCdef(\snap_start, { |msg|
		var i = (msg[1].clip(0, 0.999) * 5).floor.asInteger;
		if(i != ~snapScale, { ~snapScale = i;
			if(~snapOff.not and: { ~snapMain.notNil }, { ~snapMain.set(\mask, ~snapMasks[i]) });
			("SNAPCHECK scale=" ++ ~snapScaleNames[i]).postln });
	}, '/neb/start', recvPort: 3000);
	OSCdef(\snap_pitch, { |msg|
		var r = ((msg[1] - 0.6) * 60).round.asInteger % 12;
		if(r != ~snapRoot, { ~snapRoot = r;
			if(~snapOff.not and: { ~snapMain.notNil }, { ~snapMain.set(\root, r) });
			("SNAPCHECK root=" ++ r).postln });
	}, '/neb/pitch', recvPort: 3000);
	OSCdef(\snap_density, { |msg|
		var c = (msg[1].clip(0, 1) * 7).round.asInteger + 1;
		if(c != ~snapCount, { ~snapCount = c; ~snapSetLoads.value; ~snapCpu = List[];
			("SNAPCHECK units=" ++ c).postln });
	}, '/neb/density', recvPort: 3000);
	OSCdef(\snap_freeze, { |msg|
		var n = if(msg[1] > 0.5, 2048, 4096);
		if(n != ~snapFft, { ~snapFft = n; if(~snapCls.notNil, { ~snapRebuild.value }) });
	}, '/neb/freeze', recvPort: 3000);
	OSCdef(\snap_source, { |msg|
		var off = (msg[1] > 0.5) or: { ~snapCls.isNil };
		if(off != ~snapOff, { ~snapOff = off; ~snapRebuild.value });
	}, '/neb/source', recvPort: 3000);
	// Record latches: every change of its value is a press. The first value (the stored latch, sent at load) and
	// anything in the first 1.5 s only set the baseline.
	OSCdef(\snap_record, { |msg|
		var v = msg[1] > 0.5;
		if(~snapRecord.notNil and: { v != ~snapRecord } and: { Main.elapsedTime - ~snapStart > 1.5 }, {
			~snapReport.value
		});
		~snapRecord = v;
	}, '/neb/record', recvPort: 3000);
	"SNAPCHECK running".postln;
});
