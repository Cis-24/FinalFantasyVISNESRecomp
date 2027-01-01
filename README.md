# Final Fantasy VI Recomp

A native recompilation of **Final Fantasy VI** for the SNES (released in North
America as Final Fantasy III), built on
[snesrecomp](https://github.com/RetroPortingToolKit/snesrecomp).

The game's 65816 code is translated ahead of time into C and compiled into a
native executable. Code that cannot be proven statically still runs in the
framework's interpreter, so the port stays correct while more of it moves to
native code. Progress is checked with scripted input routes, which are also
compared with a reference emulator, fully or in part.

> **You must legally own a copy of the game.** No ROM data is distributed with
> this project, in the repository or in any release. The recompiled C is
> generated locally from your own copy and is never committed.

> This is an unofficial fan project. It is not affiliated with, endorsed or
> sponsored by Square Enix. FINAL FANTASY is a registered trademark of
> Square Enix Holdings Co., Ltd.

## Status

Work in progress; not yet playable from start to finish.

- Boots to the title screen and runs the intro, the field (walking, doors,
  map changes), the main menu and battles.
- The world map runs in both worlds: on foot, by chocobo and with both
  airships, with the change between the worlds, a random battle, the Doom
  Gaze battle, Figaro Castle diving and surfacing and the airship's crash.
  So do the serpent trench, the magitek train ride with its battles, and
  the flying scenes (Terra as an esper, Vector, the light of judgment, the
  Falcon rising from the sea, the end of the world and the Falcon's flight
  in the ending).
- All songs load into the sound memory exactly as the ROM holds them, in
  every way the game can change a song. In a one-off comparison of each
  song with the reference emulator the sound chip got the same register
  values in the same order, and the level was at most 0.6 dB apart. After
  a song command an event waits as long as on the reference.
  A listening test over eight scenes (title, field, battle, world map, opera)
  found no difference to the reference emulator. Sound effects are not
  compared one by one yet.
- Save states and rewind bring back the whole machine, also when a state from
  a battle is loaded on the field, the other way round, after a reset or in a
  newly started game: 60 frames after a load, memory, picture and sound
  timing are the same as 60 frames after the save.
- Current work: saving and loading in the game itself, with save files that
  can be exchanged with other emulators.
- The first battle and two battles with the player commands
  (Fight, Magic, Summon, Item, Steal, SwdTech, Throw, Tools,
  Blitz, Sketch, Slot, Dance; Lore, X-Magic, Morph, Revert, Runic, Capture,
  Jump, Control, Mimic, GP Rain, Rage, Row, Def) run through to the victory
  and back to the field. Further battle routes cover:
  - the back, pincer and side attack, running away;
  - every spell, all 27 espers and level ups with esper bonuses;
  - the eight Blitzes, the higher Bushido levels, Umaro's attacks, Locke's
    and Sabin's desperation attacks and Shadow's in a back attack, the
    dances on their own battle backgrounds and a dance that stumbles,
    Runic absorbing a spell, Rages, Magitek attacks, and Setzer's Slot
    with H-Bomb;
  - weapons, tools, items and lores with special effects, boomerangs, the
    long Atma Weapon, and the knife, sword and cape block animations;
  - monster AI and enemy attacks, boss battles with dialog, monster
    attacks with special effects (Escape, Launcher, Engulf, Bababreath)
    or animations of their own (TekBarrier, Soul Out, WaveCannon, Shock
    Wave, Delta Hit, Final Kefka's Goner and Hyperdrive), and a monster's
    Steal and Jump;
  - a muddled character's random actions, Shock, Health and Possess;
  - the animated battle backgrounds (clouds, river, train, waterfall,
    Cyan's dream, the last battle) and the equip window of the battle
    item menu;
  - the final battle with its statue tiers and the background scroll,
    a monster that changes the formation (SrBehemoth), Chadarnook's two
    forms, the boss death animation and a monster's Roulette;
  - scripted battle events with their animations: Tritoch in the intro,
    Kefka at the sealed gate and turning an esper into magicite,
    Relm's entrance against Ultros, and Kefka killing Gestahl with the
    message in the top window;
  - Gau on the Veldt: Leap, his return after a battle and running away
    when hit;
  - Banon's death, which ends the battle as lost;
  - the rest of the monster AI that any script uses: the previous
    attacker and monsters with Reflect as targets, invincibility, the
    Piranhas hiding and coming back, and Vargas becoming a target once
    both Ipooh are down;
  - a party of four, a weapon in the left hand and two shields, Revivify
    on a zombie, Joker Doom from the Slot, N.Cross freezing the party,
    Ifrit leaving for Shiva, and Chadarnook's Phantasm.
- Every dispatch target in the battle code that the game can reach has
  run in a route. What is left is code that nothing in the game uses:
  animation script commands and entries that no attack uses, AI
  targets, conditions and effects that no monster script uses, and text,
  menu and graphics commands that no text, template or script contains.
  One AI target (all fallen monsters) ran only under an earlier CPU
  timing; no current route is known to reach it.

Validated routes (`validation/routes`): boot to title, new game to Narshe,
field walk, menu tour, first battle, battle commands (two routes), field
modes, doors, menu scrolling, battle types, monster AI, spells (two
routes), level ups, enemy attacks, boss battles, summons, weapon, tool,
item and lore effects, Blitzes, monster special attacks, muddled random
actions, Umaro and Bushido, monster attack effects, dances, animated
battle backgrounds, monster attack animations, block animations and
weapon hits, Slot and battle equip window, final battle and formation
changes, battle events, Gau on the Veldt, Banon's death, the remaining
monster AI, ShadowFang in a back attack, Runic and a dance that
stumbles, the last single entries (a party of four, Joker Doom,
Phantasm), summon effects against the reference (Crusader's circle
and Mode 7 rotation, Bismark's wave, Terrato's circle and wave), the
monster Mode 7 attacks against the reference (H-Bomb, S. Cross,
Overcast), the color math and mosaic effects of spells against the
reference (Fire 3, Ice 3, Bio, Slow 2, Bserk's rainbow, Warp), the
field's mosaic into a battle, the world map on foot, the airships and the
chocobo, the event commands of the world map, the serpent trench and the
flying scenes, the magitek train, every song and song change, and the
sound of 16 songs and song changes.

Each route replays fixed input and records memory, video memory, the
battery RAM and the frame buffer at checkpoints; every later run is checked
against these stored results. Twenty routes are also compared with the
reference emulator at every checkpoint, but for one each in the second
battle command route and the battle types: boot to title, new game, field
walk, menu tour, field modes, doors, menu scrolling, the first battle, both
battle command routes, battle types, the summon effects, the monster Mode 7
attacks, the color math and mosaic effects, the mosaic into a battle and
the five world map routes. Known and explained differences from the
reference are masked in `validation/masks.toml`, each with a reason and
the routes it applies to. The stored results are compared byte for byte,
without masks.

The battery RAM, where the saved games are, is compared with the reference
in every route. Only the menu tour saves games so far.

On every line that the reference draws in Mode 7, the video registers in
effect are compared as well; they are equal in all routes. One limit of the
framework shows on the world map: a register write in the middle of a line
takes effect one line later than on the reference. It touches two picture
lines on the chocobo and one on the approach to Vector, all masked.

The sound memory is checked against the ROM after every transfer in every
route. The two sound routes are compared with the reference in palettes,
sprites and the sound program's tables, and one of them also in the sound
itself.

The other 26 battle routes were written for the stored results and the
co-simulation, with fixed waits, so their memory follows each side's lag
frames. They are compared with the reference in picture, video memory,
palettes and sprites at the checkpoints where all four equal it (about
six in seven of them), at most of these also in the main memory, and at
nearly all of them in every per line register write.
`validation/reference.toml` lists for each of them the checkpoints left
out, with what differs there; most of them are at victories, messages
and attack animations, or on the field after a battle, where the steam
is in another phase.

Battles depend on lag frames (ATB and random numbers), so the battle
routes with a reference are compared with it per scene, with the timing
dependent values masked. The emulation charges the CPU time that HDMA
costs on the console as the reference does, so the summon effects and
the spells' color math take as many frames between their checkpoints as
on the reference. The summon effects, the monster attacks that use HDMA
and Mode 7 and the spells' color math and mosaic are compared at dumps
keyed on the effect state: the frame buffer and every per line register
write equal the reference, except the colour gradient behind S. Cross,
which the reference draws one step later in the frame (one blue step,
masked with its reason).
Exact equality in battle comes from a co-simulation: it runs the
recompiled build beside the same build with its compiled code turned off,
on the framework's interpreter, both with the same route script, and
compares their memory after every frame. For this the generated code
charges every memory access at the speed of its address and can stop at
every instruction, as the interpreter does, so both sides keep the same
CPU timing. Only the time that HDMA takes from the CPU depends on the exact
bus cycle, which the interpreter alone knows; for the co-simulation both
sides therefore interpret the few instructions around each HDMA. This way
all 48 routes that have a reference are equal in every frame from start to
end, in main memory and in the state of the video, DMA and sound hardware. Both sides share
the framework's emulation of that hardware and of the interrupts, so the
co-simulation shows that the translated code behaves like the interpreter; an error in
that shared emulation shows only in the comparison with the reference.

## ROM identity

| | |
|---|---|
| File | `Final Fantasy III (USA).sfc` |
| Publisher | Square Soft |
| Developer | Square |
| Year | 1994 |
| Mapping | hirom |
| Region | USA (North America) |
| Coprocessor | none |
| CRC32 | `a27f1c7a` |
| SHA-256 | `0f51b4fca41b7fd509e4b8f9d543151f68efa5e97b08493e4b2a0c06f5d8d5e2` |

`tools/regen.sh` refuses to run against anything else, so a mismatched
revision fails immediately instead of producing subtly wrong output.

## Build

```sh
git submodule update --init --recursive
bash tools/regen.sh --rom "/path/to/Final Fantasy III (USA).sfc"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
```

Development happens on Windows in an MSYS2 MINGW64 shell. The build needs:

- GCC, CMake and Ninja;
- Rust through rustup: on its first run `tools/regen.sh` builds the
  framework's analyzer with Cargo, on the toolchain pinned in
  `snesrecomp/recompiler-rs/rust-toolchain.toml`;
- Python 3.11 or newer (the project's tools read TOML with `tomllib`);
- ccache, only for the co-simulation build.

Only this build (Windows, GCC) runs the validation routes; builds with
other compilers or on other platforms are not validated yet.

The ROM does not have to live in the repository. Keeping it on your own
drive is the better habit, and `SNESRECOMP_ROM` sets the path once for a
shell. Without either, `tools/regen.sh` finds `Final Fantasy III (USA).sfc` at the repo root,
then the path the setup wizard recorded in `rom.cfg`; `.gitignore` blocks
both from ever being committed.

`tools/regen.sh` verifies the ROM, generates `src/gen/*.c`, and re-syncs
`recomp/funcs.h`. Re-run it whenever you change anything under `recomp/`.

## Run

```sh
./build/FinalFantasyViSNESRecomp                     # launcher picks the ROM
./build/FinalFantasyViSNESRecomp "/path/to/Final Fantasy III (USA).sfc"  # or name it and skip the launcher
```

With no ROM on the command line the build opens the recomp-ui launcher: a ROM
picker with a verification badge, plus display / audio / input settings. Your
choice is cached in `rom.cfg` beside the executable, so the next launch opens
on it and "Skip launcher on boot" makes it immediate. With `--no-launcher`
the host skips it and takes a ROM beside the executable, the path cached in
`rom.cfg`, or one chosen in a native file picker.

Either way the ROM is checked against the digests above before anything boots:
a dump that could not have produced this build is refused at the door rather
than mis-executing ten frames in.

## Development

The scripts below need what the build needs, plus `timeout` and `cygpath`,
which every MSYS2 shell has, and the ROM: set `SNESRECOMP_ROM`, or keep it at
`../rom/Final Fantasy III (USA).sfc`. The game is built in `build/` and, for
the co-simulation, in `build-cosim/`. Logs, dumps and intermediate files go
to a git-ignored work directory inside this repository and are replaced from
run to run; `FF6_WORK` names another place for it.

- `bash tools/ff6/regress.sh --quick` runs the tests of the check and
  comparison tools (`python -m unittest discover -s tools/ff6/tests`), then
  regenerates, builds and runs the quick suite; `--full` runs every validated
  route. Reference runs are not part of the repository; without them the
  reference comparison is skipped.
  `validation/reference.toml` names the checkpoints and kinds a route compares
  with its reference (`python tools/ff6/ref_scope.py <route>` prints them and
  fails on an entry that leaves a checkpoint of the route unaccounted for).
- `python tools/ff6/route_check.py validation/routes/<route>.txt` checks a
  route script against the rules of both script parsers (the game host and
  the reference oracle). The host skips a bad line, often without a message,
  so the suite runs this check first and fails a route that does not pass.
- `python tools/ff6/routes/make_routes.py` checks the generated routes (r06,
  r10, r12 to r43, r48, r49) against their generators in `tools/ff6/routes/`, and
  `--write` rewrites them. Change the generator, not the route file.
- `tools/ff6/reference/` makes the reference runs: `build_snes9x.sh` builds
  snes9x with the framework's debug exports, `run_route.sh` runs a route on it.
- `python tools/ff6/compare_replay.py <run>` checks a route that loads save
  states (r50): each dump `<tag>__2`, repeated after a load, must equal the
  dump `<tag>` byte for byte. Such a route has no reference.
- `python tools/ff6/compare_audio.py <run> <reference>` compares the sound of a
  run with snes9x (needs numpy; the suite calls it for routes whose reference
  was recorded with `AUDIO=1`).
- `bash tools/ff6/build_disasm.sh` builds the ff6 disassembly (a checkout next
  to this repository) and checks it against the ROM; `bash
  tools/ff6/authority.sh` then derives `tools/ff6/symbols_import.toml` and
  `recomp/disassembly-layout.json` from it and audits them.
- `python tools/ff6/miss_report.py <run>` lists code a run reached that has no
  native translation yet. These misses are resolved before anything new. It
  reads the coverage captures in the run directory; for an interactive session
  pass `--capture-dir "$LOCALAPPDATA/snesrecomp-coverage/finalfantasyvi"`.
- `recomp/symbols.toml` names routines and decides which ones become native
  code; `tools/regen.sh` syncs it into the bank configs. The file itself is
  generated: `tools/regen.sh` first runs `tools/ff6/symbols_sync.py`, which
  merges `tools/ff6/symbols_import.toml` (from the disassembly) with the hand
  entries in `tools/ff6/symbols_overrides.toml`. Edit the overrides; an entry
  edited in `recomp/symbols.toml` is lost on the next regen.
- `tools/ff6/cosim/` drives the co-simulation (`cosim.sh`); both sides are the
  developer build configured with `-DSNES_COSIM=ON`, the second one with
  its compiled code turned off. Runs at the same time need different base
  ports in `COSIM_PORT`.
- `patches/snesrecomp/` documents the framework fixes this port depends on.
  The submodule points at a fork that carries them on the branch `ff6/rebase-upstream`.
- `docs/STATUS.md` is the running development log. It and many comments cite a
  "PLAN" with phases (3 scaffold, 4 first build, 5 title, 6 field, 7 menu,
  8 battle, 9 world map, 10 sound, 11 save, 12 playthrough, 13 release). That
  is the author's private work plan and not part of the repository; the log
  holds the results. The log also names one-off scripts, runs and their
  output that were never part of the repository.

Never synthesise a result to get past uncovered code, and never edit
`src/gen/` by hand. Fix the config or the framework and regenerate.

## Layout

| Path | What lives there |
|---|---|
| `recomp/` | Analysis input: `bank*.cfg`, `symbols.toml`, `disassembly-layout.json`, the recipe `generate.toml`, generated `funcs.h` |
| `rom_identity.txt` | ROM digests, read by the build, `tools/regen.sh` and CI |
| `src/` | Host code: `main.c`, `game_rtl.c` |
| `src/gen/` | Generated C. Never committed; regenerate locally |
| `snesrecomp/` | Framework submodule (owns `lib/recomp-net`, `lib/retcomm-rbengine`) |
| `recomp-ui/` | Launcher submodule |
| `tools/` | `regen.sh`, the ROM → C pipeline; `tools/ff6/` holds the project's own tools |
| `validation/` | Input routes, expected results, masks and the miss allowlist |
| `docs/` | Development log (`docs/STATUS.md`) and notes |
| `patches/snesrecomp/` | Framework fixes carried by the submodule fork |
| `scripts/` | `package_release.sh`, the player-facing zip; `toolchain_pin.sh`, the toolchain check of a release run |
| `mods/preloaded/` | Reviewed, default-disabled mod packages shipped with a build (none yet) |
| `framework_pins.txt` | Exact framework commits this project builds against |
| `toolchain_pins.txt` | Toolchain release and pack digests that a release is built with |

## Multiplayer

Single player.

## Credits

- [snesrecomp](https://github.com/RetroPortingToolKit/snesrecomp), the
  recompilation framework, and the project template by Matthew Stanley.
- [recomp-ui](https://github.com/mstan/recomp-ui), the launcher.
- [everything8215/ff6](https://github.com/everything8215/ff6), the Final
  Fantasy VI disassembly (GPL-3.0). Function names, addresses, instruction
  boundaries and dispatch tables in this project come from building it.
- [snes9x](https://github.com/snes9xgit/snes9x), used locally as the
  reference emulator for validation. It is not distributed here.

## License

- This project's own source is under the PolyForm Noncommercial License 1.0.0
  in `LICENSE`.
- Data derived from the ff6 disassembly stays under the GNU General Public
  License v3.0 (`licenses/GPL-3.0.txt`): `recomp/symbols.toml`,
  `recomp/disassembly-layout.json`, the generated `symbols.toml` blocks in
  `recomp/bank*.cfg`, `tools/ff6/symbols_import.toml`,
  `tools/ff6/symbols_overrides.toml` and `tools/ff6/dispatch_sites.toml`.
- The framework carries its own terms (see `snesrecomp/LICENSE` and
  `snesrecomp/THIRD_PARTY_ATTRIBUTION.md`).
- None of these cover the game data, which is not distributed here.
