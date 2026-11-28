// SpecSnap core: the spectral engine, free of SuperCollider headers (MIT, this repo's licence).
//
// Real-time rules (the plugin calls process() from scsynth's audio thread):
//   - init_shared() is the only code that allocates (malloc, FFT plans). Call it once, outside the audio thread
//     (the plugin's PluginLoad, at server boot). Shared data is read-only afterwards.
//   - An Engine never allocates: it lives in one block the caller provides (RTAlloc in the plugin), of
//     Engine::bytes(n) bytes, and init() only carves and clears it.
//
// Step 0/1 (docs/SC_SNAP.md): a stereo STFT identity (periodic Hann analysis + synthesis, 4x overlap) with a
// dry path delayed by the same latency, so any mix is phase-aligned. The pitch mapping goes in Engine::frame().
#pragma once
#include <stddef.h>

struct PFFFT_Setup;

namespace specsnap {

const int kChannels = 2;
const int kOverlap = 4;
const int kSizes[] = {2048, 4096};
const int kDefaultSize = 4096;

struct Shared {
    int n;
    PFFFT_Setup* fft;
    float* window;      // periodic Hann, n values, SIMD-aligned
};

bool init_shared();                 // allocates; returns false if any size failed
void destroy_shared();
const Shared* shared_for(int n);    // nullptr if n is not built

class Engine {
public:
    static size_t bytes(int n);                 // the block to pass to init(), alignment slack included
    void init(void* block, const Shared* sh);   // no allocation
    int latency() const { return n_; }          // samples, wet and dry alike
    int size() const { return n_; }

    // in/out may alias (scsynth reuses wire buffers): each sample's inputs are read before its outputs are written.
    // mix runs linearly from mix0 to mix1 across the block (0 = dry, 1 = wet).
    void process(const float* inL, const float* inR, float* outL, float* outR, int frames, float mix0, float mix1);

private:
    void hop();
    void frame(int ch, float* spec);            // one channel's ordered spectrum, in place (identity for now)

    const Shared* sh_;
    int n_, hop_, pos_, dpos_;
    float scale_;                               // 1 / (n * sum of the squared windows)
    float* in_[kChannels];                      // last n input samples
    float* acc_[kChannels];                     // overlap-add accumulator, n samples
    float* dry_[kChannels];                     // dry delay ring, n samples
    float* buf_;                                // frame, n
    float* spec_;                               // spectrum, n
    float* work_;                               // FFT scratch, n
};

}  // namespace specsnap
