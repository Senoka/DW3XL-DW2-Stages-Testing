# DW3XL with Dynasty Warriors 2 stages: TEST VERSION

> [!CAUTION]
> **This is an experiment for testing, not the main game.** It puts Dynasty Warriors 2's battlefields and a new playable officer into the PC version of
> Dynasty Warriors 3: Xtreme Legends. Expect bugs and unfinished parts. Nothing here is promised to come to the main game.
>
> **Just want to play? Get the normal version: [Senoka/DW3XL-Recomp](https://github.com/Senoka/DW3XL-Recomp).**

## Install and play

1. Download [DW3XL-DW2-Stages-TEST-Windows-x64-setup.exe](../../releases/download/test-5/DW3XL-DW2-Stages-TEST-Windows-x64-setup.exe) and open it. If Windows shows "Windows protected your PC", choose
   *More info > Run anyway*.
2. Press **Install**. It gets a folder, a shortcut, saves and settings of its own and leaves a normal copy alone.
3. The window looks for your disc images. It needs **Dynasty Warriors 3: Xtreme Legends** and **Dynasty Warriors 2**; Dynasty Warriors 3 is extra.
4. It makes the battlefields and builds the game from them, once. That takes from about a minute to a few minutes.
5. Press **Play**. The new battlefields are the last eight rows of *Free Mode > Xtreme*.

Rather no installing? The [zip](../../releases/download/test-5/DW3XL-DW2-Stages-TEST-Windows-x64.zip) is the same: unpack it into a new, empty folder, never over the normal game.
Windows 10 or 11, 64-bit. Nothing else to download.

## What is different from the main game

- **The eight battlefields of Dynasty Warriors 2**, as the last eight rows of *Free Mode > Xtreme*: Yellow Turban Rebellion, Hu Lao Gate, Guan Du,
  Chang Ban, Chi Bi, He Fei, Yi Ling and Wu Zhang Plains. With its armies, gates, drawbridges, water and maps.
- **The armies follow Dynasty Warriors 2's battle plans:** reinforcements come, camps set out when a general falls, Lu Bu changes sides at Hu Lao Gate.
- **Dynasty Warriors 2's soldiers and officers**, as the enemy army on those fields, with their own weapons, attacks and combos.
- **Blue**, a new playable officer in Free Mode: the blue general of Dynasty Warriors 2's opening film, with a Dynasty Warriors 2 move set.
- Skin and metal effects on all of them, and rain puddles that can be seen from far away.

## New in Test 5: squad size

- **No more double officers.** One choice of *Squad size* ("20 x 2") put every squad on the field twice, its officer too. It is gone.
- *Squad size* is now simply **Original, 20, 30, 40 or 50** soldiers. Who had "20 x 2" has 30 now.

Have you got an older test version? Install over it: saves and settings stay.

<details>
<summary>Test 4: two players</summary>

- **Keyboard and one controller together:** set *First controller* to *Player 2*, under Options in the window or with F10 in the game. The keyboard is player 1's then.
- **Two on one keyboard:** player 2 has keys of their own. P joins; *Controls* in the window lists them all.
- Player 2's life bar and map no longer vanish.
- Player 2's officer has the right weapon on these battlefields. In Test 3, Dian Wei had a sword and Diao Chan a spear, for example.

</details>

<details>
<summary>Test 3</summary>

- Dynasty Warriors 2's people have Dynasty Warriors 2's weapons: all 24 of them, for officers, soldiers and archers.
- They fight with its attacks and timing. All 28 officers have their own sets, and Sima Yi and Zhang Jiao fight with a sword again.
- Their combos end after four blows, as in Dynasty Warriors 2.

Your own officer and the side with Dynasty Warriors 3's looks fight as before.

</details>

<details>
<summary>Test 2</summary>

- Stairs can be climbed on foot, on all battlefields. Only horses stop at them, as in Dynasty Warriors 2.
- Boxes and pots are there, can be broken, and have their items in them (nearly 700 on the eight battlefields).
- The enemy's soldiers wear their army's colours.
- The enemy's panel shows the right face for everybody. The portraits are made from Dynasty Warriors 2's own models.
- The list of keys in the window says what L2 and R2 do.

</details>

## Not done yet

- Dynasty Warriors 2's own messages and scenes, falling rocks, and fire that can be seen
- Capes and hair that swing, and faces that move
- Its arrows, and the way its archers shoot
- Blue has Gan Ning's voice and weapon, and his strength is a guess
- It has hardly been played by hand so far

## You need your own copies

Nothing of any game is in here: no code, models, stages, textures or sounds. Everything is made on your PC, from your own discs (USA releases, as `.iso`, `.chd` or `.bin`):

| Disc | For |
| --- | --- |
| Dynasty Warriors 3: Xtreme Legends (SLUS-20617) | the game itself |
| Dynasty Warriors 2 (SLUS-20079) | the battlefields and Blue; only read during the setup |
| Dynasty Warriors 3 (SLUS-20277), if you have it | its stages and officers (ORIGINAL) |

## Building it from the source

Only for those who want to change it. The download above does all of this by itself.

1. Put the tools into `tools/`: [LLVM](https://github.com/llvm/llvm-project/releases) as `llvm`,
   [SDL2 2.32.10](https://github.com/libsdl-org/SDL/releases) (the VC package) as `SDL2-2.32.10`, and
   [wgpu-native v29](https://github.com/gfx-rs/wgpu-native/releases) as `wgpu`, with the `libunwind.dll` of
   [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) in `wgpu/lib`.
2. Drop your Xtreme Legends disc image on `Install.cmd`. It looks for Visual Studio Build Tools and Python, and offers to install what is missing.
3. Drop your Dynasty Warriors 2 disc image on `Add Dynasty Warriors 2.cmd`. It takes less than a minute.
4. Start `Play.cmd`.

On these fields the enemy has Dynasty Warriors 2's looks. *DW2 looks* under Options in the window changes that to your side, both or nobody (from the
source: `PS2_DW2_UNITS` in `Play.cmd`).

`packaging/make_play_package.ps1` makes the download, as in the main project.

## Where things are

| Folder | What is in it |
| --- | --- |
| `dw3xl/dw2` | Reads a Dynasty Warriors 2 disc and turns its files into Xtreme Legends' form |
| `ps2-web-recomp/runtime/src/dw3_dw2.cpp` | The battlefields in the game |
| `ps2-web-recomp/runtime/src/dw3_dw2_script.cpp` | What happens in their battles, written after the original's behaviour |
| `ps2-web-recomp/runtime/src/dw3_blue.cpp` | Blue |
| `launcher`, `packaging` | The setup window and the download |
| everything else | As in [the main project](https://github.com/Senoka/DW3XL-Recomp), version 1.8.1 |

Found a bug on these stages or with Blue? Report it **here**, not at the main project.

## Credits and licence

Made by [Senoka](https://github.com/Senoka) with [Claude](https://claude.com/claude-code) (Anthropic) and Codex (OpenAI), which wrote much of the code.
It builds on the work of others: see [CREDITS.md](CREDITS.md). MIT, see [LICENSE](LICENSE).

A fan project, not connected with or endorsed by KOEI TECMO or Sony. Dynasty Warriors is a trademark of KOEI TECMO GAMES; PlayStation is a trademark
of Sony Interactive Entertainment. NVIDIA, NVIDIA GeForce RTX™ and DLSS are trademarks of NVIDIA Corporation.
