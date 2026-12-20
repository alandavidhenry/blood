"""Writes out/inventory.json and out/inventory.md. Usage: python -I inventory.py"""
import datetime, json, os

CD = r"C:\BloodCD"
INST = r"C:\blood\tools\out\install"
OUT = r"C:\blood\tools\out"

NAME = {  # (guesses)
    "BLOOD.EXE": "main game executable (DOS4GW)", "BLOOD.INI": "game configuration (keys, options)",
    "BLOOD.RFF": "main resource archive: maps, sprites/art tags, palettes, scripts (contents not yet parsed)",
    "SOUNDS.RFF": "sound effects resource archive (sound is a non-goal)",
    "GUI.RFF": "menu/GUI resource archive", "SURFACE.DAT": "surface-type table per tile",
    "TABLES.DAT": "lookup tables (trig etc.)", "VOXEL.DAT": "voxel/model index data",
    "COMMIT.DAT": "COMMIT setup-program config", "COMMIT.EXE": "COMMIT multiplayer/setup launcher",
    "DOS4GW.EXE": "DOS/4GW extender", "SETMAIN.EXE": "sound/hardware setup program",
    "SETUP.EXE": "game setup program", "UNSTALL.EXE": "uninstaller", "MODEM.PCK": "modem init strings",
    "GTI.SMK": "GT Interactive logo video", "LOGO.SMK": "Monolith logo video",
    "MAPEDIT.EXE": "Blood map editor", "MAPEDIT.TXT": "map editor documentation",
    "MAPEDIT.INI": "map editor configuration", "BARF.EXE": "resource tool (BARF; guess: RFF builder/extractor)",
    "ARTEDIT.EXE": "ART tile editor", "ARTEDIT.TXT": "ART editor documentation",
    "BLOODHLP.TXT": "text version of the manual", "README.TXT": "readme", "LICENSE.TXT": "license",
    "MONOLITH.TXT": "note from developer CEO", "AUTORUN.EXE": "CD autorun launcher",
    "AUTORUN.INF": "CD autorun descriptor", "DATA.Z": "InstallShield compressed data (installer payload)",
    "INSTALL.EXE": "installer", "SETUP.INS": "installer script", "SETUP.PKG": "installer package list",
    "SETUP.BMP": "installer bitmap", "MONO320.PCX": "Monolith logo image", "BLOOD.ICO": "icon",
    "DISK1.ID": "installer disk marker", "TENGAME.INI": "TEN online service config",
    "TRACKKEY.TXT": "TEN tracking key", "MPLAYNOW.EXE": "MPlayer online launcher",
    "MPLAYNOW.INI": "MPlayer config", "UNINST.EXE": "uninstaller", "WINSTALL.EXE": "Windows installer stub",
}
EXT = {
    ".ART": "Build engine tile art (tile pixel data, 256-colour indexed; not parsed in this stage)",
    ".SMK": "Smacker video", ".DEM": "recorded demo (guess)", ".URL": "internet shortcut",
    ".SHR": "installer archive volume (DCL-compressed files)", ".EXE": "executable",
    ".TXT": "text document", ".INI": "configuration text", ".RFF": "Blood resource archive",
    ".DAT": "game data table", ".DLL": "DLL (installer support)", ".PCX": "PCX image",
    ".BMP": "bitmap image", ".ICO": "icon", ".ID": "disk marker",
    ".LIB": "installer support library", ".EX_": "compressed installer executable",
    ".INF": "autorun descriptor", ".PCK": "data pack (guess)", ".Z": "compressed data", ".AVI": "AVI video (cutscene copy)", ".WAV": "WAV audio (cutscene soundtrack)", ".DOC": "document",
}
DIRS = {"MOVIE\\DIRECTX": "DirectX redistributable files", "MPLAYER": "MPlayer online client files",
        "TEN": "TEN online service installer files", "MOVIE": "cutscene videos"}


def guess(rel):
    base = os.path.basename(rel).upper()
    if base in NAME:
        return "guess: " + NAME[base]
    if base.startswith("TILES") and base.endswith(".ART"):
        return "guess: " + EXT[".ART"]
    if base.startswith("BLOOD") and base.endswith(".DEM"):
        return "guess: demo recording"
    top = rel.upper().split("\\")[0]
    if rel.upper().startswith("MOVIE\\DIRECTX"):
        return "guess: " + DIRS["MOVIE\\DIRECTX"]
    ext = os.path.splitext(base)[1]
    if ext in EXT:
        return "guess: " + EXT[ext]
    if top in DIRS:
        return "guess: file in " + DIRS[top] + " folder"
    return "unknown"


def walk(root):
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            yield os.path.relpath(p, root), p


def main():
    idx = {r["name"].replace("\\", "/").lower(): r for r in json.load(open(os.path.join(INST, "_shr_index.json")))}
    cd = []
    for rel, p in sorted(walk(CD), key=lambda x: x[0].upper()):
        st = os.stat(p)
        cd.append({"path": rel, "size": st.st_size, "modified": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(),
                   "purpose_guess": guess(rel)})
    ins = []
    for rel, p in sorted(walk(INST), key=lambda x: x[0].upper()):
        if rel == "_shr_index.json":
            continue
        r = idx.get(rel.replace("\\", "/").lower())
        st = os.stat(p)
        ins.append({"path": rel, "size": st.st_size, "source_archive": r["archive"] if r else None,
                    "date": r["datetime"] if r else None, "purpose_guess": guess(rel)})
    json.dump({"cd_root": CD, "install_root": INST, "cd_files": cd, "install_files": ins},
              open(os.path.join(OUT, "inventory.json"), "w"), indent=1)
    L = ["# Blood CD inventory", "", "Purposes are guesses from name/extension only.", "",
         "## (a) Files on the CD (%s)" % CD, "", "| Path | Size | Purpose |", "|---|---:|---|"]
    dx = [f for f in cd if f["path"].upper().startswith("MOVIE\\DIRECTX\\")]
    for f in cd:
        if f in dx:
            continue
        L.append("| %s | %d | %s |" % (f["path"], f["size"], f["purpose_guess"]))
    L.append("| MOVIE\\DIRECTX\\ (tree summary) | %d | %d files; DirectX redistributable (guess) |" %
             (sum(f["size"] for f in dx), len(dx)))
    L += ["", "## (b) Unpacked files (%s)" % INST, "", "| Path | Size | Archive | Date | Purpose |", "|---|---:|---|---|---|"]
    for f in ins:
        L.append("| %s | %d | %s | %s | %s |" % (f["path"], f["size"], f["source_archive"], f["date"], f["purpose_guess"]))
    open(os.path.join(OUT, "inventory.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("cd files:", len(cd), "(directx:", len(dx), ") install files:", len(ins),
          "unknown:", sum(1 for f in cd + ins if f["purpose_guess"] == "unknown"))
    print([f["path"] for f in cd + ins if f["purpose_guess"] == "unknown"][:20])

main()
