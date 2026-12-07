/* Co-sim diagnostics only (build-cosim and the reference side, tools/ff6/cosim/cosim.sh): the
 * SPC side of the APU at a frame cut, written the same way by both sides so that their states
 * can be compared where their SPC clocks are equal.
 *
 * ff6_apu_state_fields appends to an [apulog] line: FNV-1a hashes of the 64 KiB SPC RAM and of
 * the 128 DSP registers, the SPC registers, the cycles left of the current opcode, the DSP
 * phase (cycles & 31), per timer prescaler.divider.counter, and the input and output ports.
 * ff6_apu_state_dump writes <dir>/apu_<cut>.bin for the cuts named by an environment variable
 * of the form "LO-HI:DIR" or "LO-HI/STEP:DIR": RAM (65536 bytes), DSP registers (128), then a, x, y, sp, pc low,
 * pc high, psw, cycles left, DSP phase, per timer cycles, divider, target, counter, enabled
 * (15), input ports (6), output ports (4). Callers: src/game_rtl.c (FF6_COSIM_APU_LOG,
 * FF6_COSIM_APU_DUMP), tools/ff6/cosim/ref_driver_ff6.patch (FF6_REF_APU_LOG, FF6_REF_APU_DUMP). */
#ifndef FF6_COSIM_APU_STATE_H
#define FF6_COSIM_APU_STATE_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "snes/apu.h"
#include "snes/dsp.h"
#include "snes/spc.h"

static inline uint64_t ff6_fnv64(const uint8_t *p, size_t n)
{
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < n; i++) {
        h ^= p[i];
        h *= 0x100000001b3ull;
    }
    return h;
}

static inline uint8_t ff6_spc_psw(const Spc *s)
{
    return (uint8_t)(s->c | s->z << 1 | s->i << 2 | s->h << 3 | s->b << 4 | s->p << 5 |
                     s->v << 6 | s->n << 7);
}

static inline void ff6_dsp_regs(const Apu *apu, uint8_t regs[128])
{
    for (int i = 0; i < 128; i++) regs[i] = dsp_read(apu->dsp, (uint8_t)i);
}

static inline void ff6_apu_state_fields(const Apu *apu, FILE *f)
{
    uint8_t regs[128];
    ff6_dsp_regs(apu, regs);
    const Spc *s = apu->spc;
    const Timer *t = apu->timer;
    fprintf(f, " ram=%016llx dsp=%016llx pc=%04x a=%02x x=%02x y=%02x sp=%02x psw=%02x left=%u"
               " dph=%u t0=%u.%u.%u t1=%u.%u.%u t2=%u.%u.%u in=%02x%02x%02x%02x out=%02x%02x%02x%02x",
            (unsigned long long)ff6_fnv64(apu->ram, sizeof apu->ram),
            (unsigned long long)ff6_fnv64(regs, sizeof regs), s->pc, s->a, s->x, s->y, s->sp,
            ff6_spc_psw(s), apu->cpuCyclesLeft, (unsigned)(apu->cycles & 31),
            t[0].cycles, t[0].divider, t[0].counter, t[1].cycles, t[1].divider, t[1].counter,
            t[2].cycles, t[2].divider, t[2].counter, apu->inPorts[0], apu->inPorts[1],
            apu->inPorts[2], apu->inPorts[3], apu->outPorts[0], apu->outPorts[1],
            apu->outPorts[2], apu->outPorts[3]);
}

/* Writes the dump when cut lies in the range of the environment variable env ("LO-HI:DIR", or
 * "LO-HI/STEP:DIR" for every STEP-th cut from LO). */
static inline void ff6_apu_state_dump(const Apu *apu, unsigned long long cut, const char *env)
{
    const char *v = getenv(env);
    unsigned long long lo, hi, step = 1;
    int n = 0;
    if (!v || sscanf(v, "%llu-%llu%n", &lo, &hi, &n) != 2)
        return;
    if (v[n] == '/') {
        int m = 0;
        if (sscanf(v + n, "/%llu%n", &step, &m) != 1 || !step) return;
        n += m;
    }
    if (v[n] != ':' || cut < lo || cut > hi || (cut - lo) % step) return;
    n++;
    char path[600];
    snprintf(path, sizeof path, "%s/apu_%llu.bin", v + n, cut);
    FILE *f = fopen(path, "wb");
    if (!f) return;
    uint8_t regs[128];
    ff6_dsp_regs(apu, regs);
    const Spc *s = apu->spc;
    uint8_t cpu[9] = {s->a, s->x, s->y, s->sp, (uint8_t)s->pc, (uint8_t)(s->pc >> 8),
                      ff6_spc_psw(s), apu->cpuCyclesLeft, (uint8_t)(apu->cycles & 31)};
    uint8_t tim[15];
    for (int i = 0; i < 3; i++) {
        tim[i * 5] = apu->timer[i].cycles;
        tim[i * 5 + 1] = apu->timer[i].divider;
        tim[i * 5 + 2] = apu->timer[i].target;
        tim[i * 5 + 3] = apu->timer[i].counter;
        tim[i * 5 + 4] = apu->timer[i].enabled;
    }
    fwrite(apu->ram, 1, sizeof apu->ram, f);
    fwrite(regs, 1, sizeof regs, f);
    fwrite(cpu, 1, sizeof cpu, f);
    fwrite(tim, 1, sizeof tim, f);
    fwrite(apu->inPorts, 1, sizeof apu->inPorts, f);
    fwrite(apu->outPorts, 1, sizeof apu->outPorts, f);
    fclose(f);
}

#endif /* FF6_COSIM_APU_STATE_H */
