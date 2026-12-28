/* Diagnostics for tools/ff6/compare_spc.py: with FF6_SPC_DUMP_DIR set, write the SPC RAM after every transfer the sound
 * program makes (InitSound, a song's samples and script; ff6 src/sound/sound_main.asm). Without it nothing is registered.
 *
 * A frame with SPC_TRANSFER_WRITES or more CPU writes to $2140-$217F belongs to a transfer; a command alone writes four
 * bytes. The dump is taken once two frames in a row stay below that and the sound program has returned (it clears the
 * command, WRAM $1300, on its way out). Within a load the ports can rest for longer, while the SPC moves samples.
 * <dir>/spc_<frame>.bin: SPC RAM (65536 bytes), then WRAM $1300-$14FF, the sound program's tables. */
#ifndef FF6_SPC_DUMP_H
#define FF6_SPC_DUMP_H

#include <stdio.h>
#include <stdlib.h>

#include "common_rtl.h"
#include "snes/apu.h"
#include "snes/snes.h"

enum { SPC_TRANSFER_WRITES = 48, SPC_QUIET_FRAMES = 2 };

static unsigned s_spc_writes;

static int SpcDumpWrite(uint16 reg, uint8 value)
{
    (void)reg;
    (void)value;
    s_spc_writes++;
    return 0;   /* observe only */
}

/* Call after every frame. */
static void SpcDumpFrame(void)
{
    static const char *dir;
    static int init;
    static unsigned frame, quiet;
    if (!init) {
        init = 1;
        dir = getenv("FF6_SPC_DUMP_DIR");
        if (dir && !dir[0]) dir = NULL;
        /* The first frame is not counted; the first transfer goes over many. */
        if (dir && !RtlAddApuPortObserver(SpcDumpWrite)) {
            fprintf(stderr, "[spc_dump] no free port observer\n");
            dir = NULL;
        }
    }
    if (!dir) return;
    frame++;
    if (s_spc_writes >= SPC_TRANSFER_WRITES) {
        quiet = SPC_QUIET_FRAMES;
    } else if (quiet > 1) {
        quiet--;
    } else if (quiet && g_ram[0x1300] == 0 && g_snes && g_snes->apu) {
        quiet = 0;
        char path[1024];
        snprintf(path, sizeof path, "%s/spc_%06u.bin", dir, frame);
        FILE *f = fopen(path, "wb");
        int ok = f && fwrite(g_snes->apu->ram, 1, 0x10000, f) == 0x10000 && fwrite(g_ram + 0x1300, 1, 0x200, f) == 0x200;
        if (f && fclose(f)) ok = 0;
        if (!ok) fprintf(stderr, "[spc_dump] cannot write '%s'\n", path);
    }
    s_spc_writes = 0;
}

#endif /* FF6_SPC_DUMP_H */
