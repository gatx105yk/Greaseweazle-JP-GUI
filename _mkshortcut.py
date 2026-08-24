# -*- coding: utf-8 -*-
"""デスクトップにショートカットを作る（セットアップ.bat から呼ばれます）"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "起動.bat")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
LINK = os.path.join(DESKTOP, "Greaseweazle かんたんツール.lnk")

def q(s):
    return chr(34) + s + chr(34)

body = [
    'Set sh = CreateObject("WScript.Shell")',
    "Set s = sh.CreateShortcut(" + q(LINK) + ")",
    "s.TargetPath = " + q(TARGET),
    "s.WorkingDirectory = " + q(HERE),
    's.Description = "Greaseweazle かんたんツール（フロッピー吸い出し）"',
]
ICON = os.path.join(HERE, "icon.ico")
if os.path.exists(ICON):
    body.append("s.IconLocation = " + q(ICON) + " & \",0\"")
body.append("s.Save")
vbs = os.path.join(os.environ.get("TEMP", HERE), "_gw_mkshortcut.vbs")
open(vbs, "wb").write((chr(13) + chr(10)).join(body).encode("cp932"))
rc = os.system("cscript //nologo " + q(vbs))
try:
    os.remove(vbs)
except Exception:
    pass
print("  " + ("[OK] " if os.path.exists(LINK) else "[NG] ") + LINK)
