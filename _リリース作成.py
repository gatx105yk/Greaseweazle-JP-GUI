# -*- coding: utf-8 -*-
"""配布用の zip を 2 本つくる。

  Greaseweazle-かんたんツール-vX.X.zip         … exe版（Python不要）
  Greaseweazle-かんたんツール-vX.X-source.zip  … ソース版（中身が読める）

exe は PyInstaller で作る。--skip-exe を付けると前回の exe を使い回す。
使い方:  python _リリース作成.py
"""
import os
import re
import io
import sys
import shutil
import zipfile
import subprocess

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
GUI = os.path.join(HERE, "GW_かんたんGUI.py")
ICON = os.path.join(HERE, "icon.ico")
VERINFO = os.path.join(HERE, "_バージョン情報.txt")
GWDIR = "greaseweazle-1.23"
WORK = os.path.join(HERE, "_作業")
OUTDIR = os.path.join(HERE, "_配布")

# ソース版に入れるもの
SRC_FILES = [
    "GW_かんたんGUI.py", "起動.bat", "セットアップ.bat",
    "setup_check.py", "_mkshortcut.py",
    "drive_sweep.py", "step_test.py", "select_watch.py",
    "ドライブ番号スイープ.bat", "ヘッド移動テスト.bat",
    "5インチ_通電テスト.bat", "LED選択チェック.bat",
    "icon.ico", "README.md", "LICENSE",
    # 自分で exe をビルドし直せるように、作成手順そのものを同梱する
    "_リリース作成.py", "_バージョン情報.txt",
]
# exe版に入れるもの（exe と _internal は別途コピー）
EXE_FILES = ["README.md", "LICENSE"]


def version():
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', io.open(GUI, encoding="utf-8").read(), re.M)
    if not m:
        sys.exit("GW_かんたんGUI.py から VERSION を読めませんでした")
    return m.group(1)


def build_exe():
    """PyInstaller で onedir の exe を作る。戻り値は dist の中のフォルダ。

    --use-dist <フォルダ> を付けると、ビルドせずにそのフォルダの
    GreaseweazleTool.exe と _internal をそのまま使う。
    PyInstaller は同じソースからでも毎回違うバイナリを作るため、
    VirusTotal に出した exe をそのまま配りたい時に使う。"""
    if "--use-dist" in sys.argv:
        d = sys.argv[sys.argv.index("--use-dist") + 1]
        if not os.path.isfile(os.path.join(d, "GreaseweazleTool.exe")):
            sys.exit("--use-dist の中に GreaseweazleTool.exe がありません: " + d)
        print("exe は作り直さず、既存のものを使います:")
        print("  " + d)
        return d
    entry = os.path.join(WORK, "GreaseweazleTool.py")
    shutil.copyfile(GUI, entry)          # exe の名前を決めるためファイル名を変える
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed",
           "--name", "GreaseweazleTool",
           "--icon", ICON,
           # バージョン情報が空の exe は「正体不明」に見え、
           # ウイルス対策ソフトの機械学習判定に引っかかりやすい
           "--version-file", VERINFO,
           "--add-data", ICON + os.pathsep + ".",
           "--distpath", os.path.join(WORK, "dist"),
           "--workpath", os.path.join(WORK, "work"),
           "--specpath", WORK, entry]
    print("PyInstaller を実行中… （1分ほどかかります）")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        sys.exit("exe のビルドに失敗しました")
    return os.path.join(WORK, "dist", "GreaseweazleTool")


def zipdir(folder, zippath, topname):
    n = 0
    with zipfile.ZipFile(zippath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, dirs, files in os.walk(folder):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(root, f)
                rel = os.path.relpath(full, folder)
                z.write(full, os.path.join(topname, rel))
                n += 1
    return n


def main():
    v = version()
    print("バージョン %s" % v)
    for p in (WORK, OUTDIR):
        os.makedirs(p, exist_ok=True)
    if not os.path.exists(ICON):
        sys.exit("icon.ico がありません")

    # ---------------- ソース版 ----------------
    name_s = "Greaseweazle-かんたんツール-v%s-source" % v
    dst = os.path.join(WORK, name_s)
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    for f in SRC_FILES:
        src = os.path.join(HERE, f)
        if not os.path.exists(src):
            sys.exit("見つかりません: " + f)
        shutil.copyfile(src, os.path.join(dst, f))
    shutil.copytree(os.path.join(HERE, GWDIR), os.path.join(dst, GWDIR))
    shutil.copyfile(os.path.join(HERE, "_リリース素材", "はじめにお読みください_source.txt"),
                    os.path.join(dst, "はじめにお読みください.txt"))
    shutil.copytree(os.path.join(HERE, "_リリース素材"),
                    os.path.join(dst, "_リリース素材"))
    zs = os.path.join(OUTDIR, name_s + ".zip")
    n = zipdir(dst, zs, name_s)
    print("  ソース版  %s  (%d ファイル / %.1f MB)" % (os.path.basename(zs), n,
                                                      os.path.getsize(zs) / 1048576.0))

    # ---------------- exe版 ----------------
    distdir = build_exe()
    name_e = "Greaseweazle-かんたんツール-v%s" % v
    dst = os.path.join(WORK, name_e)
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    shutil.copyfile(os.path.join(distdir, "GreaseweazleTool.exe"),
                    os.path.join(dst, "GreaseweazleTool.exe"))
    shutil.copytree(os.path.join(distdir, "_internal"), os.path.join(dst, "_internal"))
    for f in EXE_FILES:
        shutil.copyfile(os.path.join(HERE, f), os.path.join(dst, f))
    shutil.copytree(os.path.join(HERE, GWDIR), os.path.join(dst, GWDIR))
    shutil.copyfile(os.path.join(HERE, "_リリース素材", "はじめにお読みください_exe.txt"),
                    os.path.join(dst, "はじめにお読みください.txt"))
    ze = os.path.join(OUTDIR, name_e + ".zip")
    n = zipdir(dst, ze, name_e)
    print("  exe版     %s  (%d ファイル / %.1f MB)" % (os.path.basename(ze), n,
                                                      os.path.getsize(ze) / 1048576.0))
    print("\n完成: %s" % OUTDIR)


if __name__ == "__main__":
    main()
