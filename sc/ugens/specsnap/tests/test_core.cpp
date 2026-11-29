// SpecSnap core tests: run natively (x86, SSE) and under qemu-arm (the module's NEON build).
// Exit status = number of failed checks. No SuperCollider needed.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "engine.h"
#include "pffft.h"

using specsnap::Params;

static int g_fail = 0;
static bool g_debug = false;
static const double SR = 48000.0;

static void check(bool ok, const char* what, double value) {
    printf("%s %-64s %.4g\n", ok ? "ok  " : "FAIL", what, value);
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

struct Change {     // params from sample `at` on
    int at;
    Params p;
};

// runs the engine over a whole signal; block <= 0 = random sizes 1..64; mix from m0 to m1 over the run
static void render(int n, Run& r, int block, float m0, float m1, const Change* ch = 0, int nch = 0,
                   unsigned seed = 7, int* notes = 0) {
    const specsnap::Shared* sh = specsnap::shared_for(n);
    void* mem = malloc(specsnap::Engine::bytes(n));
    specsnap::Engine e;
    e.init(mem, sh);
    Rng rng(seed);
    int i = 0, c = 0, b = 0;
    while (i < r.frames) {
        while (c < nch && ch[c].at <= i) e.set_params(ch[c++].p);
        int len = block > 0 ? block : 1 + rng.below(64);
        if (len > r.frames - i) len = r.frames - i;
        if (c < nch && ch[c].at < i + len) len = ch[c].at - i;
        float a0 = m0 + (m1 - m0) * i / r.frames, a1 = m0 + (m1 - m0) * (i + len) / r.frames;
        e.process(r.inL + i, r.inR + i, r.outL + i, r.outR + i, len, a0, a1);
        if (notes) notes[b++] = e.peaks() > 0 ? e.peak_list()[0].note : -9999;
        i += len;
    }
    free(mem);
}

static Params snap(int mask, int root = 0, float strength = 1, bool harmonic = true, float glide = 0) {
    Params p;
    p.mask = mask; p.root = root; p.strength = strength; p.harmonic = harmonic; p.glide = glide;
    return p;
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

// frequency from positive-going zero crossings (linear interpolation) in [a, b)
static double zc_freq(const float* x, int a, int b) {
    double first = -1, last = -1;
    int count = 0;
    for (int t = a + 1; t < b; ++t)
        if (x[t - 1] < 0 && x[t] >= 0) {
            double tc = t - 1 + x[t - 1] / (x[t - 1] - x[t]);
            if (first < 0) first = tc;
            last = tc;
            ++count;
        }
    return count > 1 ? (count - 1) * SR / (last - first) : 0;
}

static double cents(double f, double ref) { return 1200.0 * log2(f / ref); }

static double rms(const float* x, int a, int b) {
    double s = 0;
    for (int t = a; t < b; ++t) s += (double)x[t] * x[t];
    return sqrt(s / (b - a));
}

// a 65536-point Hann power spectrum of x[start ..], for peak frequencies
struct Spectrum {
    enum { N = 65536 };
    float* pw;
    explicit Spectrum(const float* x, int start) {
        PFFFT_Setup* s = pffft_new_setup(N, PFFFT_REAL);
        float* a = (float*)pffft_aligned_malloc(N * 4);
        float* b = (float*)pffft_aligned_malloc(N * 4);
        float* w = (float*)pffft_aligned_malloc(N * 4);
        for (int k = 0; k < N; ++k) a[k] = x[start + k] * (float)(0.5 - 0.5 * cos(2 * M_PI * k / N));
        pffft_transform_ordered(s, a, b, w, PFFFT_FORWARD);
        pw = (float*)malloc((N / 2 + 1) * 4);
        pw[0] = b[0] * b[0];
        pw[N / 2] = b[1] * b[1];
        for (int k = 1; k < N / 2; ++k) pw[k] = b[2 * k] * b[2 * k] + b[2 * k + 1] * b[2 * k + 1];
        pffft_aligned_free(a); pffft_aligned_free(b); pffft_aligned_free(w);
        pffft_destroy_setup(s);
    }
    ~Spectrum() { free(pw); }
    // the strongest peak within +-cents of f: its refined frequency, and its level in dB (relative to an
    // amplitude-1 sine)
    double peak(double f, double win, double* db) const {
        int lo = (int)(f * pow(2, -win / 1200) * N / SR), hi = (int)(f * pow(2, win / 1200) * N / SR) + 1;
        int k = lo;
        for (int i = lo; i <= hi; ++i) if (pw[i] > pw[k]) k = i;
        double l0 = log(pw[k - 1] + 1e-30), l1 = log(pw[k] + 1e-30), l2 = log(pw[k + 1] + 1e-30);
        double d = 0.5 * (l0 - l2) / (l0 - 2 * l1 + l2);
        if (db) *db = 10 * log10(pw[k] / ((double)N / 4 * N / 4));
        return (k + d) * SR / N;
    }
};

static void sine(float* x, int frames, double f, float amp, double phase = 0) {
    for (int t = 0; t < frames; ++t) x[t] += amp * (float)sin(2 * M_PI * f * t / SR + phase);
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

// step 0/1: with strength 0 the whole peak/region path must still be an exact identity
static void test_identity(int n) {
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
    snprintf(what, sizeof what, "identity %d: strength 0 = input delayed %d (L, noise)", n, n);
    check(el < 1e-5, what, el);
    snprintf(what, sizeof what, "identity %d: strength 0 = input delayed %d (R, sine + noise)", n, n);
    check(er < 1e-5, what, er);

    Run q(frames);
    memcpy(q.inL, r.inL, frames * 4); memcpy(q.inR, r.inR, frames * 4);
    render(n, q, 0, 1, 1);
    snprintf(what, sizeof what, "identity %d: random block sizes = blocks of 64 (bitwise)", n);
    check(memcmp(q.outL, r.outL, frames * 4) == 0 && memcmp(q.outR, r.outR, frames * 4) == 0, what, 0);

    render(n, r, 64, 0, 0);
    el = max_err_delayed(r.outL, r.inL, frames, n);
    snprintf(what, sizeof what, "identity %d: mix 0 = input delayed %d (bitwise)", n, n);
    check(el == 0, what, el);

    Run p(n * 4);
    p.inL[100] = 1; p.inR[300] = 1;
    render(n, p, 64, 1, 1);
    int pl = 0, pr = 0;
    for (int t = 0; t < p.frames; ++t) {
        if (fabs(p.outL[t]) > fabs(p.outL[pl])) pl = t;
        if (fabs(p.outR[t]) > fabs(p.outR[pr])) pr = t;
    }
    snprintf(what, sizeof what, "identity %d: impulse latency L, R (expect %d)", n, n);
    check(pl == 100 + n && pr == 300 + n && fabs(p.outL[pl] - 1) < 1e-5, what, pl - 100);

    Change mask0 = {0, snap(0)};
    render(n, r, 64, 1, 1, &mask0, 1);
    el = max_err_delayed(r.outL, r.inL, frames, n);
    snprintf(what, sizeof what, "identity %d: mask 0 (no notes) at strength 1 = input delayed", n);
    check(el < 1e-5, what, el);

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
        snprintf(what, sizeof what, "identity %d: aliased in/out buffers (swapped)", n);
        check(el < 1e-5 && er < 1e-5, what, el > er ? el : er);
    }
}

// one sine through the snapper; returns the output frequency of L (and checks L == R)
static double snapped_sine(int n, double f, const Params& p, double* level_db = 0, double* ripple_db = 0,
                           bool* same = 0) {
    const int frames = (int)(SR * 3);
    Run r(frames);
    sine(r.inL, frames, f, 0.5f);
    sine(r.inR, frames, f, 0.5f);
    Change c = {0, p};
    render(n, r, 64, 1, 1, &c, 1);
    const int a = (int)(SR * 0.6), b = (int)(SR * 2.8);
    if (level_db) *level_db = 20 * log10(rms(r.outL, a, b) / (0.5 / sqrt(2.0)));
    if (ripple_db) {
        double lo = 1e9, hi = 0;
        for (int t = a; t + 480 <= b; t += 480) {
            double v = rms(r.outL, t, t + 480);
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
        *ripple_db = 20 * log10(hi / lo);
    }
    if (same) *same = memcmp(r.outL, r.outR, frames * 4) == 0;
    return zc_freq(r.outL, a, b);
}

static void test_snap(int n) {
    char what[110];
    double lvl, rip;
    bool same;
    double f = snapped_sine(n, 450, snap(4095), &lvl, &rip, &same);
    snprintf(what, sizeof what, "snap %d: 450 Hz, chromatic -> A4 440 Hz (cents)", n);
    check(fabs(cents(f, 440)) < 1, what, cents(f, 440));
    snprintf(what, sizeof what, "snap %d: its level vs the input (dB)", n);
    check(fabs(lvl) < 1, what, lvl);
    snprintf(what, sizeof what, "snap %d: level ripple over 10 ms windows (dB)", n);
    check(rip < 1.5, what, rip);
    snprintf(what, sizeof what, "snap %d: L and R identical for identical input", n);
    check(same, what, 0);

    const double half = 450 * pow(2, (-12 * log2(450 / 440.0)) / 2 / 12);
    f = snapped_sine(n, 450, snap(4095, 0, 0.5f));
    snprintf(what, sizeof what, "snap %d: strength 0.5 = halfway in semitones (%.2f Hz, cents)", n, half);
    check(fabs(cents(f, half)) < 1, what, cents(f, half));

    f = snapped_sine(n, 470, snap(2741));
    snprintf(what, sizeof what, "snap %d: 470 Hz, C major -> B4 493.88 Hz (cents)", n);
    check(fabs(cents(f, 493.883)) < 1, what, cents(f, 493.883));
    f = snapped_sine(n, 470, snap(2741, 1));
    snprintf(what, sizeof what, "snap %d: 470 Hz, Db major (root 1) -> Bb4 466.16 Hz (cents)", n);
    check(fabs(cents(f, 466.164)) < 1, what, cents(f, 466.164));
    f = snapped_sine(n, 110 * pow(2, 0.4 / 12), snap(4095));
    snprintf(what, sizeof what, "snap %d: A2 + 40 cents -> A2 110 Hz (cents)", n);
    check(fabs(cents(f, 110)) < 1.5, what, cents(f, 110));
    f = snapped_sine(n, 3520 * pow(2, -0.3 / 12), snap(4095));
    snprintf(what, sizeof what, "snap %d: A7 - 30 cents -> A7 3520 Hz (cents)", n);
    check(fabs(cents(f, 3520)) < 1, what, cents(f, 3520));
}

// spectral purity: a sine that needs a half-bin move (the worst case for whole-bin shifting) must come out clean:
// sidebands at +- the hop rate (from the in-frame / across-frame mismatch) measured -47 dB at 0.5 bin
static void test_purity(int n) {
    char what[110];
    const double bin = SR / n, hoprate = SR / (n / 4);
    for (int half = 0; half < 2; ++half) {
        const double f0 = 440 + (half ? 0.5 : 0.25) * bin;
        const int frames = (int)(SR * 3);
        Run r(frames);
        sine(r.inL, frames, f0, 0.5f);
        sine(r.inR, frames, f0, 0.5f);
        Change c = {0, snap(4095)};
        render(n, r, 64, 1, 1, &c, 1);
        Spectrum s(r.outL, (int)(SR * 0.8));
        double main, side = -300;
        const double f = s.peak(440, 30, &main);
        for (int sgn = -1; sgn <= 1; sgn += 2)
            for (int m = 1; m <= 2; ++m) {
                double db;
                s.peak(440 + sgn * m * hoprate, 3, &db);
                if (db > side) side = db;
            }
        snprintf(what, sizeof what, "purity %d: %.2f bin move: on 440 (cents)", n, half ? 0.5 : 0.25);
        check(fabs(cents(f, 440)) < 1, what, cents(f, 440));
        snprintf(what, sizeof what, "purity %d: %.2f bin move: hop-rate sidebands (dB re the note)", n, half ? 0.5 : 0.25);
        check(side - main < -40, what, side - main);
    }
}

static void test_chord(int n) {
    char what[110];
    const int frames = (int)(SR * 3);
    Run r(frames);
    sine(r.inL, frames, 450, 0.3f); sine(r.inL, frames, 590, 0.3f);
    sine(r.inR, frames, 450, 0.3f); sine(r.inR, frames, 590, 0.3f);
    Change c = {0, snap(145)};      // C E G
    render(n, r, 64, 1, 1, &c, 1);
    Spectrum s(r.outL, (int)(SR * 0.8));
    double d1, d2, d3, d4;
    double f1 = s.peak(392.0, 60, &d1), f2 = s.peak(659.255, 60, &d2);
    s.peak(450, 15, &d3);
    s.peak(590, 15, &d4);
    snprintf(what, sizeof what, "chord %d: 450 + 590 Hz to C-E-G: 450 -> G4 392 Hz (cents)", n);
    check(fabs(cents(f1, 392.0)) < 2, what, cents(f1, 392.0));
    snprintf(what, sizeof what, "chord %d: 590 -> E5 659.26 Hz (cents)", n);
    check(fabs(cents(f2, 659.255)) < 2, what, cents(f2, 659.255));
    snprintf(what, sizeof what, "chord %d: both near the input level (dB re 0.3)", n);
    check(fabs(d1 - 20 * log10(0.3)) < 1.5 && fabs(d2 - 20 * log10(0.3)) < 1.5, what, d1 - 20 * log10(0.3));
    snprintf(what, sizeof what, "chord %d: what is left at 450/590 Hz (dB below the notes)", n);
    double left = (d3 > d4 ? d3 : d4) - (d1 < d2 ? d1 : d2);
    check(left < -30, what, left);
}

static void debug_peaks(int n, const float* inL, const float* inR, int frames, const Params& p) {
    void* mem = malloc(specsnap::Engine::bytes(n));
    specsnap::Engine e;
    e.init(mem, specsnap::shared_for(n));
    e.set_params(p);
    float* oL = (float*)calloc(frames, 4);
    float* oR = (float*)calloc(frames, 4);
    int printed = 0;
    for (int i = 0; i + 64 <= frames; i += 64) {
        e.process(inL + i, inR + i, oL + i, oR + i, 64, 1, 1);
        if (i > SR && (i / 64) % (n / 256) == 0 && printed < 3) {
            ++printed;
            printf("     frame at %.3f s: %d peaks\n", i / SR, e.peaks());
            for (int k = 0; k < e.peaks() && k < 12; ++k) {
                const specsnap::Peak& q = e.peak_list()[k];
                printf("       bin %3d omega %7.3f [%3d..%3d] shift %+d d %+.3f theta %+.3f note %d\n", q.bin,
                       q.omega, q.lo, q.hi, q.shift, q.d, q.theta, q.note);
            }
        }
    }
    printf("     output rms 1.0-2.0 s: %.5f\n", rms(oL, (int)SR, (int)(2 * SR)));
    free(oL); free(oR); free(mem);
}

static void test_harmonic(int n) {
    char what[110];
    const int frames = (int)(SR * 3);
    for (int lock = 1; lock >= 0; --lock) {
        Run r(frames);
        for (int h = 1; h <= 8; ++h) {
            sine(r.inL, frames, 225.0 * h, 0.3f / h, h * 0.7);
            sine(r.inR, frames, 225.0 * h, 0.3f / h, h * 0.7);
        }
        Change c = {0, snap(4095, 0, 1, lock != 0)};
        if (g_debug && lock) debug_peaks(n, r.inL, r.inR, frames, c.p);
        render(n, r, 64, 1, 1, &c, 1);
        Spectrum s(r.outL, (int)(SR * 0.8));
        if (lock) {
            double worst = 0;
            for (int h = 1; h <= 8; ++h) {
                double db, f = s.peak(220.0 * h, 40, &db), e = fabs(cents(f, 220.0 * h));
                if (g_debug) printf("     h%d %.2f Hz (want %.1f) %.2f dB\n", h, f, 220.0 * h, db);
                if (e > worst) worst = e;
            }
            snprintf(what, sizeof what, "harmonic %d: lock on, 225 Hz x 1..8 -> 220 x 1..8 (worst cents)", n);
            check(worst < 3, what, worst);
        } else {
            double f = s.peak(1567.98, 30, 0);
            snprintf(what, sizeof what, "harmonic %d: lock off, h7 1575 Hz snaps alone -> G6 1567.98 (cents)", n);
            check(fabs(cents(f, 1567.98)) < 3, what, cents(f, 1567.98));
        }
    }
}

static void test_stereo(int n) {
    char what[110];
    const int frames = (int)(SR * 3);
    Run r(frames);
    sine(r.inL, frames, 450, 0.5f);
    sine(r.inR, frames, 450, -0.5f);
    Change c = {0, snap(4095)};
    render(n, r, 64, 1, 1, &c, 1);
    const int a = (int)(SR * 0.6), b = (int)(SR * 2.8);
    double fl = zc_freq(r.outL, a, b);
    double sum = 0, ref = 0;
    for (int t = a; t < b; ++t) { double v = r.outL[t] + r.outR[t]; sum += v * v; ref += (double)r.outL[t] * r.outL[t]; }
    snprintf(what, sizeof what, "stereo %d: anti-phase L/R (L+R = 0) still snaps (cents)", n);
    check(fabs(cents(fl, 440)) < 1, what, cents(fl, 440));
    snprintf(what, sizeof what, "stereo %d: and stays anti-phase (L+R vs L, dB)", n);
    double db = 10 * log10(sum / ref + 1e-30);
    check(db < -60, what, db);

    // a different note on each side (resolvable in the shared analysis): each snaps, nothing leaks across
    Run d(frames);
    sine(d.inL, frames, 450, 0.5f);
    sine(d.inR, frames, 590, 0.5f);
    Change c2 = {0, snap(2741)};
    render(n, d, 64, 1, 1, &c2, 1);
    double f0 = zc_freq(d.outL, a, b), f1 = zc_freq(d.outR, a, b);
    snprintf(what, sizeof what, "stereo %d: L 450 / R 590 Hz, C major -> A4 / D5 (worst cents)", n);
    double e = fabs(cents(f0, 440)) > fabs(cents(f1, 587.330)) ? fabs(cents(f0, 440)) : fabs(cents(f1, 587.330));
    check(e < 1, what, e);
    Spectrum sl(d.outL, (int)(SR * 0.8));
    double dl, dx;
    sl.peak(440, 30, &dl);
    sl.peak(587.33, 30, &dx);
    snprintf(what, sizeof what, "stereo %d: R's note in L (dB below L's note)", n);
    check(dx - dl < -60, what, dx - dl);
}

static void test_hysteresis(int n) {
    char what[110];
    const int frames = (int)(SR * 4);
    Run r(frames);
    // a 5 Hz vibrato of +-0.1 semitone around the A / A# midpoint (452.9 Hz)
    double ph = 0;
    for (int t = 0; t < frames; ++t) {
        double m = 69.5 + 0.1 * sin(2 * M_PI * 5 * t / SR);
        ph += 2 * M_PI * 440 * pow(2, (m - 69) / 12) / SR;
        r.inL[t] = r.inR[t] = 0.5f * (float)sin(ph);
    }
    int blocks = frames / 64 + 1;
    int* notes = (int*)malloc(blocks * sizeof(int));
    Change c = {0, snap(4095)};
    render(n, r, 64, 1, 1, &c, 1, 7, notes);
    int changes = 0, last = -9999;
    for (int b = (int)(SR * 0.5 / 64); b < blocks - 1; ++b) {
        if (notes[b] == -9999) continue;
        if (last != -9999 && notes[b] != last) ++changes;
        last = notes[b];
    }
    free(notes);
    snprintf(what, sizeof what, "hysteresis %d: vibrato across the A/A# midpoint: note changes", n);
    check(changes == 0, what, changes);
}

static void test_glide(int n) {
    char what[110];
    const int frames = (int)(SR * 4);
    for (int g = 0; g < 2; ++g) {
        Run r(frames);
        sine(r.inL, frames, 450, 0.5f);
        sine(r.inR, frames, 450, 0.5f);
        const float glide = g ? 0.25f : 0.f;
        Change ch[2] = {{0, snap(1 << 9, 0, 1, true, glide)}, {(int)(SR * 2), snap(1 << 11, 0, 1, true, glide)}};
        render(n, r, 64, 1, 1, ch, 2);
        // a change starts reaching the output at once (the next frame's overlap) and is complete a latency later
        const int sw = (int)(SR * 2), at = sw + n;
        double before = zc_freq(r.outL, sw - (int)(SR * 0.6), sw - (int)(SR * 0.01));
        double soon = zc_freq(r.outL, at + (int)(SR * 0.08), at + (int)(SR * 0.12));
        double late = zc_freq(r.outL, at + (int)(SR * 1.2), at + (int)(SR * 1.9));
        if (g_debug && g)
            for (int t = sw - 960; t < sw + n + (int)(SR * 0.4); t += 960)
                printf("     t=%+.3f s  %.2f Hz\n", (t - sw) / SR, zc_freq(r.outL, t, t + 960));
        if (g) {
            // the glide rises smoothly: no 20 ms window more than 4 Hz below the one before (a blip = a phase slip; before
            // the shift-step correction: 21-27 Hz)
            double prev = 0, worst = 0;
            for (int t = sw; t < sw + n + (int)(SR * 0.8); t += 960) {
                double f = zc_freq(r.outL, t, t + 960);
                if (prev > 0 && prev - f > worst) worst = prev - f;
                prev = f;
            }
            snprintf(what, sizeof what, "glide %d: 0.25 s: smooth (largest drop between 20 ms windows, Hz)", n);
            check(worst < 4, what, worst);
        }
        if (g) {
            snprintf(what, sizeof what, "glide %d: 0.25 s: 100 ms after A -> B it is between (Hz)", n);
            check(soon > 450 && soon < 485, what, soon);
            snprintf(what, sizeof what, "glide %d: 0.25 s: then it arrives at B4 (cents)", n);
            check(fabs(cents(late, 493.883)) < 1, what, cents(late, 493.883));
        } else {
            snprintf(what, sizeof what, "glide %d: 0: on A4 before the change (cents)", n);
            check(fabs(cents(before, 440)) < 1, what, cents(before, 440));
            snprintf(what, sizeof what, "glide %d: 0: on B4 100 ms after it (cents)", n);
            check(fabs(cents(soon, 493.883)) < 3, what, cents(soon, 493.883));
        }
    }
}

static void test_robust(int n) {
    char what[110];
    const int frames = (int)(SR * 2);
    Change c = {0, snap(2741)};
    {
        Run r(frames);
        render(n, r, 64, 1, 1, &c, 1);
        double m = 0;
        for (int t = 0; t < frames; ++t) { double v = fabs(r.outL[t]) + fabs(r.outR[t]); if (!(v <= m)) m = v; }
        snprintf(what, sizeof what, "robust %d: silence in = silence out", n);
        check(m == 0, what, m);
    }
    {
        Run r(frames);
        Rng rng(5);
        for (int t = 0; t < frames; ++t) { r.inL[t] = rng.next(); r.inR[t] = rng.next(); }
        render(n, r, 64, 1, 1, &c, 1);
        if (g_debug) {
            void* mem = malloc(specsnap::Engine::bytes(n));
            specsnap::Engine e;
            e.init(mem, specsnap::shared_for(n));
            e.set_params(c.p);
            float* o = (float*)calloc(frames * 2, 4);
            for (int i = 0; i + 64 <= frames; i += 64) e.process(r.inL + i, r.inR + i, o, o + frames, 64, 1, 1);
            double st = 0, sw = 0, sd = 0;
            int cnt = e.peaks(), shifted = 0;
            for (int k = 0; k < cnt; ++k) {
                st += e.peak_list()[k].tau; sw += e.peak_list()[k].tw; sd += fabs(e.peak_list()[k].d);
                shifted += e.peak_list()[k].shift != 0;
            }
            printf("     noise: %d peaks, mean tau %.3f, mean tw %.3f, mean |d| %.3f, %d shifted\n", cnt, st / cnt,
                   sw / cnt, sd / cnt, shifted);
            free(o); free(mem);
        }
        double lv = 20 * log10(rms(r.outL, n * 2, frames) / rms(r.inL, n, frames - n));
        bool fin = true;
        for (int t = 0; t < frames; ++t) fin = fin && isfinite(r.outL[t]) && isfinite(r.outR[t]);
        snprintf(what, sizeof what, "robust %d: full-scale noise: finite, level kept (dB)", n);
        // 3 dB, a measured trade-off (2026-11-28, tools/sc_snap_material.py): the wider tonality gate that makes
        // polyphonic material snap (piano 0.54 -> 0.87 on-note) moves more noise peaks; was 1.5 dB with the tight gate
        check(fin && fabs(lv) < 3, what, lv);
    }
    {
        Run r(frames);
        for (int t = 0; t < frames; ++t) {
            r.inL[t] = (t / 100) % 2 ? 1.f : -1.f;      // 240 Hz square, full scale
            r.inR[t] = 0.7f;                            // DC
        }
        render(n, r, 64, 1, 1, &c, 1);
        bool fin = true;
        double pk = 0;
        for (int t = 0; t < frames; ++t) {
            fin = fin && isfinite(r.outL[t]) && isfinite(r.outR[t]);
            if (fabs(r.outL[t]) > pk) pk = fabs(r.outL[t]);
        }
        snprintf(what, sizeof what, "robust %d: full-scale square + DC: finite, bounded (peak)", n);
        check(fin && pk < 3, what, pk);
    }
    {
        Run r(frames), q(frames);
        sine(r.inL, frames, 450, 0.3f); sine(r.inL, frames, 590, 0.3f);
        Rng rng(9);
        for (int t = 0; t < frames; ++t) r.inR[t] = 0.2f * rng.next();
        memcpy(q.inL, r.inL, frames * 4); memcpy(q.inR, r.inR, frames * 4);
        render(n, r, 64, 1, 1, &c, 1);
        render(n, q, 0, 1, 1, &c, 1);
        snprintf(what, sizeof what, "robust %d: snapping, random block sizes = blocks of 64 (bitwise)", n);
        check(memcmp(q.outL, r.outL, frames * 4) == 0 && memcmp(q.outR, r.outR, frames * 4) == 0, what, 0);
    }
}

static Params snapT(int mask, float transients, float strength = 1) {
    Params p = snap(mask, 0, strength);
    p.transients = transients;
    return p;
}

// step 3: the percussive share bypasses the shifter
static void test_hpss(int n) {
    char what[110];
    const int frames = (int)(SR * 3);
    const int clicks[] = {(int)(SR * 0.75), (int)(SR * 1.25), (int)(SR * 1.75), (int)(SR * 2.25)};
    {
        // strength 0 with transients 1: both parts unshifted, so still the delayed input
        Run r(frames);
        Rng rng(4);
        for (int t = 0; t < frames; ++t) { r.inL[t] = 0.3f * rng.next(); r.inR[t] = 0.3f * rng.next(); }
        sine(r.inL, frames, 450, 0.3f);
        for (int c = 0; c < 4; ++c) r.inL[clicks[c]] += 0.9f;
        Change c = {0, snapT(4095, 1, 0)};
        render(n, r, 64, 1, 1, &c, 1);
        double e = max_err_delayed(r.outL, r.inL, frames, n);
        snprintf(what, sizeof what, "hpss %d: transients 1, strength 0 = input delayed", n);
        check(e < 1e-5, what, e);
    }
    double smear[2], peakc[2];
    for (int tr = 0; tr < 2; ++tr) {
        Run s(frames), o(frames);
        sine(s.inL, frames, 450, 0.3f); sine(s.inR, frames, 450, 0.3f);
        memcpy(o.inL, s.inL, frames * 4); memcpy(o.inR, s.inR, frames * 4);
        for (int c = 0; c < 4; ++c) { o.inL[clicks[c]] += 1.f; o.inR[clicks[c]] += 1.f; }
        Change c = {0, snapT(4095, tr ? 1.f : 0.f)};
        render(n, s, 64, 1, 1, &c, 1);
        render(n, o, 64, 1, 1, &c, 1);
        double in = 0, all = 0, pk = 0;
        for (int k = 0; k < 4; ++k) {
            const int at = clicks[k] + n;
            for (int t = at - n; t < at + n; ++t) {
                const double d = o.outL[t] - s.outL[t];
                all += d * d;
                if (t >= at - 48 && t <= at + 48) in += d * d;
                if (t == at && fabs(d) > pk) pk = fabs(d);
            }
        }
        smear[tr] = 10 * log10((all - in) / in + 1e-30);
        peakc[tr] = pk;
    }
    snprintf(what, sizeof what, "hpss %d: click smear (energy outside +-1 ms vs inside), transients 0 (dB)", n);
    check(true, what, smear[0]);
    snprintf(what, sizeof what, "hpss %d: transients 1: the click stays sharp (dB)", n);
    check(smear[1] < -20 && smear[1] < smear[0] - 10, what, smear[1]);
    snprintf(what, sizeof what, "hpss %d: transients 1: the click keeps its height (sample at the click)", n);
    check(fabs(peakc[1] - 1) < 0.1, what, peakc[1]);

    {
        // a held tone still snaps with transients up (the bypass is for what is percussive)
        double lvl, rip;
        double f = snapped_sine(n, 450, snapT(4095, 1), &lvl, &rip);
        snprintf(what, sizeof what, "hpss %d: transients 1: a held 450 Hz still snaps to 440 (cents)", n);
        check(fabs(cents(f, 440)) < 1, what, cents(f, 440));
        snprintf(what, sizeof what, "hpss %d: transients 1: its level (dB)", n);
        check(fabs(lvl) < 1, what, lvl);
    }
    {
        // a note after silence: the causal median first hears it as percussive (no history), so its first frames
        // pass at their own pitch, then it snaps; how long, and that it does by 250 ms
        Run r(frames);
        const int on = (int)SR;
        for (int t = on; t < frames; ++t) r.inL[t] = r.inR[t] = 0.4f * (float)sin(2 * M_PI * 450 * (t - on) / SR);
        Change c = {0, snapT(4095, 1)};
        render(n, r, 64, 1, 1, &c, 1);
        int snapped_at = -1;
        for (int t = on + n; t + 960 < frames; t += 240) {
            double f = zc_freq(r.outL, t, t + 960);
            if (snapped_at < 0 && fabs(cents(f, 440)) < 5) snapped_at = t;
            if (snapped_at >= 0 && fabs(cents(f, 440)) >= 5) snapped_at = -1;     // must stay
        }
        double ms = snapped_at < 0 ? 1e9 : 1000.0 * (snapped_at - on - n) / SR;
        snprintf(what, sizeof what, "hpss %d: transients 1: a new note snaps after (ms, natural pitch before)", n);
        check(ms < 250, what, ms);
        Change c0 = {0, snapT(4095, 0)};
        render(n, r, 64, 1, 1, &c0, 1);
        snapped_at = -1;
        for (int t = on + n; t + 960 < frames; t += 240) {
            double f = zc_freq(r.outL, t, t + 960);
            if (snapped_at < 0 && fabs(cents(f, 440)) < 5) snapped_at = t;
            if (snapped_at >= 0 && fabs(cents(f, 440)) >= 5) snapped_at = -1;
        }
        ms = snapped_at < 0 ? 1e9 : 1000.0 * (snapped_at - on - n) / SR;
        snprintf(what, sizeof what, "hpss %d: transients 0: the same note snaps after (ms)", n);
        check(ms < 100, what, ms);
    }
    {
        // the masks themselves: a steady tone frame vs a click frame
        void* mem = malloc(specsnap::Engine::bytes(n));
        specsnap::Engine e;
        e.init(mem, specsnap::shared_for(n));
        e.set_params(snapT(4095, 1));
        Run r(frames);
        sine(r.inL, frames, 450, 0.3f); sine(r.inR, frames, 450, 0.3f);
        const int ck = (int)(SR * 1.5);
        r.inL[ck] += 1.f; r.inR[ck] += 1.f;
        const int kb = (int)(450.0 * n / SR + 0.5);
        double tone = -1, clickmean = -1;
        for (int i = 0; i + 64 <= frames; i += 64) {
            e.process(r.inL + i, r.inR + i, r.outL + i, r.outR + i, 64, 1, 1);
            if (tone < 0 && i >= (int)SR && (i + 64) % (n / 4) == 0) tone = e.bypass()[kb];
            // the first hop whose frame has the click near its middle
            if (clickmean < 0 && i + 64 > ck + n / 2 && (i + 64) % (n / 4) == 0) {
                double s = 0;
                int cnt = 0;
                for (int k = n / 16; k < n / 2; ++k) { if (abs(k - kb) > 4) { s += e.bypass()[k]; ++cnt; } }
                clickmean = s / cnt;
            }
        }
        free(mem);
        snprintf(what, sizeof what, "hpss %d: mask: a held tone's bin is not bypassed (share)", n);
        check(tone >= 0 && tone < 0.05, what, tone);
        snprintf(what, sizeof what, "hpss %d: mask: a click frame is bypassed across the spectrum (mean share)", n);
        check(clickmean > 0.8, what, clickmean);
    }
    {
        Run r(frames), q(frames);
        Rng rng(8);
        for (int t = 0; t < frames; ++t) { r.inL[t] = 0.5f * rng.next(); r.inR[t] = 0.2f * rng.next(); }
        sine(r.inL, frames, 330, 0.3f);
        for (int c = 0; c < 4; ++c) r.inR[clicks[c]] = 1.f;
        memcpy(q.inL, r.inL, frames * 4); memcpy(q.inR, r.inR, frames * 4);
        Change c = {0, snapT(2741, 0.7f)};
        render(n, r, 64, 1, 1, &c, 1);
        render(n, q, 0, 1, 1, &c, 1);
        bool fin = true;
        for (int t = 0; t < frames; ++t) fin = fin && isfinite(r.outL[t]) && isfinite(r.outR[t]);
        snprintf(what, sizeof what, "hpss %d: noise + tone + clicks: finite; random blocks = 64 (bitwise)", n);
        check(fin && memcmp(q.outL, r.outL, frames * 4) == 0 && memcmp(q.outR, r.outR, frames * 4) == 0, what, 0);
        Run z(frames);
        render(n, z, 64, 1, 1, &c, 1);
        double m = 0;
        for (int t = 0; t < frames; ++t) m += fabs(z.outL[t]) + fabs(z.outR[t]);
        snprintf(what, sizeof what, "hpss %d: silence in = silence out", n);
        check(m == 0, what, m);
    }
}

// the instrument's extras: bass split, fine tune, spectral hold
static void test_extras(int n) {
    char what[110];
    {
        const int frames = (int)(SR * 3);
        Run r(frames);
        for (int c = 0; c < 2; ++c) {
            float* x = c ? r.inR : r.inL;
            sine(x, frames, 100, 0.3f);
            sine(x, frames, 450, 0.3f);
        }
        Params p = snap(2741);
        p.split = 200;
        Change c = {0, p};
        render(n, r, 64, 1, 1, &c, 1);
        Spectrum s(r.outL, (int)(SR * 0.8));
        double fb = s.peak(100, 40, 0), fm = s.peak(440, 40, 0);
        snprintf(what, sizeof what, "split %d: 200 Hz: the 100 Hz bass is left as played (cents)", n);
        check(fabs(cents(fb, 100)) < 1, what, cents(fb, 100));
        snprintf(what, sizeof what, "split %d: and 450 Hz above it still snaps to A4 (cents)", n);
        check(fabs(cents(fm, 440)) < 1, what, cents(fm, 440));
        Change c0 = {0, snap(2741)};
        render(n, r, 64, 1, 1, &c0, 1);
        Spectrum s0(r.outL, (int)(SR * 0.8));
        fb = s0.peak(98.0, 40, 0);
        snprintf(what, sizeof what, "split %d: off: the bass snaps too (100 -> G2 98.00, cents)", n);
        check(fabs(cents(fb, 97.999)) < 2, what, cents(fb, 97.999));
    }
    {
        Params p = snap(4095);
        p.tune = (float)cents(450, 440);
        double f = snapped_sine(n, 450, p);
        snprintf(what, sizeof what, "tune %d: +38.9 cents (A4 = 450): 450 Hz stays (cents)", n);
        check(fabs(cents(f, 450)) < 1, what, cents(f, 450));
        p.tune = -50;
        f = snapped_sine(n, 450, p);
        const double want = 466.164 * pow(2, -50 / 1200.0);
        snprintf(what, sizeof what, "tune %d: -50 cents: 450 Hz -> A#4 - 50 c = %.2f Hz (cents)", n, want);
        check(fabs(cents(f, want)) < 1, what, cents(f, want));
    }
    {
        // hold: 450 Hz (-> 440) frozen at 1 s; the input moves to 600 Hz at 1.5 s; let go at 23 s
        const int frames = (int)(SR * 26);
        const int on = (int)SR, sw = (int)(SR * 1.5), off = (int)(SR * 23);
        Run r(frames);
        double ph = 0;
        for (int t = 0; t < frames; ++t) {
            ph += 2 * M_PI * (t < sw ? 450 : 600) / SR;
            r.inL[t] = r.inR[t] = 0.4f * (float)sin(ph);
        }
        Params p = snap(4095), pf = snap(4095);
        pf.freeze = true;
        Change ch[3] = {{0, p}, {on, pf}, {off, p}};
        render(n, r, 64, 1, 1, ch, 3);
        const double before = rms(r.outL, (int)(SR * 0.5), on);
        double f1 = zc_freq(r.outL, (int)(SR * 2), (int)(SR * 4));
        double l1 = rms(r.outL, (int)(SR * 2), (int)(SR * 4)), l2 = rms(r.outL, (int)(SR * 20), (int)(SR * 22));
        double f2 = zc_freq(r.outL, (int)(SR * 20), (int)(SR * 22));
        double f3 = zc_freq(r.outL, off + n + (int)(SR * 0.3), frames);
        snprintf(what, sizeof what, "hold %d: frozen 440 rings on after the input moved to 600 Hz (cents)", n);
        check(fabs(cents(f1, 440)) < 1, what, cents(f1, 440));
        snprintf(what, sizeof what, "hold %d: its level vs before the freeze (dB)", n);
        check(fabs(20 * log10(l1 / before)) < 1.5, what, 20 * log10(l1 / before));
        snprintf(what, sizeof what, "hold %d: 20 s later: same pitch (cents), level drift (dB)", n);
        check(fabs(cents(f2, 440)) < 1 && fabs(20 * log10(l2 / l1)) < 0.5, what, 20 * log10(l2 / l1));
        Spectrum s(r.outL, (int)(SR * 5));
        double main, side = -300;
        s.peak(440, 30, &main);
        for (int sg = -1; sg <= 1; sg += 2) {
            double db;
            s.peak(440 + sg * SR / (n / 4), 3, &db);
            if (db > side) side = db;
        }
        snprintf(what, sizeof what, "hold %d: the held tone is clean (hop-rate sidebands, dB)", n);
        check(side - main < -40, what, side - main);
        snprintf(what, sizeof what, "hold %d: let go: live again, 600 -> D5 587.33 (cents)", n);
        check(fabs(cents(f3, 587.330)) < 1, what, cents(f3, 587.330));
        // the crossfade in: no sample jump bigger than the tone's own steepest step (x 1.5)
        double maxstep = 0;
        for (int t = on - 2400; t < on + n + 9600; ++t) {
            double d = fabs(r.outL[t] - r.outL[t - 1]);
            if (d > maxstep) maxstep = d;
        }
        const double tone = 0.4 * 2 * M_PI * 600 / SR;
        snprintf(what, sizeof what, "hold %d: into the hold without a click (largest step / the 600 Hz tone's)", n);
        check(maxstep < tone * 1.5, what, maxstep / tone);
    }
    {
        // a chord holds as a chord; hold on silence stays silent
        const int frames = (int)(SR * 4);
        Run r(frames);
        for (int c = 0; c < 2; ++c) { float* x = c ? r.inR : r.inL; sine(x, (int)(SR * 1.5), 450, 0.3f); sine(x, (int)(SR * 1.5), 590, 0.3f); }
        Params p = snap(145), pf = snap(145);
        pf.freeze = true;
        Change ch[2] = {{0, p}, {(int)SR, pf}};
        render(n, r, 64, 1, 1, ch, 2);
        Spectrum s(r.outL, (int)(SR * 2.4));
        double d1, d2;
        double f1 = s.peak(392, 40, &d1), f2 = s.peak(659.255, 40, &d2);
        snprintf(what, sizeof what, "hold %d: a held chord keeps both notes, input gone (worst cents)", n);
        double e = fabs(cents(f1, 392)) > fabs(cents(f2, 659.255)) ? fabs(cents(f1, 392)) : fabs(cents(f2, 659.255));
        check(e < 1 && d1 > -20 && d2 > -20, what, e);
        Run z(frames);
        render(n, z, 64, 1, 1, ch, 2);
        double m = 0;
        for (int t = 0; t < frames; ++t) m += fabs(z.outL[t]) + fabs(z.outR[t]);
        snprintf(what, sizeof what, "hold %d: holding silence = silence", n);
        check(m == 0, what, m);
    }
}

// a rough cost per hop (both channels): native = this PC, under qemu meaningless (CPU is measured on the module)
static void bench(int n) {
    const int frames = (int)(SR * 4);
    const char* names[] = {"noise", "harmonic tone"};
    for (int kind = 0; kind < 2; ++kind) {
        Run r(frames);
        Rng rng(3);
        for (int t = 0; t < frames; ++t) {
            if (kind == 0) { r.inL[t] = 0.5f * rng.next(); r.inR[t] = 0.5f * rng.next(); }
        }
        if (kind == 1) for (int h = 1; h <= 20; ++h) { sine(r.inL, frames, 110.0 * h, 0.3f / h); sine(r.inR, frames, 110.0 * h, 0.3f / h); }
        for (int tr = 0; tr < 2; ++tr) {
            Change c = {0, snapT(2741, tr ? 1.f : 0.f)};
            clock_t t0 = clock();
            render(n, r, 64, 1, 1, &c, 1);
            double us = 1e6 * (clock() - t0) / CLOCKS_PER_SEC / (frames / (n / 4.0));
            printf("info bench %d %-14s transients %d: %.1f us per hop (budget at 48 kHz: %.0f us per hop = a core)\n",
                   n, names[kind], tr, us, 1e6 * n / 4 / SR);
        }
    }
}

int main(int argc, char** argv) {
    if (!specsnap::init_shared()) { printf("FAIL init_shared\n"); return 1; }
    g_debug = getenv("SPECSNAP_DEBUG") != 0;
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
    printf("build: ARM NEON (pffft simd size %d)\n", pffft_simd_size());
#else
    printf("build: native (pffft simd size %d)\n", pffft_simd_size());
#endif
    const int ns = (int)(sizeof(specsnap::kSizes) / sizeof(int));
    for (int i = 0; i < ns; ++i) test_fft(specsnap::kSizes[i]);
    for (int i = 0; i < ns; ++i) {
        const int n = specsnap::kSizes[i];
        test_identity(n);
        test_snap(n);
        test_purity(n);
        test_chord(n);
        test_harmonic(n);
        test_stereo(n);
        test_hysteresis(n);
        test_glide(n);
        test_robust(n);
        test_hpss(n);
        test_extras(n);
    }
    for (int i = 0; i < ns; ++i) {
        const int n = specsnap::kSizes[i];
        printf("info memory %d: %u bytes per unit (RTAlloc)\n", n, (unsigned)specsnap::Engine::bytes(n));
    }
    if (argc > 1 && strcmp(argv[1], "--bench") == 0)
        for (int i = 0; i < ns; ++i) bench(specsnap::kSizes[i]);
    specsnap::destroy_shared();
    printf("%s: %d failed\n", g_fail ? "FAILED" : "PASSED", g_fail);
    return g_fail;
}
