# -*- coding: utf-8 -*-
"""ドライブ選択(DRIVE SELECT)が届いているかを、LEDを見ながら1番号ずつ確認する。"""
import os, sys, time, subprocess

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
HOLD = 6.0          # 1番号あたり何秒つつくか
BAR = "=" * 58


def run(args, timeout=30):
    try:
        r = subprocess.run([GW] + args, capture_output=True, text=True,
                           errors="replace", timeout=timeout,
                           creationflags=0x08000000)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return "EXC: %r" % (e,)


def ask(q):
    while True:
        try:
            a = input(q).strip().lower()
        except Exception:
            return False
        if a in ("y", "yes", "1", "h", "はい"):
            return True
        if a in ("n", "no", "0", "i", "いいえ"):
            return False
        print("      y か n を入れてください。")


def main():
    print(BAR)
    print("  ドライブ選択(DRIVE SELECT) 到達チェック")
    print(BAR)
    print()
    if not os.path.isfile(GW):
        print("[NG] gw.exe が見つかりません: " + GW)
        return
    out = run(["info"], timeout=30)
    if "Model" not in out:
        print("[NG] Greaseweazle基板が見つかりません。")
        print("     USBケーブルを挿し直してください。")
        print("     （LEDが光らないのは、ドライブではなく基板が繋がっていないためです）")
        print()
        print(out.strip())
        return
    print("  5つの番号を1つずつ、%.0f秒かけて呼び出します。" % HOLD)
    print("  そのあいだ ドライブの【アクセスランプ】を見ていてください。")
    print()
    print("  ※ 常時点きっぱなしの場合は、それは選択ではなく短絡です。")
    print("     その時は全部 y になるので、最後にそう表示します。")
    print()
    try:
        input("  準備ができたら Enter ...")
    except Exception:
        pass
    lit = []
    for d in DRIVES:
        print()
        print("  ---- いまから drive=%s を呼びます。LEDを見てください ----" % d)
        t0 = time.time()
        while time.time() - t0 < HOLD:
            run(["seek", "--drive=" + d, "0"])
        if ask("      drive=%s のとき LEDは光りましたか? (y/n): " % d):
            lit.append(d)
    print()
    print(BAR)
    if not lit:
        print("  × どの番号でもLEDが光らない")
        print("     = 選択信号がドライブまで届いていない。")
        print()
        print("     疑う順番:")
        print("       1. 変換基板のジャンパ … Straight 側に【4個】揃っているか")
        print("       2. 逆に Twist 側に4個で試す")
        print("       3. ドライブ側の DX(ユニット番号) を 0 にする")
    elif len(lit) == len(DRIVES):
        print("  ! 全番号で光った = 選択線がGNDに短絡している疑い")
        print("     カードエッジの向き・ずれを確認してください。")
    else:
        print("  ★ 選択が届いています！ 光った番号: " + " / ".join(lit))
        print("     この番号でヘッドが動かないなら、次は STEP 信号の問題です。")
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
