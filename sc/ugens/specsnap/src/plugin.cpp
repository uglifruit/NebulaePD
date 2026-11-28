// SpecSnap: the SuperCollider adapter (scsynth plugin API 3, SuperCollider 3.10.4 headers).
// All DSP is in core/ (SC-free). This file only moves buffers and controls.
//
// Inputs (classes/SpecSnap.sc): 0 inL, 1 inR (audio), 2 mask, 3 root, 4 strength, 5 transients, 6 mix (control),
// 7 fftSize (scalar), 8 glide, 9 harmonic, 10 split (Hz), 11 tune (cents), 12 freeze (control). Two audio outputs.
//
// Real-time safety: PluginLoad (server boot, not the audio thread) builds the FFT setups. The constructor runs on
// the audio thread: it only RTAllocs one block (Engine::bytes). If that fails the unit passes its input through
// (no latency) and says so once.
// SC 3.10's RTAlloc THROWS std::runtime_error when the pool is full (later versions return null): an exception
// through a frame without unwind info is std::terminate, the whole server gone (found by the lowmem render). So
// this file alone is built with exceptions and catches it; the core stays exception-free.
#include <math.h>

#include "SC_PlugIn.h"

#include "engine.h"

static InterfaceTable* ft;

namespace {
enum {
    kInL, kInR, kMask, kRoot, kStrength, kTransients, kMix, kFftSize, kGlide, kHarmonic, kSplit, kTune, kFreeze,
    kNumInputs
};
}

struct SpecSnap : public Unit {
    specsnap::Engine eng;
    void* mem;
    float mix;
};

extern "C" {
void SpecSnap_Ctor(SpecSnap* unit);
void SpecSnap_Dtor(SpecSnap* unit);
}

static inline float clip01(float x) { return x < 0.f ? 0.f : (x > 1.f ? 1.f : x); }

static void* try_rtalloc(World* world, size_t bytes) {
    try {
        return RTAlloc(world, bytes);
    } catch (...) {     // 3.10: "alloc failed, increase server's memory allocation"; the pool is unchanged
        return 0;
    }
}

static void read_params(SpecSnap* unit, specsnap::Params& p) {
    const float mask = IN0(kMask), root = IN0(kRoot);
    p.mask = mask >= 0.f ? ((int)(mask + 0.5f) & 4095) : 0;
    p.root = (((int)floorf(root + 0.5f)) % 12 + 12) % 12;
    p.strength = clip01(IN0(kStrength));
    p.transients = clip01(IN0(kTransients));
    p.glide = IN0(kGlide) > 0.f ? IN0(kGlide) : 0.f;
    p.harmonic = IN0(kHarmonic) > 0.5f;
    p.split = IN0(kSplit) > 0.f ? IN0(kSplit) : 0.f;
    p.tune = IN0(kTune);
    p.freeze = IN0(kFreeze) > 0.5f;
    p.sr = (float)SAMPLERATE;
}

static void SpecSnap_next(SpecSnap* unit, int inNumSamples) {
    specsnap::Params p;
    read_params(unit, p);
    unit->eng.set_params(p);
    const float mix1 = clip01(IN0(kMix));
    unit->eng.process(IN(kInL), IN(kInR), OUT(0), OUT(1), inNumSamples, unit->mix, mix1);
    unit->mix = mix1;
}

static void SpecSnap_next_bypass(SpecSnap* unit, int inNumSamples) {
    const float* l = IN(kInL);
    const float* r = IN(kInR);
    float* ol = OUT(0);
    float* orr = OUT(1);
    for (int i = 0; i < inNumSamples; ++i) {
        const float a = l[i], b = r[i];
        ol[i] = a;
        orr[i] = b;
    }
}

void SpecSnap_Ctor(SpecSnap* unit) {
    unit->mem = 0;
    unit->mix = clip01(IN0(kMix));
    if (unit->mNumInputs < kNumInputs || INRATE(kInL) != calc_FullRate || INRATE(kInR) != calc_FullRate) {
        Print("SpecSnap: inL and inR must be audio rate; passing through\n");
        SETCALC(SpecSnap_next_bypass);
        ClearUnitOutputs(unit, 1);
        return;
    }
    const specsnap::Shared* sh = specsnap::shared_for((int)IN0(kFftSize));
    if (!sh)
        sh = specsnap::shared_for(specsnap::kDefaultSize);
    if (sh)
        unit->mem = try_rtalloc(unit->mWorld, specsnap::Engine::bytes(sh->n));
    if (!unit->mem) {
        Print("SpecSnap: out of real-time memory (needs %d KB); passing through\n",
              sh ? (int)(specsnap::Engine::bytes(sh->n) / 1024) : 0);
        SETCALC(SpecSnap_next_bypass);
        ClearUnitOutputs(unit, 1);
        return;
    }
    unit->eng.init(unit->mem, sh);
    SETCALC(SpecSnap_next);
    ClearUnitOutputs(unit, 1);
}

void SpecSnap_Dtor(SpecSnap* unit) {
    if (unit->mem)
        RTFree(unit->mWorld, unit->mem);
}

PluginLoad(SpecSnap) {
    ft = inTable;
    if (!specsnap::init_shared())
        Print("SpecSnap: could not build every FFT size\n");
    DefineDtorUnit(SpecSnap);
}
