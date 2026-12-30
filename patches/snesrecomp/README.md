# Local snesrecomp patches

The snesrecomp pin (`framework_pins.txt`, gitlink `snesrecomp`) points at the tip of the
branch `ff6/rebase-upstream`. The branch is not in the upstream repository but in the fork that
`.gitmodules` points to. The patches build on each other; the first one sits on upstream
`60d8b0d816c3` (2026-12-18):

| Patch | Base | Commit | Tree |
|---|---|---|---|
| `0001-fix-power-on-the-dsp-register-mirror-with-snes9x-s-i.patch` | `60d8b0d816c3218528d26f62613ddcc0acc99732` | `bb63cfe4cb43e4c6a90853991a8c432a1df4d43d` | `6f00d9515fba525b271391f4a8c424d4a785f840` |
| `0002-fix-read-the-jmp-abs-pointer-from-bank-0-in-codegen.patch` | `bb63cfe4cb43e4c6a90853991a8c432a1df4d43d` (0001) | `cc144ee7e8cad8f22c37e054bc77a738c648380a` | `d25f52414fc7a1ab422d2e0dcc753c83a1ea4d7f` |
| `0003-fix-keep-a-jmp-abs-x-dispatch-local-while-its-path-h.patch` | `cc144ee7e8cad8f22c37e054bc77a738c648380a` (0002) | `3d9b37ed21b2dec56984c69bfbd30c158246f4b6` | `41671e4d42bf5097a740a74eaf3992dc6ee441d8` |
| `0004-fix-count-the-vertical-mosaic-block-from-the-first-v.patch` | `3d9b37ed21b2dec56984c69bfbd30c158246f4b6` (0003) | `15f628d09128f008535ffbcf3a463eb2924e0287` | `d2e75c945627c67aa1c9207e55adf42cb4db0c69` |
| `0005-fix-take-an-offset-per-tile-v-entry-as-the-row-offse.patch` | `15f628d09128f008535ffbcf3a463eb2924e0287` (0004) | `9d049f760fb75ffaf6eb83f062d556a3384aae3a` | `c59fca7de9e1356333673164259c926c9b917a8f` |
| `0006-fix-sample-mode-7-mosaic-blocks-at-their-start-behin.patch` | `9d049f760fb75ffaf6eb83f062d556a3384aae3a` (0005) | `e94933b1eb4f85ec01634e98262dcdb45b90b8b3` | `ae219d547fcd4132465bb28b15157c3d3c454d0d` |
| `0007-perf-close-the-source-graph-without-one-dependency-s.patch` | `e94933b1eb4f85ec01634e98262dcdb45b90b8b3` (0006) | `5f1eaec14e1eaa42448cdc089269f3c006524d15` | `db358f3d4b897969fa66576a09f0fca8b07cd8e3` |
| `0008-fix-run-an-rdnmi-poll-to-the-master-deadline-instead.patch` | `5f1eaec14e1eaa42448cdc089269f3c006524d15` (0007) | `5f95ac97bb098a831d1d7fde7a07f9a292d17e7b` | `7dde6867481a7a0560a1c9eff4f65c18a5bf5993` |
| `0009-fix-report-a-dispatch-value-missing-from-a-generated.patch` | `5f95ac97bb098a831d1d7fde7a07f9a292d17e7b` (0008) | `10108dc46053c82de9d11bfb4897ff1cd157fa5f` | `6d6b88d08da1d994d1ba8ea10e235d1c13951060` |
| `0010-fix-declare-the-audio-delivery-counters-the-debug-se.patch` | `10108dc46053c82de9d11bfb4897ff1cd157fa5f` (0009) | `4fb5d11839275037e9babee8013a691957af8122` | `155f579fc72918868d7e8f0eb37d17c9bfcd2e5b` |
| `0011-feat-make-the-debug-server-s-frame-history-size-conf.patch` | `4fb5d11839275037e9babee8013a691957af8122` (0010) | `b05d601edd8d22fd94963eeb5ef9eff235c7f7aa` | `7ef3a7d2bf353eff0db312ee10c3a74d5f75d9bd` |
| `0012-perf-keep-only-the-tightest-image-size-bounds-of-a-g.patch` | `b05d601edd8d22fd94963eeb5ef9eff235c7f7aa` (0011) | `a4279247d61374f023c2c3c32fa5684b96789805` | `3cd9dab38ebed93b24c868afaf93682f88827dec` |
| `0013-test-name-the-sample-the-dsp-snapshot-fixture-plays.patch` | `a4279247d61374f023c2c3c32fa5684b96789805` (0012) | `629fec6b01ab7a95058669b03540c0558c147fa0` | `a93090ad31ef75d51c14436a74bf366264d51d39` |
| `0014-test-cover-what-ff6-does-with-hdma-around-a-field-on.patch` | `629fec6b01ab7a95058669b03540c0558c147fa0` (0013) | `bcdcaf14f57e1a2f1a19a6920878713c85ff9116` | `01b6ffacccd3999efe637bcf8970a80934e97c67` |
| `0015-fix-collect-a-beam-owned-field-s-register-writes-for.patch` | `bcdcaf14f57e1a2f1a19a6920878713c85ff9116` (0014) | `7daf55ac7d6565adb561e4ae041b1f59553235f7` | `61aa83f774a860e2596409fc9987d994cb1a5ef6` |
| `0016-fix-tell-the-frame-driver-the-last-opcode-of-a-repla.patch` | `7daf55ac7d6565adb561e4ae041b1f59553235f7` (0015) | `1bceab247d999901327371ecff72bd22251cfb55` | `fe2c9f63f855214ccef296a3f4333d9e03a6e7b6` |
| `0017-fix-keep-the-exit-widths-of-a-routine-that-moves-its.patch` | `1bceab247d999901327371ecff72bd22251cfb55` (0016) | `3683cc7ca3ff2f5ad739c9a60b76bfd0c9f2cc8c` | `b65bfef294a5dee5053c8a9ba5bd271c9a134893` |
| `0018-fix-keep-a-dispatch-local-while-its-path-holds-any-p.patch` | `3683cc7ca3ff2f5ad739c9a60b76bfd0c9f2cc8c` (0017) | `31c677078fcf23635ff5d5ac5fd8d0e8d1d933c5` | `dd6ebaccca12e7ccc7fe928f520a8f676d662342` |
| `0019-fix-read-RDNMI-at-the-clock-of-the-read.patch` | `31c677078fcf23635ff5d5ac5fd8d0e8d1d933c5` (0018) | `deae00c603b31059a66a718d1105d3b0c0e72d60` | `baff5034c2df91216f1cbd3c4dd168aaa5f03704` |
| `0020-feat-optional-stop-at-hdma-so-that-compiled-code-and.patch` | `deae00c603b31059a66a718d1105d3b0c0e72d60` (0019) | `f82af324c5eb7fdc172d26667ef37c5d4796963b` | `4e7ff552bc05666e9f556547301a43a0384cb03b` |

The pin is the last commit.

0001: The DSP register mirror starts with the power-on values of snes9x 1.63 (`initial_regs`), so that FF6 boots
frame-identical to the snes9x reference: its echo init waits for the old echo delay. Test: r01 against snes9x. Was 0001.

0002: Codegen reads the pointer of `JMP (abs)` (opcode `$6C`) from bank 0 instead of PB (the target bank stays PB).
Without it, `jmp ($002a)` in C0 jumps into nowhere. Test: `tests/v2/test_jmp_abs_pointer_bank.py`. Was 0002.

0003: A `JMP (abs)`/`JMP (abs,X)` dispatch whose path holds a PHP stays inside the function, in both analyzers. Split
off, the targets of `ValidateSpellList` pulled X with 16 bits after its `plp`. Test: `tests/v2/test_held_php_dispatch_local.py`.
Was 0012.

0004: The vertical mosaic block counts from the first visible line. Test: `tests/ppu/ppu_mosaic_table_test.c`. Was 0007.

0005: A V entry of the offset-per-tile map replaces BGnVOFS without another line added. FF6's Slot reels scroll by it.
Upstream has the other half of the old patch, the choice of the rows. Test: `tests/ppu/ppu_mode2_opt_test.c`. Was 0011.

0006: The Mode 7 renderer fetches a mosaic block's pixel at the block start also behind a window edge; upstream does so
for the tile layers. Test: `tests/ppu/ppu_mode7_mosaic_window_test.c`. Was 0016.

0007: The generator's source graph kept the transitive closure of every node as a set of its own; FF6 (39,650 nodes) did
not get through it. Only the verdict that is used is closed now. Test: `tests/v2/test_source_provenance.py`.

0008: Under a master deadline a `$4210` poll runs on to V=225 instead of being parked at a fixed place in its loop. The
flag rises a moment before the NMI whose handler clears it, and FF6's `lda $4210 / bpl` after a sound command waits for it.
Test: S19b in `tests/interp816/bridge_test.c`. Replaces 0003, which stepped a parked poll in the frame driver.

0009: A dispatch value missing from a generated switch is reported in every build (`[dispatch-oob]` on a site's first hit,
a table in the post-mortem report). `miss_report.py` and the tripwire row read that line. Test:
`tests/runtime_dispatch/dispatch_oob_test.c`. From 0015.

0010: `debug_server.c` called a function without a declaration, which GCC 14 and later reject, so no developer build with
the debug server compiled. The co-simulation is one.

0011: The CMake cache variable `SNESRECOMP_FRAME_HISTORY_SIZE` sizes the trace build's frame history; at 6000 frames the
Windows image passes 2 GB and does not start. Test: `tests/debug_server/frame_history_size_test.sh`. From 0015.

0012: Of the image size bounds the source metadata records per function only the tightest are kept; FF6's metadata shrinks
from 93 to 16 MB of C. Test: `tests/v2/test_source_provenance.py`.

0013: An upstream test relied on a SRCN of 0 after power-on; it names its sample now. Belongs to the first patch.

0014: What FF6 does with HDMA around a field, on upstream's beam: the scenarios of the old patches 0005, 0006, 0008 and
0009, which upstream made unnecessary. `tests/dma/beam_field_test.c`.

0015: The state dump's register write log (`<tag>.ppuw.tsv`) was empty on beam-owned hosts. `compare_ppuw.py` needs it.
Test: the last case of `tests/dma/beam_field_test.c`.

0016: A replayed idle poll tells the frame driver the last opcode it ran, which decides after which instruction the NMI is
taken. Without it some fields of FF6's field loop ended an instruction late. Test: S18 in `tests/interp816/bridge_test.c`.

0017: Both analyzers recognize a routine that moves its own return address above the arguments it drops (C2:5864). Without
it, `CheckHit`, `CheckPlayerAction` and others fell back to the interpreter. Test:
`tests/v2/test_outer_caller_exit_modes.py` and the Rust test of the same name.

0018: A `JMP (abs,X)` dispatch stays inside its function while the exit solver's stack model holds any push on its path,
not only a PHP. The targets of C2:283C (`PHX; ...; JMP (tbl,X)`) end in `PLX; RTS`; split off, the dispatcher had no exit
widths and `InitChars` and `LoadCharProp` fell back to the interpreter. Test: `tests/v2/test_held_php_dispatch_local.py`.

0019: `$4210` answers with the NMI flag at the clock of the read, as `$4212` does with the beam. Before, a V=225 that began
under the reading instruction was missed, the NMI handler took the flag, and FF6's `lda $4210 / bpl` after a song command
waited another field, up to 58 in a row. `$4211` still answers at the clock of the instruction's start; FF6 reads it only
to acknowledge. Test: `tests/dma/rdnmi_read_clock_test.c`.

0020: With `SNESRECOMP_HDMA_STOP=1` the beam frame driver stops before each HDMA point and the instructions up to it are
interpreted, so the halt lands on its bus cycle in compiled code too. For the co-simulation; off by default, because snes9x
charges the fixed 18 clocks of compiled code as well. The bridge also asks the environment for a debug switch once instead
of once per slice (15 to 20% of the run time). Tests: the HDMA case of `tests/frame_driver/exact_rules_test.c`, S19c in
`tests/interp816/bridge_test.c`.

Background and verification: `docs/STATUS.md`, sections "Pin session 12-20 (upstream 60d8b0d8)", "Pin session 12-30" and "Co-simulation of whole
routes (12-30)".

## What became of the patches of the old pin

Until 2026-12-20 the pin was `a0e367312c28`, 18 patches on upstream `147b55e252dc` (branch
`ff6/patches`). Every one of them was judged by its test on the new upstream, not by a commit title:

| Old patch | Now | By |
|---|---|---|
| 0001 DSP power-on values | kept, 0001 | upstream still powers on with zeros; r01 equals snes9x with it |
| 0002 `JMP (abs)` pointer | kept, 0002 | its 2 tests fail on upstream |
| 0003 parked RDNMI poll | rewritten in the bridge, 0008 | upstream still parks the poll (scenario S19b fails there) |
| 0004 mosaic table without line 0 | dropped | upstream `055ac768`; our test passes there |
| 0005 HDMA from V=0 | dropped | the beam runs HDMA now (`89b92dbf`, `2d23d5e7`); `tests/dma/beam_field_test.c` (0014) passes on upstream's code |
| 0006 each line's DMA registers | dropped | drawing replays a picture journal and runs no DMA; same test |
| 0007 vertical mosaic from line 1 | kept, 0004 | its test fails on upstream |
| 0008 raster baseline after the walk | dropped | same test, case "hdma only" |
| 0009 last drawn raster line | dropped | same test, case "line 224". The old test still fails on the register-only journal, which the beam driver no longer uses |
| 0010 beam on the master clock at `$4212` | dropped | upstream reads `$4212` at the access's own clock (`903fa51c`, `SNESRECOMP_HVBJOY_EXACT`; `tests/dma/hvbjoy_refresh_test.c`); r04's equip gradient equals snes9x |
| 0011 offset-per-tile rows | second half kept, 0005 | upstream fixed the choice of the rows; the V entry's test fails there |
| 0012 dispatch under a held PHP | kept, 0003 | 3 of its tests fail on upstream |
| 0013 SPC from reset | dropped | the SPC's time is the master clock since power-on (`RtlApuUseMasterClock`, on by default) |
| 0014 price per bus transfer | replaced | generator options `instruction_blocks`, `region_paced`, `aot_resume` (`recomp/generate.toml`): over one field with 20,970 instructions generated code and interpreter take the same path at the same cost, except for the halt of a HDMA step (a fixed 18 clocks in generated code, as snes9x has it) |
| 0015 interrupt flags, dispatch reports, history size | reports and size kept, 0009 and 0011 | upstream sets I and clears D after the push (`a8258c9a`) |
| 0016 mosaic behind a window edge | Mode 7 part kept, 0006 | upstream `f3f70531` covers the tile layers; the test still fails for Mode 7 |
| 0017 APU frame clock fraction | dropped | as 0013: no frame clock is involved any more |
| 0018 HDMA's CPU time | dropped | upstream charges each step where the beam meets it (`89b92dbf`, `tests/dma/hdma_cpu_stall_test.c`); frame offsets to snes9x are smaller than with the patch |

## Rebuilding in a fresh clone

Normally `git submodule update --init --recursive` is enough, because the fork contains the pin
commit. If the fork is unreachable, the state can be rebuilt from the upstream repository and the
patches (cwd = repository root; point the submodule at the upstream repository first):

```bash
git -C snesrecomp switch -c ff6/rebase-upstream 60d8b0d816c3218528d26f62613ddcc0acc99732
git -C snesrecomp am ../patches/snesrecomp/0001-*.patch ../patches/snesrecomp/0002-*.patch ../patches/snesrecomp/0003-*.patch ../patches/snesrecomp/0004-*.patch ../patches/snesrecomp/0005-*.patch ../patches/snesrecomp/0006-*.patch ../patches/snesrecomp/0007-*.patch ../patches/snesrecomp/0008-*.patch ../patches/snesrecomp/0009-*.patch ../patches/snesrecomp/0010-*.patch ../patches/snesrecomp/0011-*.patch ../patches/snesrecomp/0012-*.patch ../patches/snesrecomp/0013-*.patch ../patches/snesrecomp/0014-*.patch ../patches/snesrecomp/0015-*.patch ../patches/snesrecomp/0016-*.patch ../patches/snesrecomp/0017-*.patch ../patches/snesrecomp/0018-*.patch
git -C snesrecomp rev-parse HEAD^{tree}
```

The commit hashes differ (committer and date); the tree is what counts. It must be
`dd6ebaccca12e7ccc7fe928f520a8f676d662342` (intermediate states: see the table).
