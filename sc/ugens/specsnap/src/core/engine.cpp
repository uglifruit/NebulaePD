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
Shared g_shared[kNumSizes];

float* align_up(void* p) {
    uintptr_t u = (reinterpret_cast<uintptr_t>(p) + kAlign - 1) & ~(uintptr_t)(kAlign - 1);
    return reinterpret_cast<float*>(u);
}

size_t padded(int n) {      // floats per array, rounded up so every array starts aligned
    size_t per = kAlign / sizeof(float);
    return ((size_t)n + per - 1) / per * per;
}

const int kArrays = kChannels * 3 + 3;      // in, acc, dry per channel + buf, spec, work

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

size_t Engine::bytes(int n) { return kAlign + sizeof(float) * padded(n) * kArrays; }

void Engine::init(void* block, const Shared* sh) {
    sh_ = sh;
    n_ = sh->n;
    hop_ = n_ / kOverlap;
    pos_ = 0;
    dpos_ = 0;
    // periodic Hann squared, summed over 4x overlap = 1.5; the FFT pair scales by n
    scale_ = 1.0f / (n_ * 1.5f);
    float* p = align_up(block);
    size_t step = padded(n_);
    memset(p, 0, sizeof(float) * step * kArrays);
    for (int c = 0; c < kChannels; ++c) {
        in_[c] = p; p += step;
        acc_[c] = p; p += step;
        dry_[c] = p; p += step;
    }
    buf_ = p; p += step;
    spec_ = p; p += step;
    work_ = p;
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
        float* acc = acc_[c];
        for (int k = 0; k < n_; ++k)
            buf_[k] = in[k] * w[k];
        pffft_transform_ordered(sh_->fft, buf_, spec_, work_, PFFFT_FORWARD);
        frame(c, spec_);
        pffft_transform_ordered(sh_->fft, spec_, buf_, work_, PFFFT_BACKWARD);
        // the first hop samples were played: shift them out, then add this frame
        memmove(acc, acc + hop_, sizeof(float) * tail);
        memset(acc + tail, 0, sizeof(float) * hop_);
        const float s = scale_;
        for (int k = 0; k < n_; ++k)
            acc[k] += buf_[k] * w[k] * s;
        memmove(in, in + hop_, sizeof(float) * tail);
    }
}

void Engine::frame(int, float*) {}

}  // namespace specsnap
