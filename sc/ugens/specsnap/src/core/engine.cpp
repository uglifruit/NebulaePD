// SpecSnap core (see engine.h). MIT.
#include "engine.h"

#include <math.h>
#include <stdint.h>
#include <string.h>

#include "pffft.h"

namespace specsnap {

namespace {

const int kNumSizes = sizeof(kSizes) / sizeof(kSizes[0]);
const size_t kAlign = 64;
const float kPi = 3.14159265358979f;
const float kTwoPi = 6.28318530717959f;
Shared g_shared[kNumSizes];

// analysis constants (docs/SC_SNAP.md, "Step 2")
const float kFmin = 30.f;           // Hz: lower peaks are not moved
const float kRelFloor = 1e-7f;      // a peak's power vs the frame's loudest (-70 dB)
const float kAbsFloor = 1e-5f;      // amplitude of the quietest sine that counts as a peak (-100 dBFS)
const float kFundFloor = 1e-4f;     // power vs the loudest for a peak to be a harmonic-lock fundamental (-40 dB)
const int kMaxFund = 48;            // fundamentals considered for the harmonic lock
const float kHyst = 0.3f;           // semitones: a peak keeps its note unless another is this much closer
const int kHystAge = kOverlap;      // ... once its track is this many frames old (onset frames misjudge pitch)
const float kTrackTol = 0.03f;      // relative frequency window for matching a peak to last frame's
// tonality: for a sinusoid the phase-advance frequency and the magnitude peak (parabolic) agree; for a noise
// peak they don't. tau = 1 below kTonalLo bins of disagreement, 0 above kTonalHi. Non-tonal peaks aren't moved:
// moving noise peaks that don't persist adds overlapping frames incoherently (-3 dB) and only makes it warble
// (the thresholds and the harmonic-lock window are Params: tonal_lo, tonal_hi, lock_cents, lock_harm)
const float kTonalSmooth = 0.5f;    // per frame, towards this frame's tau
const float kShiftHyst = 0.6f;      // a region keeps its integer shift while within this of the exact one
const float kIdentityShare = 0.2f;  // a region moved by less than this share of its correction passes untouched

// HPSS (docs/SC_SNAP.md, "Step 3"): causal median filtering of the stereo power sum (Fitzgerald). Harmonic =
// each bin's median over the last ~150 ms of frames; percussive = the median over ~200 Hz of neighbouring bins in
// this frame; the bypass share = transients * P / (H + P) (a soft mask: p = 2 on magnitudes)
const int kMaxMedian = 33;
inline int median_frames(int n) { return n >= 4096 ? 7 : 9; }    // x hop = 150 / 96 ms at 48 kHz
inline int median_bins(int n) { return n >= 4096 ? 17 : 9; }     // x bin = 199 / 211 Hz

// four bins at a time for the time median: NEON on the module (GCC won't vectorise floats on ARMv7 NEON without
// fast-math, which flushes denormals), plain floats elsewhere; both give the same values (min/max are exact)
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
}  // namespace
}  // namespace specsnap
#include <arm_neon.h>
namespace specsnap {
namespace {
typedef float32x4_t V4;
inline V4 v4_load(const float* p) { return vld1q_f32(p); }
inline void v4_store(float* p, V4 v) { vst1q_f32(p, v); }
inline void v4_ce(V4& a, V4& b) { const V4 lo = vminq_f32(a, b); b = vmaxq_f32(a, b); a = lo; }
#else
struct V4 { float x[4]; };
inline V4 v4_load(const float* p) { V4 v; for (int i = 0; i < 4; ++i) v.x[i] = p[i]; return v; }
inline void v4_store(float* p, const V4& v) { for (int i = 0; i < 4; ++i) p[i] = v.x[i]; }
inline void v4_ce(V4& a, V4& b) {
    for (int i = 0; i < 4; ++i) {
        const float lo = a.x[i] < b.x[i] ? a.x[i] : b.x[i], hi = a.x[i] < b.x[i] ? b.x[i] : a.x[i];
        a.x[i] = lo;
        b.x[i] = hi;
    }
}
#endif

// the median of len (odd, <= 15) vectors, lane by lane: odd-even transposition sort, branchless
inline V4 v4_median(V4* a, int len) {
    for (int pass = 0; pass < len; ++pass)
        for (int i = pass & 1; i + 1 < len; i += 2)
            v4_ce(a[i], a[i + 1]);
    return a[len / 2];
}

// median of v[0..len) (len <= kMaxMedian, odd): insertion sort of a copy
inline float median_small(float* v, int len) {
    for (int i = 1; i < len; ++i) {
        const float x = v[i];
        int j = i - 1;
        while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; --j; }
        v[j + 1] = x;
    }
    return v[len / 2];
}

float* align_up(void* p) {
    uintptr_t u = (reinterpret_cast<uintptr_t>(p) + kAlign - 1) & ~(uintptr_t)(kAlign - 1);
    return reinterpret_cast<float*>(u);
}

size_t padded(size_t count, size_t elem) {      // bytes, rounded up to the alignment
    size_t b = count * elem;
    return (b + kAlign - 1) / kAlign * kAlign;
}

const int kArrays = kChannels * 8 + 4;      // in, acc, dry, spec, prev, oprev, frz, rot per channel + pow, buf, out, work
const int kFreezeHops = 4;                  // spectral hold crossfade, in hops (85 ms at 4096, 43 ms at 2048)

inline float princarg(float x) { return x - kTwoPi * floorf(x / kTwoPi + 0.5f); }

inline bool allowed(int mask, int pc) { return (mask >> (((pc % 12) + 12) % 12)) & 1; }

// frequency (bins) of the component in bin k (1 <= k < n/2) from its phase advance over one hop
inline float phase_freq(const float* cur, const float* prv, int k, float adv) {
    const float cr = cur[2 * k], ci = cur[2 * k + 1], pr = prv[2 * k], pi = prv[2 * k + 1];
    const float zr = cr * pr + ci * pi, zi = ci * pr - cr * pi;     // cur * conj(prev)
    return k + princarg(atan2f(zi, zr) - adv * k) / adv;
}

// bin k of an ordered real spectrum: [0] = DC, [1] = Nyquist, then (re, im) pairs
inline void get_bin(const float* s, int k, int half, float& re, float& im) {
    if (k == 0) { re = s[0]; im = 0.f; }
    else if (k == half) { re = s[1]; im = 0.f; }
    else { re = s[2 * k]; im = s[2 * k + 1]; }
}

}  // namespace

bool init_shared() {
    bool ok = true;
    for (int i = 0; i < kNumSizes; ++i) {
        Shared& s = g_shared[i];
        if (s.fft)
            continue;
        s.n = kSizes[i];
        s.fft = pffft_new_setup(s.n, PFFFT_REAL);
        s.window = static_cast<float*>(pffft_aligned_malloc(sizeof(float) * s.n));
        if (!s.fft || !s.window) {
            if (s.fft) pffft_destroy_setup(s.fft);
            if (s.window) pffft_aligned_free(s.window);
            s.fft = 0;
            s.window = 0;
            ok = false;
            continue;
        }
        for (int k = 0; k < s.n; ++k)
            s.window[k] = (float)(0.5 - 0.5 * cos(2.0 * M_PI * k / s.n));
    }
    return ok;
}

void destroy_shared() {
    for (int i = 0; i < kNumSizes; ++i) {
        Shared& s = g_shared[i];
        if (s.fft) pffft_destroy_setup(s.fft);
        if (s.window) pffft_aligned_free(s.window);
        s.fft = 0;
        s.window = 0;
    }
}

const Shared* shared_for(int n) {
    for (int i = 0; i < kNumSizes; ++i)
        if (g_shared[i].n == n && g_shared[i].fft)
            return &g_shared[i];
    return 0;
}

size_t Engine::bytes(int n) {
    const size_t peaks = n / 4;
    const size_t bins = n / 2 + 1;
    return kAlign + kArrays * padded(n, sizeof(float)) + padded(peaks, sizeof(Peak)) +
           2 * padded(peaks, sizeof(Track)) + median_frames(n) * padded(bins, sizeof(float)) +
           padded(bins, sizeof(float));
}

void Engine::init(void* block, const Shared* sh) {
    sh_ = sh;
    p_ = Params();
    n_ = sh->n;
    hop_ = n_ / kOverlap;
    pos_ = 0;
    dpos_ = 0;
    maxpk_ = n_ / 4;
    npk_ = 0;
    ntr_ = 0;
    // periodic Hann squared, summed over 4x overlap = 1.5; the FFT pair scales by n
    scale_ = 1.0f / (n_ * 1.5f);
    char* p = reinterpret_cast<char*>(align_up(block));
    char* start = p;
    const size_t arr = padded(n_, sizeof(float));
    float** arrays[kArrays] = {&in_[0], &acc_[0], &dry_[0], &spec_[0], &prev_[0], &oprev_[0], &frz_[0], &rot_[0],
                               &in_[1], &acc_[1], &dry_[1], &spec_[1], &prev_[1], &oprev_[1], &frz_[1], &rot_[1],
                               &pow_, &buf_, &out_, &work_};
    for (int i = 0; i < kArrays; ++i) {
        *arrays[i] = reinterpret_cast<float*>(p);
        p += arr;
    }
    pk_ = reinterpret_cast<Peak*>(p);
    p += padded(maxpk_, sizeof(Peak));
    tr_ = reinterpret_cast<Track*>(p);
    p += padded(maxpk_, sizeof(Track));
    trn_ = reinterpret_cast<Track*>(p);
    p += padded(maxpk_, sizeof(Track));
    hT_ = median_frames(n_);
    hF_ = median_bins(n_);
    hK_ = (int)(padded(n_ / 2 + 1, sizeof(float)) / sizeof(float));
    hpos_ = 0;
    hon_ = false;
    hist_ = reinterpret_cast<float*>(p);
    p += hT_ * padded(n_ / 2 + 1, sizeof(float));
    byp_ = reinterpret_cast<float*>(p);
    p += padded(n_ / 2 + 1, sizeof(float));
    fgain_ = 0.f;
    held_ = false;
    capture_ = false;
    memset(start, 0, p - start);
}

void Engine::process(const float* inL, const float* inR, float* outL, float* outR, int frames, float mix0,
                     float mix1) {
    const float dmix = frames > 0 ? (mix1 - mix0) / frames : 0.f;
    float mix = mix0;
    const int tail = n_ - hop_;
    for (int i = 0; i < frames; ++i) {
        const float xl = inL[i], xr = inR[i];
        // wet: the frame already finished for this position; dry: the same delay (n)
        const float wl = acc_[0][pos_], wr = acc_[1][pos_];
        const float dl = dry_[0][dpos_], dr = dry_[1][dpos_];
        dry_[0][dpos_] = xl;
        dry_[1][dpos_] = xr;
        if (++dpos_ == n_) dpos_ = 0;
        in_[0][tail + pos_] = xl;
        in_[1][tail + pos_] = xr;
        mix += dmix;
        outL[i] = dl + mix * (wl - dl);
        outR[i] = dr + mix * (wr - dr);
        if (++pos_ == hop_) {
            hop();
            pos_ = 0;
        }
    }
}

void Engine::hop() {
    const float* w = sh_->window;
    const int tail = n_ - hop_;
    for (int c = 0; c < kChannels; ++c) {
        float* in = in_[c];
        for (int k = 0; k < n_; ++k)
            buf_[k] = in[k] * w[k];
        pffft_transform_ordered(sh_->fft, buf_, spec_[c], work_, PFFFT_FORWARD);
        memmove(in, in + hop_, sizeof(float) * tail);
    }
    analyse();
    // spectral hold: capture on the way in (once), ramp the crossfade, let go once fully live again
    const float target = p_.freeze ? 1.f : 0.f;
    capture_ = p_.freeze && !held_;
    if (capture_) held_ = true;
    if (fgain_ < target) fgain_ = fgain_ + 1.f / kFreezeHops > target ? target : fgain_ + 1.f / kFreezeHops;
    else if (fgain_ > target) fgain_ = fgain_ - 1.f / kFreezeHops < target ? target : fgain_ - 1.f / kFreezeHops;
    if (!p_.freeze && fgain_ <= 0.f) held_ = false;
    const float s = scale_;
    for (int c = 0; c < kChannels; ++c) {
        float* acc = acc_[c];
        synthesise(spec_[c], out_);
        hold(c);
        pffft_transform_ordered(sh_->fft, out_, buf_, work_, PFFFT_BACKWARD);
        // the first hop samples were played: shift them out, then add this frame
        memmove(acc, acc + hop_, sizeof(float) * tail);
        memset(acc + tail, 0, sizeof(float) * hop_);
        for (int k = 0; k < n_; ++k)
            acc[k] += buf_[k] * w[k] * s;
        // this frame's input spectrum is the next frame's "previous"
        float* t = prev_[c];
        prev_[c] = spec_[c];
        spec_[c] = t;
    }
}

void Engine::analyse() {
    const int half = n_ / 2;
    const float sr = p_.sr > 0 ? p_.sr : 48000.f;
    const float binhz = sr / n_;
    const float adv = kTwoPi * hop_ / n_;          // expected phase advance per bin per hop
    const float* L = spec_[0];
    const float* R = spec_[1];

    // power of the stereo sum (|L|^2 + |R|^2: anti-phase content still counts)
    float maxp = 0.f;
    for (int k = 0; k <= half; ++k) {
        float lr, li, rr, ri;
        get_bin(L, k, half, lr, li);
        get_bin(R, k, half, rr, ri);
        const float pw = lr * lr + li * li + rr * rr + ri * ri;
        pow_[k] = pw;
        if (pw > maxp) maxp = pw;
    }
    hpss();
    const float a = kAbsFloor * n_ / 4;
    float thr = maxp * kRelFloor;
    if (thr < a * a) thr = a * a;

    // peaks: local maxima over +-2 bins whose phase advance says they are a component here (a leakage sidelobe
    // of a stronger neighbour reports that neighbour's frequency, more than a bin away, and is skipped)
    int kmin = (int)ceilf(kFmin / binhz);
    if (kmin < 2) kmin = 2;
    const int kmax = half - 3;
    int np = 0;
    for (int k = kmin; k <= kmax && np < maxpk_; ++k) {
        const float pw = pow_[k];
        if (!(pw > thr && pw > pow_[k - 1] && pw >= pow_[k + 1] && pw > pow_[k - 2] && pw >= pow_[k + 2]))
            continue;
        // frequency from the louder channel's phase advance since the last frame
        const float* cur = (L[2 * k] * L[2 * k] + L[2 * k + 1] * L[2 * k + 1] >=
                            R[2 * k] * R[2 * k] + R[2 * k + 1] * R[2 * k + 1]) ? L : R;
        const float* prv = cur == L ? prev_[0] : prev_[1];
        const float cr = cur[2 * k], ci = cur[2 * k + 1], pr = prv[2 * k], pi = prv[2 * k + 1];
        const float pp = pr * pr + pi * pi;
        // the magnitude estimate: parabolic interpolation of the log power
        const float l0 = logf(pow_[k - 1] + 1e-30f), l1 = logf(pw + 1e-30f), l2 = logf(pow_[k + 1] + 1e-30f);
        const float den = l0 - 2 * l1 + l2;
        const float parab = k + (den < 0 ? 0.5f * (l0 - l2) / den : 0.f);
        float omega, tau = 1.f;
        if (pp > (cr * cr + ci * ci) * 1e-4f) {
            omega = phase_freq(cur, prv, k, adv);
            if (fabsf(omega - k) > 1.f)
                continue;
            // a sinusoid's main lobe: both neighbours report its frequency too, and so does the magnitude shape
            float dis = fabsf(omega - parab);
            for (int b = k - 1; b <= k + 1; b += 2) {
                const float qq = prv[2 * b] * prv[2 * b] + prv[2 * b + 1] * prv[2 * b + 1];
                const float cc = cur[2 * b] * cur[2 * b] + cur[2 * b + 1] * cur[2 * b + 1];
                if (qq > cc * 1e-4f) {
                    const float e = fabsf(phase_freq(cur, prv, b, adv) - omega);
                    if (e > dis) dis = e;
                }
            }
            const float lo = p_.tonal_lo, hi = p_.tonal_hi > p_.tonal_lo ? p_.tonal_hi : p_.tonal_lo + 1e-3f;
            tau = dis <= lo ? 1.f : (dis >= hi ? 0.f : (hi - dis) / (hi - lo));
        } else {
            omega = parab;      // an onset (nothing here last frame)
        }
        Peak& q = pk_[np++];
        q.bin = k;
        q.omega = omega;
        q.power = pw;
        q.tau = tau;
    }
    npk_ = np;

    // regions: each peak owns the bins down to the quietest bin between it and its neighbours
    for (int i = 0; i < np; ++i) {
        if (i == 0) pk_[i].lo = 0;
        if (i + 1 < np) {
            int b = pk_[i].bin + 1;
            for (int k = b + 1; k < pk_[i + 1].bin; ++k)
                if (pow_[k] < pow_[b]) b = k;
            pk_[i].hi = b - 1;
            pk_[i + 1].lo = b;
            if (pk_[i].hi < pk_[i].bin) { pk_[i].hi = pk_[i].bin; pk_[i + 1].lo = pk_[i].bin + 1; }
        } else {
            pk_[i].hi = half;
        }
    }

    // notes, continuity, shifts
    const float alpha = p_.glide > 0 ? 1.f - expf(-(float)hop_ / sr / p_.glide) : 1.f;
    const int mask = p_.mask & 4095;
    const int root = ((p_.root % 12) + 12) % 12;
    const float strength = p_.strength < 0 ? 0.f : (p_.strength > 1 ? 1.f : p_.strength);
    int fund[kMaxFund];
    int nfund = 0;
    int j = 0;      // two-pointer into last frame's tracks (both ascending)
    for (int i = 0; i < np; ++i) {
        Peak& q = pk_[i];
        const float f = q.omega * binhz;
        const float m = 69.f + 12.f * log2f(f / 440.f) - p_.tune * 0.01f;
        const bool below = f < p_.split;      // the bass split: left as played (its harmonics lock to it)

        const Track* t = 0;
        while (j + 1 < ntr_ && tr_[j + 1].omega <= q.omega) ++j;
        const float tol = q.omega * kTrackTol > 1.f ? q.omega * kTrackTol : 1.f;
        for (int c = j; c <= j + 1 && c < ntr_; ++c)
            if (fabsf(tr_[c].omega - q.omega) <= tol && (!t || fabsf(tr_[c].omega - q.omega) < fabsf(t->omega - q.omega)))
                t = &tr_[c];

        // stability: a real partial holds its frequency from frame to frame; a noise peak wanders. The age only
        // counts frames in which the track held (within max(stab_bins, stab_rel * omega): room for vibrato)
        // The weight sw only rises once the track has held for stab_frames frames in a row (in dense noise some
        // earlier peak is often within the window by chance, ~27 % of frames, but rarely twice running), then by
        // half per frame; it falls by a third per frame when not held, so a real partial survives a glitch.
        {
            const float tol2 = p_.stab_bins > p_.stab_rel * q.omega ? p_.stab_bins : p_.stab_rel * q.omega;
            const bool held = t && fabsf(q.omega - t->omega) <= tol2;
            q.age = held ? t->age + 1 : 0;
            if (p_.stab_frames <= 0) {
                q.sw = 1.f;
            } else {
                const float prev = t ? t->sw : 0.f;
                const float w = q.age >= p_.stab_frames ? prev + 0.5f : prev - 0.34f;
                q.sw = w < 0.f ? 0.f : (w > 1.f ? 1.f : w);
            }
        }
        q.tw = t ? t->tw + (q.tau - t->tw) * kTonalSmooth : q.tau;

        bool locked = false;
        if (p_.harmonic) {
            // the best-matching fundamental, not the loudest: in a mix E4 is E3's 2nd harmonic (0 c) and the
            // bass C2's 5th (-14 c); the louder bass won, and E4 kept the bass's correction (stayed on E under a
            // change to minor). Score = the cents error plus 2 c per harmonic number (lower h wins a near tie)
            int best = -1;
            float bestScore = 1e9f;
            for (int u = 0; u < nfund; ++u) {
                const Peak& g = pk_[fund[u]];
                const float h = q.omega / g.omega;
                const int hr = (int)floorf(h + 0.5f);
                if (hr < 2 || hr > p_.lock_harm) continue;
                const float err = fabsf(1200.f * log2f(h / hr));
                if (err > p_.lock_cents) continue;
                const float sc = err + 2.f * hr;
                if (sc < bestScore) { bestScore = sc; best = fund[u]; }
            }
            if (best >= 0) {
                q.d = pk_[best].d;
                q.note = kNoNote;
                // a harmonic of a tonal fundamental is real even if a neighbour blurs its own estimate
                if (p_.lock_raise && pk_[best].tw > q.tw) q.tw = pk_[best].tw;
                if (pk_[best].sw > q.sw) q.sw = pk_[best].sw;   // and stable with it (vibrato on high harmonics)
                locked = true;
            }
        }
        if (!locked) {
            int note = kNoNote;
            if (mask) {
                const float rel = m - root;
                const int c0 = (int)floorf(rel + 0.5f);
                float bestd = 1e9f;
                for (int n = c0 - 7; n <= c0 + 7; ++n)
                    if (allowed(mask, n) && fabsf(n - rel) < bestd) { bestd = fabsf(n - rel); note = n + root; }
                // hysteresis: keep last frame's note unless the new one is clearly closer (not at onsets, whose
                // first frames are partly empty and misjudge the pitch)
                if (t && t->age >= kHystAge && t->note != kNoNote && note != kNoNote && t->note != note &&
                    allowed(mask, t->note - root) && fabsf(m - t->note) <= fabsf(m - note) + kHyst)
                    note = t->note;
            }
            if (below) note = kNoNote;
            const float target = note == kNoNote ? 0.f : (float)note - m;
            q.d = (t && alpha < 1.f) ? t->d + (target - t->d) * alpha : target;
            q.note = note;
            // only tonal peaks are fundamentals: in noise nearly every peak sits near a harmonic of another
            if (nfund < kMaxFund && q.power >= maxp * kFundFloor && q.tw >= p_.fund_tw) fund[nfund++] = i;
        }

        // the move: exact frequency through the phase rotation, the bins by a whole number (kept while it is
        // close enough, so a correction near x.5 bins doesn't flap). When the whole-bin shift steps, the in-frame
        // frequency jumps a bin: the rotation is corrected by pi per bin, which lines the new frame up with the
        // older ones at its centre (n/2 into the frame; measured best of 0..1.25 pi, docs/SC_SNAP.md), else the
        // overlap-add slips phase by up to pi, heard as a blip during glides
        // The share of the move = tonality x stability (strength scales it after). Below kIdentityShare the
        // region passes as an exact identity: no shift, no rotation. A region that is barely moved but rotated
        // by a phase inherited from whatever track it matched adds up out of phase with its neighbouring frames:
        // that, not the moves, cost white noise 1-3 dB (and 1.6 dB more mixed with the transient bypass)
        const float share = q.tw * q.sw;
        if (share < kIdentityShare) {
            q.shift = 0;
            q.theta = 0.f;
        } else {
            const float ratio = exp2f(strength * share * q.d / 12.f);
            const float delta = q.omega * (ratio - 1.f);        // bins
            int shift = (int)floorf(delta + 0.5f);
            if (t && fabsf(delta - t->shift) <= kShiftHyst) shift = t->shift;
            q.shift = shift;
            float theta = (t ? t->theta : 0.f) + adv * delta;
            if (t && shift != t->shift) theta -= kPi * (float)(shift - t->shift);
            q.theta = princarg(theta);
        }
        q.rc = cosf(q.theta);
        q.rs = sinf(q.theta);

        Track& nt = trn_[i];
        nt.omega = q.omega;
        nt.d = q.d;
        nt.theta = q.theta;
        nt.tw = q.tw;
        nt.note = q.note;
        nt.shift = q.shift;
        nt.age = q.age;
        nt.sw = q.sw;
    }
    Track* tmp = tr_;
    tr_ = trn_;
    trn_ = tmp;
    ntr_ = np;
}

void Engine::hpss() {
    const int half = n_ / 2;
    // the history is kept every hop, so turning transients up works at once
    memcpy(hist_ + hpos_ * hK_, pow_, sizeof(float) * (half + 1));
    hpos_ = (hpos_ + 1) % hT_;
    const float t = p_.transients < 0 ? 0.f : (p_.transients > 1 ? 1.f : p_.transients);
    hon_ = t > 0.f;
    if (!hon_)
        return;
    // harmonic: each bin's median over the last hT_ frames, four bins at a time, into buf_ (free during analysis;
    // the history rows are padded to 16 floats, so the last group reads padding, never past the block)
    V4 col[15];
    for (int k0 = 0; k0 <= half; k0 += 4) {
        for (int f = 0; f < hT_; ++f) col[f] = v4_load(hist_ + f * hK_ + k0);
        v4_store(buf_ + k0, v4_median(col, hT_));
    }
    // percussive: a sliding sorted window of hF_ bins (edges repeat the end bins), one insert + one remove per bin
    const int r = hF_ / 2;
    float win[kMaxMedian];
    for (int i = -r; i <= r; ++i) win[i + r] = pow_[i < 0 ? 0 : (i > half ? half : i)];
    median_small(win, hF_);         // sorts win
    for (int k = 0; k <= half; ++k) {
        if (k > 0) {
            const int out_i = k - 1 - r, in_i = k + r;
            const float old = pow_[out_i < 0 ? 0 : out_i];
            const float nw = pow_[in_i > half ? half : in_i];
            int j = 0;
            while (j < hF_ - 1 && win[j] != old) ++j;      // remove old (present: it was inserted)
            for (; j < hF_ - 1; ++j) win[j] = win[j + 1];
            j = hF_ - 2;
            while (j >= 0 && win[j] > nw) { win[j + 1] = win[j]; --j; }
            win[j + 1] = nw;
        }
        const float pc = win[r];
        const float h = buf_[k];
        const float sum = h + pc;
        byp_[k] = sum > 1e-30f ? t * pc / sum : 0.f;
    }
}

// spectral hold, per channel, on the live output spectrum `out_`: at the capture the held spectrum is this frame and
// each bin's rotation per hop is its phase advance from the previous live frame (so every partial keeps ringing at
// its own, snapped, frequency); then out = (1 - g) live + g held
void Engine::hold(int c) {
    const int half = n_ / 2;
    float* o = out_;
    float* op = oprev_[c];
    float* fz = frz_[c];
    float* rt = rot_[c];
    if (capture_) {
        const float adv = kTwoPi * hop_ / n_;
        rt[0] = (o[0] * op[0] < 0.f) ? -1.f : 1.f;              // DC and Nyquist stay real
        rt[1] = (o[1] * op[1] < 0.f) ? -1.f : 1.f;
        for (int k = 1; k < half; ++k) {
            const float cr = o[2 * k], ci = o[2 * k + 1], pr = op[2 * k], pi = op[2 * k + 1];
            float zr = cr * pr + ci * pi, zi = ci * pr - cr * pi;  // cur * conj(prev)
            const float m = sqrtf(zr * zr + zi * zi);
            if (m > 1e-20f) { zr /= m; zi /= m; }
            else { zr = cosf(adv * k); zi = sinf(adv * k); }       // nothing there last frame: the bin's own advance
            rt[2 * k] = zr;
            rt[2 * k + 1] = zi;
        }
        memcpy(fz, o, sizeof(float) * n_);
    } else if (held_) {
        fz[0] *= rt[0];
        fz[1] *= rt[1];
        for (int k = 1; k < half; ++k) {
            const float a = fz[2 * k], b = fz[2 * k + 1], r = rt[2 * k], i = rt[2 * k + 1];
            fz[2 * k] = a * r - b * i;
            fz[2 * k + 1] = a * i + b * r;
        }
    }
    memcpy(op, o, sizeof(float) * n_);     // the live frame, for the next capture
    if (held_ && fgain_ > 0.f) {
        const float g = fgain_, l = 1.f - fgain_;
        for (int k = 0; k < n_; ++k) o[k] = l * o[k] + g * fz[k];
    }
}

void Engine::synthesise(const float* spec, float* out) const {
    const int half = n_ / 2;
    if (npk_ == 0) {
        memcpy(out, spec, sizeof(float) * n_);
        return;
    }
    memset(out, 0, sizeof(float) * n_);
    // the shifted part: each region, less its percussive share
    for (int i = 0; i < npk_; ++i) {
        const Peak& q = pk_[i];
        const float rc = q.rc, rs = q.rs;
        int lo = q.lo, hi = q.hi;
        if (lo + q.shift < 0) lo = -q.shift;
        if (hi + q.shift > half) hi = half - q.shift;
        for (int k = lo; k <= hi; ++k) {
            float re, im;
            get_bin(spec, k, half, re, im);
            if (hon_) {
                const float g = 1.f - byp_[k];
                re *= g;
                im *= g;
            }
            const float yr = re * rc - im * rs, yi = re * rs + im * rc;
            const int k2 = k + q.shift;
            if (k2 == 0) out[0] += yr;
            else if (k2 == half) out[1] += yr;
            else { out[2 * k2] += yr; out[2 * k2 + 1] += yi; }
        }
    }
    // the percussive share bypasses the shifter: in place, unrotated
    if (hon_) {
        out[0] += byp_[0] * spec[0];
        out[1] += byp_[half] * spec[1];
        for (int k = 1; k < half; ++k) {
            out[2 * k] += byp_[k] * spec[2 * k];
            out[2 * k + 1] += byp_[k] * spec[2 * k + 1];
        }
    }
}

}  // namespace specsnap
