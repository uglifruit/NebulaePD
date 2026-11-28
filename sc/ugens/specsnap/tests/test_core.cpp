// SpecSnap core tests: run natively (x86, SSE) and under qemu-arm (the module's NEON build).
// Exit status = number of failed checks. No SuperCollider needed.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "engine.h"
#include "pffft.h"

static int g_fail = 0;

static void check(bool ok, const char* what, double value) {
    printf("%s %-58s %.3g\n", ok ? "ok  " : "FAIL", what, value);
    if (!ok) ++g_fail;
}

struct Rng {
    unsigned s;
    explicit Rng(unsigned seed) : s(seed) {}
    float next() { s = s * 1664525u + 1013904223u; return (float)((s >> 8) & 0xFFFFFF) / 8388608.f - 1.f; }
    int below(int n) { s = s * 1664525u + 1013904223u; return (int)((s >> 8) % (unsigned)n); }
};

struct Run {
    int frames;
    float *inL, *inR, *outL, *outR;
    explicit Run(int f) : frames(f) {
        inL = (float*)calloc(f, 4); inR = (float*)calloc(f, 4);
        outL = (float*)calloc(f, 4); outR = (float*)calloc(f, 4);
    }
    ~Run() { free(inL); free(inR); free(outL); free(outR); }
};

// runs the engine over a whole signal in blocks; block <= 0 = random sizes 1..64; mix from m0 to m1 over the run
static void render(int n, Run& r, int block, float m0, float m1, unsigned seed = 7) {
    const specsnap::Shared* sh = specsnap::shared_for(n);
    void* mem = malloc(specsnap::Engine::bytes(n));
    specsnap::Engine e;
    e.init(mem, sh);
    Rng rng(seed);
    int i = 0;
    while (i < r.frames) {
        int b = block > 0 ? block : 1 + rng.below(64);
        if (b > r.frames - i) b = r.frames - i;
        float a0 = m0 + (m1 - m0) * i / r.frames, a1 = m0 + (m1 - m0) * (i + b) / r.frames;
        e.process(r.inL + i, r.inR + i, r.outL + i, r.outR + i, b, a0, a1);
        i += b;
    }
    free(mem);
}

static double max_err_delayed(const float* out, const float* in, int frames, int delay) {
    double m = 0;
    for (int t = 0; t < frames; ++t) {
        double ref = t >= delay ? in[t - delay] : 0.0;
        double d = fabs(out[t] - ref);
        if (!(d <= m)) m = d;           // NaN counts as an error
    }
    return m;
}

static void test_fft(int n) {
    PFFFT_Setup* s = pffft_new_setup(n, PFFFT_REAL);
    float* a = (float*)pffft_aligned_malloc(n * 4);
    float* b = (float*)pffft_aligned_malloc(n * 4);
    float* c = (float*)pffft_aligned_malloc(n * 4);
    float* w = (float*)pffft_aligned_malloc(n * 4);
    Rng rng(1);
    for (int k = 0; k < n; ++k) a[k] = rng.next();
    pffft_transform_ordered(s, a, b, w, PFFFT_FORWARD);
    // an ordered real spectrum: [0] = DC, [1] = Nyquist, then (re, im) pairs; check DC against the plain sum
    double dc = 0;
    for (int k = 0; k < n; ++k) dc += a[k];
    pffft_transform_ordered(s, b, c, w, PFFFT_BACKWARD);
    double m = 0;
    for (int k = 0; k < n; ++k) { double d = fabs(c[k] / n - a[k]); if (!(d <= m)) m = d; }
    char what[80];
    snprintf(what, sizeof what, "pffft %d: round trip max error", n);
    check(m < 1e-5, what, m);
    snprintf(what, sizeof what, "pffft %d: DC bin = sum of the input", n);
    check(fabs(b[0] - dc) < 1e-2, what, fabs(b[0] - dc));
    pffft_aligned_free(a); pffft_aligned_free(b); pffft_aligned_free(c); pffft_aligned_free(w);
    pffft_destroy_setup(s);
}

static void test_engine(int n) {
    char what[96];
    const int frames = 48000 * 3;
    Run r(frames);
    Rng rng(42);
    for (int t = 0; t < frames; ++t) {
        r.inL[t] = 0.5f * rng.next();
        r.inR[t] = 0.4f * (float)sin(2 * M_PI * 440.0 * t / 48000.0) + 0.1f * rng.next();
    }

    render(n, r, 64, 1, 1);
    double el = max_err_delayed(r.outL, r.inL, frames, n), er = max_err_delayed(r.outR, r.inR, frames, n);
    snprintf(what, sizeof what, "engine %d: wet = input delayed %d (L, noise)", n, n);
    check(el < 1e-5, what, el);
    snprintf(what, sizeof what, "engine %d: wet = input delayed %d (R, sine + noise)", n, n);
    check(er < 1e-5, what, er);

    // block-size independence: random blocks give bit-identical output
    Run q(frames);
    memcpy(q.inL, r.inL, frames * 4); memcpy(q.inR, r.inR, frames * 4);
    render(n, q, 0, 1, 1);
    snprintf(what, sizeof what, "engine %d: random block sizes = blocks of 64 (bitwise)", n);
    check(memcmp(q.outL, r.outL, frames * 4) == 0 && memcmp(q.outR, r.outR, frames * 4) == 0, what, 0);

    // dry is exactly the input delayed n
    render(n, r, 64, 0, 0);
    el = max_err_delayed(r.outL, r.inL, frames, n);
    snprintf(what, sizeof what, "engine %d: mix 0 = input delayed %d (bitwise)", n, n);
    check(el == 0, what, el);

    // an impulse comes out exactly n samples later
    Run p(n * 4);
    p.inL[100] = 1; p.inR[300] = 1;
    render(n, p, 64, 1, 1);
    int pl = 0, pr = 0;
    for (int t = 0; t < p.frames; ++t) {
        if (fabs(p.outL[t]) > fabs(p.outL[pl])) pl = t;
        if (fabs(p.outR[t]) > fabs(p.outR[pr])) pr = t;
    }
    snprintf(what, sizeof what, "engine %d: impulse latency L, R (expect %d)", n, n);
    check(pl == 100 + n && pr == 300 + n && fabs(p.outL[pl] - 1) < 1e-5, what, pl - 100);

    // a mix ramp 0 -> 1 is the blend of the two (identical paths: still the delayed input)
    render(n, r, 64, 0, 1);
    el = max_err_delayed(r.outL, r.inL, frames, n);
    snprintf(what, sizeof what, "engine %d: mix ramp 0..1 stays the delayed input", n);
    check(el < 1e-5, what, el);

    // in place: outputs written into the input buffers (scsynth may alias wires), L and R swapped too
    {
        Run a(frames);
        memcpy(a.inL, r.inL, frames * 4); memcpy(a.inR, r.inR, frames * 4);
        const specsnap::Shared* sh = specsnap::shared_for(n);
        void* mem = malloc(specsnap::Engine::bytes(n));
        specsnap::Engine e;
        e.init(mem, sh);
        for (int i = 0; i < frames; i += 64) e.process(a.inL + i, a.inR + i, a.inR + i, a.inL + i, 64, 1, 1);
        free(mem);
        el = max_err_delayed(a.inR, r.inL, frames, n);
        er = max_err_delayed(a.inL, r.inR, frames, n);
        snprintf(what, sizeof what, "engine %d: aliased in/out buffers (swapped)", n);
        check(el < 1e-5 && er < 1e-5, what, el > er ? el : er);
    }
}

int main() {
    if (!specsnap::init_shared()) { printf("FAIL init_shared\n"); return 1; }
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
    printf("build: ARM NEON (pffft simd size %d)\n", pffft_simd_size());
#else
    printf("build: native (pffft simd size %d)\n", pffft_simd_size());
#endif
    for (int i = 0; i < (int)(sizeof(specsnap::kSizes) / sizeof(int)); ++i) test_fft(specsnap::kSizes[i]);
    for (int i = 0; i < (int)(sizeof(specsnap::kSizes) / sizeof(int)); ++i) test_engine(specsnap::kSizes[i]);
    specsnap::destroy_shared();
    printf("%s: %d failed\n", g_fail ? "FAILED" : "PASSED", g_fail);
    return g_fail;
}
