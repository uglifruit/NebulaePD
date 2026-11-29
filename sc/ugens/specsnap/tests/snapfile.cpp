// snapfile: run the SpecSnap core over a WAV file (offline analysis of real material, tools/sc_snap_material.py).
//   snapfile in.wav out.wav [key=value ...]
// keys: n (2048/4096), mask, root, strength, glide, harmonic (0/1), transients, split, tune, mix,
//       and the analysis constants for experiments: lock_cents, lock_harm, tonal_lo, tonal_hi (see engine.h)
// Reads PCM 16/24/32-bit or float 32 (mono or stereo; mono is used for both sides), writes float 32 stereo.
// The output is aligned: the engine's latency is removed.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "engine.h"

struct Wav {
    int ch, sr, frames;
    float* data;    // interleaved
};

static unsigned rd32(const unsigned char* p) { return p[0] | (p[1] << 8) | (p[2] << 16) | ((unsigned)p[3] << 24); }
static unsigned rd16(const unsigned char* p) { return p[0] | (p[1] << 8); }

static bool read_wav(const char* path, Wav& w) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    unsigned char* b = (unsigned char*)malloc(size);
    if (fread(b, 1, size, f) != (size_t)size) { fclose(f); return false; }
    fclose(f);
    if (size < 12 || memcmp(b, "RIFF", 4) || memcmp(b + 8, "WAVE", 4)) return false;
    int fmt = 0, bits = 0;
    long i = 12;
    w.data = 0;
    while (i + 8 <= size) {
        unsigned len = rd32(b + i + 4);
        const unsigned char* c = b + i + 8;
        if (!memcmp(b + i, "fmt ", 4)) {
            fmt = rd16(c); w.ch = rd16(c + 2); w.sr = rd32(c + 4); bits = rd16(c + 14);
            if (fmt == 0xFFFE) fmt = rd16(c + 24);
        } else if (!memcmp(b + i, "data", 4)) {
            if (len > (unsigned)(size - i - 8)) len = size - i - 8;
            int bps = bits / 8;
            w.frames = len / (bps * w.ch);
            w.data = (float*)malloc(sizeof(float) * w.frames * w.ch);
            for (long k = 0; k < (long)w.frames * w.ch; ++k) {
                const unsigned char* s = c + k * bps;
                float v = 0;
                if (fmt == 3 && bits == 32) memcpy(&v, s, 4);
                else if (bits == 16) v = (short)rd16(s) / 32768.f;
                else if (bits == 24) v = ((int)((s[0] << 8) | (s[1] << 16) | ((unsigned)s[2] << 24)) >> 8) / 8388608.f;
                else if (bits == 32) v = (int)rd32(s) / 2147483648.f;
                w.data[k] = v;
            }
        }
        i += 8 + len + (len & 1);
    }
    free(b);
    return w.data != 0 && (w.ch == 1 || w.ch == 2);
}

static void put32(FILE* f, unsigned v) { fwrite(&v, 4, 1, f); }
static void put16(FILE* f, unsigned short v) { fwrite(&v, 2, 1, f); }

static void write_wav(const char* path, const float* l, const float* r, int frames, int sr) {
    FILE* f = fopen(path, "wb");
    fwrite("RIFF", 1, 4, f); put32(f, 36 + frames * 8); fwrite("WAVEfmt ", 1, 8, f);
    put32(f, 16); put16(f, 3); put16(f, 2); put32(f, sr); put32(f, sr * 8); put16(f, 8); put16(f, 32);
    fwrite("data", 1, 4, f); put32(f, frames * 8);
    for (int t = 0; t < frames; ++t) { fwrite(&l[t], 4, 1, f); fwrite(&r[t], 4, 1, f); }
    fclose(f);
}

int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "snapfile in.wav out.wav [key=value ...]\n"); return 2; }
    Wav w;
    if (!read_wav(argv[1], w)) { fprintf(stderr, "can't read %s\n", argv[1]); return 1; }
    specsnap::init_shared();
    specsnap::Params p;
    p.strength = 1;
    p.sr = (float)w.sr;
    int n = 4096;
    float mix = 1;
    for (int a = 3; a < argc; ++a) {
        const char* eq = strchr(argv[a], '=');
        if (!eq) continue;
        const float v = (float)atof(eq + 1);
        const size_t k = eq - argv[a];
#define KEY(s) (k == strlen(s) && !strncmp(argv[a], s, k))
        if (KEY("n")) n = (int)v;
        else if (KEY("mask")) p.mask = (int)v;
        else if (KEY("root")) p.root = (int)v;
        else if (KEY("strength")) p.strength = v;
        else if (KEY("glide")) p.glide = v;
        else if (KEY("harmonic")) p.harmonic = v > 0.5f;
        else if (KEY("transients")) p.transients = v;
        else if (KEY("split")) p.split = v;
        else if (KEY("tune")) p.tune = v;
        else if (KEY("mix")) mix = v;
        else if (KEY("lock_cents")) p.lock_cents = v;
        else if (KEY("lock_harm")) p.lock_harm = (int)v;
        else if (KEY("tonal_lo")) p.tonal_lo = v;
        else if (KEY("tonal_hi")) p.tonal_hi = v;
        else if (KEY("stab_bins")) p.stab_bins = v;
        else if (KEY("stab_rel")) p.stab_rel = v;
        else if (KEY("stab_frames")) p.stab_frames = (int)v;
        else if (KEY("fund_tw")) p.fund_tw = v;
        else if (KEY("lock_raise")) p.lock_raise = v > 0.5f;
        else { fprintf(stderr, "unknown key %s\n", argv[a]); return 2; }
    }
    const specsnap::Shared* sh = specsnap::shared_for(n);
    if (!sh) { fprintf(stderr, "n must be 2048 or 4096\n"); return 2; }
    const int total = w.frames + n;
    float *L = (float*)calloc(total, 4), *R = (float*)calloc(total, 4);
    float *oL = (float*)calloc(total, 4), *oR = (float*)calloc(total, 4);
    for (int t = 0; t < w.frames; ++t) {
        L[t] = w.data[t * w.ch];
        R[t] = w.data[t * w.ch + (w.ch - 1)];
    }
    void* mem = malloc(specsnap::Engine::bytes(n));
    specsnap::Engine e;
    e.init(mem, sh);
    e.set_params(p);
    for (int i = 0; i < total; i += 64) {
        const int len = total - i < 64 ? total - i : 64;
        e.process(L + i, R + i, oL + i, oR + i, len, mix, mix);
    }
    write_wav(argv[2], oL + n, oR + n, w.frames, w.sr);
    printf("%s: %d frames at %d Hz, %d ch -> %s\n", argv[1], w.frames, w.sr, w.ch, argv[2]);
    return 0;
}
