# -*- coding: utf-8 -*-
"""導入チェック：Python・tkinter・gw.exe・基板の接続を順に確認し、ショートカットを作る。"""
import os, sys, subprocess

try:
    sys.stdout.reconfigure(encoding="cp932", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
BAR = "=" * 58
ng = []


def find_gw():
    """gw.exe を探す（版番号に依存しない）"""
    direct = os.path.join(HERE, "gw.exe")
    if os.path.isfile(direct):
        return direct
    try:
        for name in sorted(os.listdir(HERE), reverse=True):
            cand = os.path.join(HERE, name, "gw.exe")
            if os.path.isfile(cand):
                return cand
    except OSError:
        pass
    return ""


print(BAR)
print("  Greaseweazle かんたんツール  導入チェック")
print(BAR)
print()

# 1. Python
v = sys.version_info
print("  [1] Python %d.%d.%d" % (v[0], v[1], v[2]))
if v < (3, 8):
    print("      [NG] 3.8 以降が必要です。新しい Python を入れてください。")
    ng.append("Python が古い")
else:
    print("      [OK]")

# 2. tkinter（Store版や tcl/tk 未選択のインストールだと入っていない）
print("  [2] tkinter（画面表示に必要）")
try:
    import tkinter  # noqa: F401
    print("      [OK]")
except Exception as e:
    print("      [NG] tkinter がありません（%s）" % type(e).__name__)
    print("           python.org の公式インストーラで入れ直してください。")
    print("           インストール時に『tcl/tk and IDLE』のチェックを外さないこと。")
    ng.append("tkinter が無い")

# 3. gw.exe
print("  [3] gw.exe")
GW = find_gw()
if GW:
    print("      [OK] " + GW)
else:
    print("      [NG] 見つかりません。")
    print("           Greaseweazle Host Tools の win64 zip を展開して、")
    print("           このフォルダの中に置いてください。")
    print("           https://github.com/keirf/greaseweazle/releases")
    ng.append("gw.exe が無い")

# 4. 基板の接続（任意）
print("  [4] Greaseweazle 基板の接続")
if not GW:
    print("      [--] gw.exe が無いので確認できません")
else:
    try:
        r = subprocess.run([GW, "info"], capture_output=True, text=True,
                           errors="replace", timeout=20,
                           creationflags=0x08000000)
        out = (r.stdout or "") + (r.stderr or "")
        if "Model" in out:
            for line in out.splitlines():
                if ("Model" in line) or ("Port" in line) or ("Firmware" in line):
                    print("      " + line.strip())
            print("      [OK]")
        else:
            print("      [--] 見つかりません（USB未接続なら、これで正常です）")
    except Exception as e:
        print("      [--] 確認できませんでした（%s）" % type(e).__name__)

# 5. ショートカット
print("  [5] デスクトップにショートカットを作成")
mk = os.path.join(HERE, "_mkshortcut.py")
if os.path.isfile(mk):
    try:
        subprocess.run([sys.executable, mk], timeout=60)
    except Exception as e:
        print("      [NG] 失敗しました（%s）" % type(e).__name__)
else:
    print("      [--] _mkshortcut.py がありません")

print()
print(BAR)
if ng:
    print("  未解決の項目があります: " + " / ".join(ng))
    print("  上の [NG] の指示にしたがって直してから、もう一度実行してください。")
else:
    print("  ★ すべて準備できました。")
    print("    デスクトップの「Greaseweazle かんたんツール」から起動できます。")
print(BAR)
print()
try:
    input("Enterキーで終了します...")
except Exception:
    pass
