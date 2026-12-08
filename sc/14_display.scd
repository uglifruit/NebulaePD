/*
14_display: starts the companion display (docs/DISPLAY.md). Not an instrument: your audio input passes straight
through, so the module stays usable while you test the screen.

  At load   copies the stick's display/ folder to RAM, writes display_report.txt to the stick, and starts the
            display program (lowest priority, its own core). Three high blips = the display is running;
            one low tone = it failed (the report says why).
  After     load any other instrument: the display keeps running and follows it (its labels, help pages and
            CS-5-4 position), until you power off. Load 14_display again to restart it with new files.
  Blend     output level of the pass-through.

Needs on the stick: the display/ folder from the repo (display/start.sh, nebdisplay.py, nd_*.py, infofiles.py,
fonts/, info/). Nothing is written to the SD card. Plug the screen in and switch it on before powering the module.
*/
~dispCmd = {
	var sh = "m=0; grep -q ' /mnt/memory ' /proc/mounts || { mount /dev/sda1 /mnt/memory && m=1; }; "
		++ "if [ -f /mnt/memory/display/start.sh ]; then cp /mnt/memory/display/start.sh /dev/shm/nd_start.sh; "
		++ "M=$m sh /dev/shm/nd_start.sh; else [ $m = 1 ] && umount /mnt/memory; exit 3; fi";
	"sh -c " ++ sh.shellQuote
};
~dispLevel = 1;

OSCdef(\dispBlend, { |msg|
	~dispLevel = msg[1];
	if(~dispThru.notNil, { ~dispThru.set(\amp, msg[1]) });
}, '/neb/blend', recvPort: 3000);

s.waitForBoot({
	SynthDef(\dispThru, { |amp = 1|
		Out.ar(0, SoundIn.ar([0, 1]) * amp.lag(0.05));
	}).add;
	SynthDef(\dispBlip, { |freq = 1320, dur = 0.1|
		Out.ar(0, (SinOsc.ar(freq) * EnvGen.kr(Env.perc(0.005, dur), doneAction: 2) * 0.2) ! 2);
	}).add;
	s.sync;
	~dispThru = Synth(\dispThru, [\amp, ~dispLevel]);
	"DISPLAY starting the companion display".postln;
	~dispResult = ~dispCmd.value.systemCmd;      // a few seconds; the report goes to the stick
	("DISPLAY start.sh exit " ++ ~dispResult).postln;
	fork {
		if(~dispResult == 0, {
			3.do { Synth(\dispBlip, [\freq, 1320]); 0.15.wait };
		}, {
			Synth(\dispBlip, [\freq, 220, \dur, 0.8]);
		});
	};
});
