"""Make the static caption face libass can actually use.

Montserrat-VF.ttf is variable. libass renders a variable font at its default
instance (wght 100 = Thin) and an instance made with fontTools keeps the VF's
family name, so a style that asks for "Montserrat ExtraBold" silently falls back
to Thin and prints a 1 px hairline. This writes an 800-weight static cut with its
own family name, which libass matches exactly.

    .venv/bin/python3 scripts/fonts/make_cap_font.py

Output: sdk/monarch_blender_v16/fonts/MonarchCap-ExtraBold.ttf (committed, 375 kB).
"""
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "sdk/monarch_blender_v16/fonts/Montserrat-VF.ttf"
DST = ROOT / "sdk/monarch_blender_v16/fonts/MonarchCap-ExtraBold.ttf"

if __name__ == "__main__":
    inst = instantiateVariableFont(TTFont(SRC), {"wght": 800}, inplace=False)
    name = inst["name"]
    for rec in list(name.names):
        if rec.nameID in (1, 3, 4, 6, 16, 17, 21, 22):
            name.removeNames(nameID=rec.nameID)
    for nid, txt in {1: "MonarchCap ExtraBold", 2: "Regular",
                     3: "9.000;MONO;MonarchCap-ExtraBold", 4: "MonarchCap ExtraBold",
                     5: "Version 9.000", 6: "MonarchCap-ExtraBold",
                     16: "MonarchCap ExtraBold", 17: "ExtraBold"}.items():
        name.setName(txt, nid, 3, 1, 0x409)
        name.setName(txt, nid, 1, 0, 0)
    inst.save(DST)
    print(f"wrote {DST} ({DST.stat().st_size / 1024:.0f} kB)")
