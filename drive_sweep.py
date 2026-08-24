# -*- coding: utf-8 -*-
"""ドライブ番号 全スイープ ― どの --drive= でドライブが応答するかを一括判定する。"""
import os, sys, subprocess

try:
    sys.stdout.reconfigure(encoding="cp932", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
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


GW = find_gw()
# GUI(GW_かんたんGUI.py)の並びと揃える。ここがずれると、
# 同じ配線なのにツールごとに違う番号を勧めてしまう。
DRIVES = ["0", "a", "b", "1", "2"]
BAR = "=" * 58


def run(args):
    try:
        r = subprocess.run([GW] + args, capture_output=True, text=True,
                           errors="replace", timeout=60,
                           creationflags=0x08000000)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return "EXC: %r" % (e,)


def main():
    print(BAR)
    print("  ドライブ番号 全スイープ")
    print(BAR)
    print()
    if not os.path.isfile(GW):
        print("[NG] gw.exe が見つかりません:")
        print("     " + GW)
        return
    out = run(["info"])
    if "Model" not in out:
        print("[NG] Greaseweazle基板が見つかりません。")
        print("     USBケーブルを挿し直してください。")
        print()
        print(out.strip())
        return
    for line in out.splitlines():
        if ("Model" in line) or ("Port" in line):
            print("  " + line.strip())
    print()
    print("  5パターンを順に試します...")
    print()
    hit = []
    for d in DRIVES:
        sys.stdout.write("   --drive=%-2s ... " % d)
        sys.stdout.flush()
        o = run(["seek", "--drive=" + d, "0"])
        if ("Command Failed" in o) or ("Error" in o) or ("EXC:" in o):
            print("反応なし")
        else:
            print("★★★ 反応あり！成功 ★★★")
            hit.append(d)
    print()
    print(BAR)
    if hit:
        print("  ★ 成功しました！ 使える番号: " + " / ".join(hit))
        print("  GUIの「ドライブ番号」を  %s  にしてください。" % hit[0])
        if len(hit) >= 2:
            print()
            print("  ※ 複数の番号が反応するのは正常です。")
            print("     ケーブル上の同じ信号線を別名で呼んでいるだけなので、")
            print("     どれを選んでも同じ動きになります。")
        if len(hit) == len(DRIVES):
            print()
            print("  ※ ただし【全部】反応した場合は要注意です。")
            print("     信号がGNDに短絡している可能性があります（カードエッジの裏挿しなど）。")
    else:
        print("  × どの番号でも反応なし。")
        print()
        print("  次に疑う順番:")
        print("    1. 変換基板のジャンパ … Straight 側に【4個】挿さっているか")
        print("    2. カードエッジの挿し込み・ずれ (KEY SLOT)")
        print("    3. ドライブの電源 (+12V / +5V)")
        print("    4. ドライブ側 VC(終端抵抗)=ON  /  DX=0")
    print(BAR)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("[FATAL] %r" % (e,))
    print()
    try:
        input("Enterキーで終了します...")
    except Exception:
        pass
