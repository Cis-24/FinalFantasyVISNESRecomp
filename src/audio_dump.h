/* Diagnostics for tools/ff6/compare_audio.py: with FF6_AUDIO_DUMP=<file> set, write every sample the S-DSP puts out, as raw
 * 16-bit stereo at its own rate (about 32040 Hz), before the host's resampler. Without it nothing happens.
 *
 * The runtime drops samples when its output ring is full, which happens as soon as a run is faster than the sound device.
 * So this takes them out after every frame; the device then gets silence. Only for runs nobody listens to. */
#ifndef FF6_AUDIO_DUMP_H
#define FF6_AUDIO_DUMP_H

#include <stdio.h>
#include <stdlib.h>

#include "common_rtl.h"
#include "snes/apu.h"
#include "snes/dsp.h"
#include "snes/snes.h"

/* Call after every frame. */
static void AudioDumpFrame(void)
{
    static FILE *f;
    static int init, started;
    static uint32_t next;
    static int16_t part[DSP_SAMPLE_RING * 2];
    if (!init) {
        init = 1;
        const char *path = getenv("FF6_AUDIO_DUMP");
        if (path && path[0] && !(f = fopen(path, "wb"))) fprintf(stderr, "[audio_dump] cannot write '%s'\n", path);
    }
    if (!f || !g_snes || !g_snes->apu) return;
    RtlApuLock();
    Dsp *dsp = g_snes->apu->dsp;
    /* The first call skips what the start left in the ring: without a reader it can hold only the oldest samples. */
    if (!started) { started = 1; next = dsp->sampleWrite; }
    uint32_t n = dsp->sampleWrite - next;
    if (n > DSP_SAMPLE_RING) {
        fprintf(stderr, "[audio_dump] %u samples in one frame, %u lost\n", (unsigned)n, (unsigned)(n - DSP_SAMPLE_RING));
        n = DSP_SAMPLE_RING;
        next = dsp->sampleWrite - n;
    }
    for (uint32_t i = 0; i < n; i++, next++) {
        uint32_t at = next & (DSP_SAMPLE_RING - 1);
        part[i * 2] = dsp->sampleBuffer[at * 2];
        part[i * 2 + 1] = dsp->sampleBuffer[at * 2 + 1];
    }
    dsp_advance(dsp, dsp_available(dsp));
    RtlApuUnlock();
    if (fwrite(part, 4, n, f) != n || fflush(f)) {
        fprintf(stderr, "[audio_dump] write failed\n");
        fclose(f);
        f = NULL;
    }
}

#endif /* FF6_AUDIO_DUMP_H */
