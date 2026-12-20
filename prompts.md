# Prompts

## 2026-12-19 22:18

Read CLAUDE.md first.

I want to convert the first level of the 1997 PC game Blood into Unreal Engine 5. This is a personal learning project and I own the original CD. The game files are at /path/to/blood.

Priorities, in order:
1. The level layout matches the original.
2. Higher-resolution textures with normal and roughness maps.
3. Better character visuals. Start with upscaled camera-facing sprites that show the correct direction frame.
4. Improved game logic, only after 1 to 3 work.

Non-goals for now: full-game conversion, multiplayer, gameplay balance, and the sound system.

Your role in this session: plan and review. Write the plan for all phases first, and do not write code yet. For each phase, list the inputs, the outputs, the acceptance test, and the files you expect to create. Then stop for my review.

After I approve the plan, run Phase 1 by delegating the scripting to the blood-scripter agent. Review its output before reporting back to me.

Phase 1, Inventory and extraction:
- List every data file in the game directory with its size and a guess at its purpose.
- Extract the tile art (TILES*.ART) to PNG using the game palette (PALETTE.DAT). Keep the transparency index for masked tiles.
- Extract the resource archive (BLOOD.RFF) to its contents.
- Write manifest.json mapping tile ID to name, width, height, and whether it is masked.
- Acceptance: a contact sheet of the extracted tiles, and a manifest with no missing IDs for the tiles E1L1 uses.

Phase 2, Map parsing (the hardest part, so take extra care):
- Write a parser for the Build-format .MAP file for E1L1. Read sectors, walls, and sprites, including the tags and portal links.
- Render a 2D top-down image of the parsed level.
- Acceptance: the render matches the original editor's top-down view. Stop here for my review. Do not start geometry until I confirm.

Phase 3, Geometry (I will ask for this after Phase 2 is confirmed):
- Generate Unreal geometry per sector: floors and ceilings with ear-clipping triangulation (including holes from portals and slopes), and walls split into upper, middle, and lower parts where they meet a neighbouring sector.
- Assign materials from tile IDs.
- Acceptance: the level is walkable in-engine and the room layout matches the 2D render.

Phases 4 to 5 will be specified after Phase 3.

Checkpoint format at the end of each phase:
- Summary of what was built (5 lines or fewer)
- Output paths
- What I should check, as a numbered list
- Open questions, especially any format details you were unsure about

## 2026-12-19 22:28

1. Reverse engineer 2. Confirmed 3. OK 4. Create latest version (v5.9) 5. Changed to BloodCD 6. Do not have dosbox, do I need to install it? 7. OK

## 2026-12-20 11:07

Dosbox is now installed C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe and it is running.
Unreal engine is also installed C:\Epic Games and it is running.
Start Phase 1.

## 2026-12-20 11:20

What next?

## 2026-12-20 11:22

Yes, finish the Stage B review then start Stage C

## 2026-12-20 11:37

1. OK 2. OK 3. OK 4. Yes 5. Use your judgement. 6. OK, use open source too if needed. 7. Yes
Approved for phase 2 - can you setup MAPEDIT? Dosbox is running

## 2026-12-20 16:12

My PC restarted. Can you setup MAPEDIT again? Dosbox is running

## 2026-12-20 16:20

Screenshots are done

## 2026-12-20 16:38

Approved, commit to phase-2-map including prompts.md.
1. yes
2. sounds correct
3. yes
Open questions:
1. yes
2. ok
3. ok but eventually in Unreal engine this will not be needed?
4. skip 35 and 37, allow small tolerance for 55, build closed sectors closed but need to investigate why they are closed.
5. yes new branch same commit
