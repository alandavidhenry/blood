# Blood to Unreal project

## Goal
Personal, non-commercial learning project. Convert the first level of Blood (1997, Build engine) into Unreal Engine 5. Keep the original layout. Upgrade textures and characters.

## Paths
- Original game files (copied from CD, read-only): C:\BloodCD
- Tools and scripts: C:\blood\tools
- Extracted assets: C:\blood\tools\out
- Unreal project: C:\blood\BloodUE

## Rules
- Never modify the files in C:\BloodCD.
- Verify file formats against the real files before writing parsers. Report anything uncertain.
- Every phase ends with: a short summary, output paths, a list of things for me to check, and a stop for my review.
- Test scripts on E1L1 before running them on anything else.
- Prefer Python for tooling and Unreal Python for in-engine work.
- Save every prompt I give you for this project to C:\blood\prompts.md, verbatim, under a heading with the date and time. Do this before starting the work.