@echo off
rem Opens Blood's MAPEDIT on the E1M1 working copy in C:\blood\tools\out\dosbox.
rem Screenshots (Ctrl+F5 in DOSBox) are saved to C:\blood\tools\out\dosbox\capture.
start "" /D "C:\blood\tools\out\dosbox" "C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe" -conf "C:\blood\tools\out\dosbox\mapedit.conf" -noconsole
