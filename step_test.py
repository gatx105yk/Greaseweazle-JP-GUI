# -*- coding: utf-8 -*-
"""ヘッド移動（STEP信号）の音チェック。ゆっくり大きく動かして、耳で確認できるようにする。"""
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
BAR = "=" * 58
BAD = ("Command Failed", "FATAL", "Error:", "EXC:")


def run(args, timeout=120):
    try:
        r = subprocess.run([GW] + args, capture_output=True, text=True,
                           errors="replace", timeout=timeout,
                           creationflags=0x08000000)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return "EXC: %r" % (e,)


def main():
    print(BAR)
    print("  ヘッド移動（STEP信号）音チェック")
    print(BAR)
    print()
    if not os.path.isfile(GW):
        print("[NG] gw.exe が見つかりません: " + GW)
        return
    out = run(["info"], timeout=30)
    if "Model" not in out:
        print("[NG] Greaseweazle基板が見つかりません。")
        print("     USBケーブルを挿し直してください。")
        print("     （ドライブの配線ではなく、PCと基板の接続の問題です）")
        print()
        print(out.strip())
        return

    # 応答するドライブ番号を先に探す。ここを 0 で決め打ちすると、
    # 番号が違うだけで「STEP信号が届いていない」と誤診断してしまう。
    print("  応答するドライブ番号を探しています...")
    drive = ""
    for d in ("0", "a", "b", "1", "2"):
        o = run(["seek", "--drive=" + d, "0"], timeout=40)
        if not any(w in o for w in BAD):
            drive = d
            break
    if not drive:
        print()
        print("[NG] どの番号でもドライブが応答しません。")
        print("     STEP信号より手前の問題です。")
        print("     ドライブの電源・34ピンの向き・ジャンパを確認してください。")
        return
    print("  → ドライブ番号 %s が応答しました。これで試します。" % drive)
    print()
    print("  わざと1ステップ50msまで遅くして、ヘッドを大きく往復させます。")
    print("  ドライブに耳を近づけてください。")
    print()
    print("  【正常】 カタカタカタ... と連続した音がする")
    print("  【異常】 完全に無音（STEP信号が届いていない）")
    print()
    try:
        input("  準備ができたら Enter を押してください...")
    except Exception:
        pass
    print()
    run(["delays", "--step", "50000"])
    fails = 0
    try:
        for i in (1, 2, 3):
            print("   [%d/3] シリンダ 0 → 76 → 0 ..." % i)
            for tgt in ("76", "0"):
                o = run(["seek", "--drive=" + drive, tgt])
                if any(w in o for w in BAD):
                    fails += 1
                    last = (o.strip().splitlines() or [""])[-1]
                    print("        [NG] " + last[:70])
    finally:
        run(["delays", "--step", "10000"])   # 既定値に戻す
    print()
    print(BAR)
    if fails:
        print("  seek が %d 回失敗しました。ヘッドは動いていません。" % fails)
        print("  → 音の有無で判断する以前の問題です。電源・配線・ジャンパを確認してください。")
    else:
        print("  音がした   → STEP信号は届いています。ここは正常です。")
        print("             それでも読めない場合は TRK00信号側（終端抵抗VC）を疑ってください。")
        print("  無音だった → STEP信号が届いていない。配線・ジャンパを疑う")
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
