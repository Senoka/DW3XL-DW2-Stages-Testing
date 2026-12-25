# DW3XL with Dynasty Warriors 2 stages: TEST VERSION

> [!CAUTION]
> **This is an experiment for testing, not the main game.** It puts Dynasty Warriors 2's battlefields and a new playable officer into the PC version of
> Dynasty Warriors 3: Xtreme Legends. Expect bugs and unfinished parts. Nothing here is promised to come to the main game.
>
> **Just want to play? Get the normal version: [Senoka/DW3XL-Recomp](https://github.com/Senoka/DW3XL-Recomp).**

There is no ready-made download here, only the source. Keep it in a folder of its own, apart from a normal copy: it has its own saves and settings.

## What is different from the main game

- **The eight battlefields of Dynasty Warriors 2**, as the last eight rows of *Free Mode > Xtreme*: Yellow Turban Rebellion, Hu Lao Gate, Guan Du,
  Chang Ban, Chi Bi, He Fei, Yi Ling and Wu Zhang Plains. With its armies, gates, drawbridges, water and maps.
- **The armies follow Dynasty Warriors 2's battle plans:** reinforcements come, camps set out when a general falls, Lu Bu changes sides at Hu Lao Gate.
- **Dynasty Warriors 2's soldiers and officers**, as the enemy army on those fields.
- **Blue**, a new playable officer in Free Mode: the blue general of Dynasty Warriors 2's opening film, with a Dynasty Warriors 2 move set.
- Skin and metal effects on all of them, and rain puddles that can be seen from far away.

## Not done yet

- Dynasty Warriors 2's own messages and scenes, falling rocks, and fire that can be seen
- Its weapons, capes that swing, and faces that move
- Blue has Gan Ning's voice, and his strength is a guess
- It has hardly been played by hand so far

## You need your own copies

Nothing of any game is in here: no code, models, stages, textures or sounds. Everything is made on your PC, from your own discs (USA releases):

| Disc | For |
| --- | --- |
| Dynasty Warriors 3: Xtreme Legends (SLUS-20617) | the game itself |
| Dynasty Warriors 2 (SLUS-20079), as `.iso` or `.bin` | the battlefields and Blue; without it this is the normal game |
| Dynasty Warriors 3 (SLUS-20277), if you have it | its stages and officers (ORIGINAL) |

## Building it

1. Put the tools into `tools/`: [LLVM](https://github.com/llvm/llvm-project/releases) as `llvm`,
   [SDL2 2.32.10](https://github.com/libsdl-org/SDL/releases) (the VC package) as `SDL2-2.32.10`, and
   [wgpu-native v29](https://github.com/gfx-rs/wgpu-native/releases) as `wgpu`, with the `libunwind.dll` of
   [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) in `wgpu/lib`.
2. Drop your Xtreme Legends disc image on `Install.cmd`. It looks for Visual Studio Build Tools and Python, and offers to install what is missing.
3. Drop your Dynasty Warriors 2 disc image on `Add Dynasty Warriors 2.cmd`. It takes less than a minute.
4. Start `Play.cmd`.

By default the enemy has Dynasty Warriors 2's looks. For your side or both, set `PS2_DW2_UNITS` to `mine`, `both` or `none` in `Play.cmd`.

## Where things are

| Folder | What is in it |
| --- | --- |
| `dw3xl/dw2` | Reads a Dynasty Warriors 2 disc and turns its files into Xtreme Legends' form |
| `ps2-web-recomp/runtime/src/dw3_dw2.cpp` | The battlefields in the game |
| `ps2-web-recomp/runtime/src/dw3_dw2_script.cpp` | What happens in their battles, written after the original's behaviour |
| `ps2-web-recomp/runtime/src/dw3_blue.cpp` | Blue |
| everything else | As in [the main project](https://github.com/Senoka/DW3XL-Recomp), version 1.8.1 |

Found a bug on these stages or with Blue? Report it **here**, not at the main project.

## Credits and licence

Made by [Senoka](https://github.com/Senoka) with [Claude](https://claude.com/claude-code) (Anthropic) and Codex (OpenAI), which wrote much of the code.
It builds on the work of others: see [CREDITS.md](CREDITS.md). MIT, see [LICENSE](LICENSE).

A fan project, not connected with or endorsed by KOEI TECMO or Sony. Dynasty Warriors is a trademark of KOEI TECMO GAMES; PlayStation is a trademark
of Sony Interactive Entertainment. NVIDIA, NVIDIA GeForce RTX™ and DLSS are trademarks of NVIDIA Corporation.
