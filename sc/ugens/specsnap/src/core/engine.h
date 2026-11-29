// SpecSnap core: the spectral engine, free of SuperCollider headers (MIT, this repo's licence).
//
// Real-time rules (the plugin calls process() from scsynth's audio thread):
//   - init_shared() is the only code that allocates (malloc, FFT plans). Call it once, outside the audio thread
//     (the plugin's PluginLoad, at server boot). Shared data is read-only afterwards.
//   - An Engine never allocates: it lives in one block the caller provides (RTAlloc in the plugin), of
//     Engine::bytes(n) bytes, and init() only carves and clears it.
//
// The engine (docs/SC_SNAP.md): a stereo STFT (periodic Hann analysis + synthesis, 4x overlap) with a dry path
// delayed by the same latency. Per hop, analyse() finds the spectral peaks of the stereo power sum, measures each
// one's frequency from its phase advance, picks its target note (mask/root, hysteresis, harmonic lock, glide) and
// synthesise() moves each peak's region of bins there (Laroche-Dolson: an integer bin shift plus a per-peak phase
// rotation carried across frames, so the frequency is exact). L and R get the same moves: the image stays.
#pragma once
#include <stddef.h>

struct PFFFT_Setup;

namespace specsnap {

const int kChannels = 2;
const int kOverlap = 4;
const int kSizes[] = {2048, 4096};
const int kDefaultSize = 4096;
const int kNoNote = -1000;

struct Shared {
    int n;
    PFFFT_Setup* fft;
    float* window;      // periodic Hann, n values, SIMD-aligned
};

bool init_shared();                 // allocates; returns false if any size failed
void destroy_shared();
const Shared* shared_for(int n);    // nullptr if n is not built

struct Params {
    int mask;           // 12-bit pitch-class set relative to root (bit 0 = the root); 0 = no notes (no shift)
    int root;           // 0..11, C = 0 (MIDI 60 = C4)
    float strength;     // 0..1: the share of the distance to the note each peak moves (in semitones)
    float glide;        // seconds: how fast a peak's correction follows a change (0 = at once)
    bool harmonic;      // a partial on a harmonic of a lower peak moves with it (instead of its own snap)
    float transients;   // 0..1: the share of the percussive part (HPSS) that bypasses the shifter
    float split;        // Hz: partials below are left as played (0 = everything snaps)
    float tune;         // cents: reference offset (A4 = 440 * 2^(tune/1200))
    bool freeze;        // spectral hold: the output spectrum is captured and rings on (crossfaded)
    float sr;           // sample rate
    // analysis constants (not UGen inputs; tests and tools/sc_snap_material.py vary them)
    float lock_cents;   // harmonic lock: how close to h * f0 a partial must be
    int lock_harm;      // harmonic lock: the highest h
    float tonal_lo;     // tonality: full weight below this disagreement (bins) ...
    float tonal_hi;     // ... none above this
    float stab_bins;    // stability: a track holds its frequency within max(stab_bins, stab_rel * omega) ...
    float stab_rel;
    int stab_frames;    // ... for this many frames before it gets the whole move (0 = no stability weight)
    float fund_tw;      // harmonic lock: the tonality a peak needs to be a fundamental
    bool lock_raise;    // harmonic lock: a locked partial takes its fundamental's tonality if higher
    Params()
        : mask(4095), root(0), strength(0), glide(0), harmonic(true), transients(0), split(0), tune(0),
          freeze(false), sr(48000), lock_cents(15), lock_harm(8), tonal_lo(0.3f), tonal_hi(0.8f),
          stab_bins(0.5f), stab_rel(0.02f), stab_frames(0), fund_tw(0.9f), lock_raise(true) {}
};

struct Peak {           // this frame's peaks, ascending
    float omega;        // frequency in bins (phase-advance estimate)
    float power;
    float tau;          // this frame's tonality 0..1 (phase and magnitude estimates agree)
    float tw;           // tonality weight, smoothed over the track: how much of the move it gets
    float sw;           // stability weight 0..1 (rises while the track holds its frequency, falls when not)
    float d;            // correction in semitones before strength (glided)
    float theta;        // accumulated phase rotation of this partial's region
    float rc, rs;       // cos/sin theta
    int bin, lo, hi;    // the peak bin and its region [lo, hi]
    int shift;          // integer bin shift of the region
    int note;           // target MIDI note, or kNoNote (harmonic-locked or no notes)
    int age;            // frames this partial has been tracked
};

struct Track {          // the previous frame's peaks, for continuity
    float omega, d, theta, tw, sw;
    int note, shift, age;
};

class Engine {
public:
    static size_t bytes(int n);                 // the block to pass to init(), alignment slack included
    void init(void* block, const Shared* sh);   // no allocation
    int latency() const { return n_; }          // samples, wet and dry alike
    int size() const { return n_; }
    void set_params(const Params& p) { p_ = p; }    // applies from the next hop
    int peaks() const { return npk_; }              // last frame's peak count (tests)
    const Peak* peak_list() const { return pk_; }
    const float* bypass() const { return byp_; }    // last frame's percussive bypass share per bin (tests)
    int hpss_frames() const { return hT_; }
    int hpss_bins() const { return hF_; }

    // in/out may alias (scsynth reuses wire buffers): each sample's inputs are read before its outputs are written.
    // mix runs linearly from mix0 to mix1 across the block (0 = dry, 1 = wet).
    void process(const float* inL, const float* inR, float* outL, float* outR, int frames, float mix0, float mix1);

private:
    void hop();
    void analyse();
    void hpss();
    void hold(int c);
    void synthesise(const float* spec, float* out) const;

    const Shared* sh_;
    Params p_;
    int n_, hop_, pos_, dpos_;
    int maxpk_, npk_, ntr_;
    float scale_;                               // 1 / (n * sum of the squared windows)
    float* in_[kChannels];                      // last n input samples
    float* acc_[kChannels];                     // overlap-add accumulator, n samples
    float* dry_[kChannels];                     // dry delay ring, n samples
    float* spec_[kChannels];                    // this frame's spectrum (ordered pffft layout)
    float* prev_[kChannels];                    // the previous frame's spectrum
    float* pow_;                                // |L|^2 + |R|^2 per bin, n/2 + 1
    float* buf_;                                // time-domain frame, n
    float* out_;                                // output spectrum, n
    float* work_;                               // FFT scratch, n
    Peak* pk_;
    Track* tr_;
    Track* trn_;                                // the tracks being written (swapped with tr_ each hop)
    // HPSS (step 3): the last hT_ frames' power (a ring, rows of hK_ floats), the bypass share per bin
    float* hist_;
    float* byp_;
    int hT_, hF_, hK_, hpos_;
    bool hon_;                                  // this frame has a bypass (transients > 0)
    // spectral hold: the previous live output spectrum, the held spectrum and its per-bin rotation per hop
    float* oprev_[kChannels];
    float* frz_[kChannels];
    float* rot_[kChannels];
    float fgain_;                               // 0 = live .. 1 = held (ramped over kFreezeHops)
    bool held_;                                 // a spectrum is captured
    bool capture_;                              // this hop captures it

public:
    float hold_gain() const { return fgain_; }  // tests
};

}  // namespace specsnap
