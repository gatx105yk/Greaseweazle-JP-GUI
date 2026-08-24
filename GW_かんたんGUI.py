# -*- coding: utf-8 -*-
"""
Greaseweazle かんたんGUI (日本語)
================================
gw.exe をGUIから操作するツール。フロッピーの「読み取り／保存」専用。
安全のため、書き込み(write)と消去(erase)の機能はあえて入れていません。

使い方: 起動.bat をダブルクリック
"""

import os
import re
import sys
import time
import queue
import threading
import subprocess
import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

VERSION = "1.9"
# exe化(PyInstaller)されると __file__ は展開先を指すので、exe自身の場所を使う
if getattr(sys, "frozen", False):
    HERE = os.path.dirname(os.path.abspath(sys.executable))
else:
    HERE = os.path.dirname(os.path.abspath(__file__))


def find_gw():
    """gw.exe を自動で探す"""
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

DRIVES = [
    ("0  … ストレートケーブル + DS0 (旧ドライブ)", "0"),
    ("A  … まずこれ（3.5インチ全般 / 5インチ例: FD1155D は DX=1）", "a"),
    ("B  … ストレートケーブル + PC用ドライブ", "b"),
    ("1  … その他 Shugart ユニット", "1"),
    ("2  … その他 Shugart ユニット（A と同じ pin 14）", "2"),
]

FORMATS = [
    ("PC-98  2HD (1.2MB)", "pc98.2hd"),
    ("PC-98  2DD (640KB)", "pc98.2dd"),
    ("PC-98  2D  (320KB)", "pc98.2d"),
    ("PC-98  2HS", "pc98.2hs"),
    ("PC-98  N88-BASIC (HD)", "pc98.n88basic.hd"),
    ("PC/AT  1.44MB", "ibm.1440"),
    ("PC/AT  1.2MB", "ibm.1200"),
    ("PC/AT  720KB", "ibm.720"),
    ("PC/AT  360KB", "ibm.360"),
    ("自動判別（PC/AT系のみ・PC-98不可）", "ibm.scan"),
]

FLUX_TYPES = [("SuperCard Pro フラックス", "*.scp"), ("HFE", "*.hfe"), ("すべて", "*.*")]
# gw が「書き出せる」画像形式のみ（.d88 / .nfd / .fdi / .dim は読み込み専用なので不可）
IMAGE_TYPES = [("PC-98 HDM （エミュ用・推奨）", "*.hdm"),
               ("ベタイメージ IMG", "*.img"),
               ("HFE", "*.hfe"), ("すべて", "*.*")]

BG_INFO = "#eef4fb"
BG_OK = "#e8f6ec"
BG_NG = "#fdecea"

# gw の出力を解析する正規表現
RE_RANGE = re.compile(r"c=(\d+)-(\d+):h=(\d+)-(\d+)")
RE_TRACK = re.compile(r"^T(\d+)\.(\d+):")
RE_SECT = re.compile(r"Found (\d+) sectors of (\d+)")
# 例: "T66.0: IBM MFM (17/18 sectors) from Raw Flux (...)"
RE_TSECT = re.compile(r"^T(\d+)\.(\d+):.*?\((\d+)/(\d+) sectors\)")

# gw.exe の出力は英語なので、日本語の説明を添える
MSG_JA = [
    ("No Index",
     "インデックス信号が来ていません → ディスクが入っていない／回っていない可能性"),
    ("Track 0 not found",
     "ドライブが応答しません → ドライブ番号・34ピンの向き・電源を確認"),
    ("Unrecognised file suffix",
     "対応していない拡張子です → .scp / .hdm / .img などを指定してください"),
    ("Cannot create",
     "この形式では書き出せません → PC-98は .hdm、PC/ATは .img を使ってください"),
    ("Cannot find the Greaseweazle",
     "Greaseweazle が見つかりません → USBケーブルを挿し直してください"),
    ("could not open port",
     "COMポートを開けません → 別の処理が使用中か、USBの挿し直しが必要です"),
    ("FATAL ERROR",
     "致命的なエラーが起きました（下の行が理由です）"),
    ("Resetting drive",
     "ドライブをリセットしています"),
    ("Failed to seek",
     "ヘッドの移動に失敗しました"),
]


def ja_note(line):
    """gw の英語メッセージに日本語の補足を返す（無ければ None）"""
    for key, note in MSG_JA:
        if key in line:
            return note
    m = re.match(r"Reading c=(\d+)-(\d+):h=(\d+)-(\d+) revs=(\d+)", line)
    if m:
        c0, c1, h0, h1, r = m.groups()
        return ("シリンダ %s〜%s、面 %s〜%s を各 %s 回転ぶん読み取ります"
                % (c0, c1, h0, h1, r))
    m = re.match(r"Converting c=(\d+)-(\d+)", line)
    if m:
        return "読み取り済みのデータを画像ファイルに変換しています"
    m = re.match(r"Format (\S+)", line)
    if m:
        return "使用するフォーマット: " + m.group(1)
    m = re.match(r"Rate: ([\d.]+) rpm", line)
    if m:
        return "ディスクの回転数です（3.5インチ=約300 / 5インチ2HD=約360 が正常）"
    return None


class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Greaseweazle かんたんツール  v" + VERSION)
        self.geometry("960x820")
        self.minsize(860, 700)

        # ウィンドウ左上とタスクバーのアイコン。
        # exeに同封したものを使うが、exeの隣に置けば差し替えられる。
        # 見つからなくても動作には影響しない。
        for _d in (HERE, getattr(sys, "_MEIPASS", "")):
            _ico = os.path.join(_d, "icon.ico") if _d else ""
            if _ico and os.path.exists(_ico):
                try:
                    self.iconbitmap(default=_ico)
                except Exception:
                    pass
                break

        self.proc = None
        self.q = queue.Queue()
        self.running = False
        self.total_tracks = 0
        self.done_tracks = 0
        self.t_start = None
        self.was_stopped = False
        self.sec_got = 0
        self.sec_tot = 0
        self.bad_tracks = []
        self.notify_job = None
        self.quiet_run = False
        self.last_ok = True
        self.last_err_text = ""

        self._make_style()
        self._build()
        self._sync_mode()      # 既定は生フラックス。リトライ欄を初回から無効にする
        self.after(100, self._pump)
        self.after(500, self._tick)
        self.log_head("Greaseweazle かんたんツール v" + VERSION)
        self.log_info("非公式ツールです。Greaseweazle本体(Keir Fraser氏)・各基板の作者とは関係がありません。")
        self.log_info("不具合や質問を、それらの作者に問い合わせないでください。")
        if not GW:
            self.log_err("gw.exe が見つかりません。greaseweazle-*/ フォルダに置いてください。")
        else:
            self.log_info("gw.exe: " + GW)
            self.check_device()

    # ---------------- 例外の捕捉（pythonwだと画面に出ないため） ----------------

    def report_callback_exception(self, exc, val, tb):
        import traceback
        msg = "".join(traceback.format_exception(exc, val, tb))
        try:
            self.log_err("内部エラーが発生しました")
            for ln in msg.rstrip().splitlines():
                self._put("    " + ln, "err")
        except Exception:
            pass
        try:
            with open(os.path.join(HERE, "gw_gui_error.log"), "a", encoding="utf-8") as f:
                f.write("[" + datetime.datetime.now().isoformat(" ", "seconds") + "]\n" + msg + "\n")
        except Exception:
            pass
        try:
            self.running = False
            self._set_busy(False)
            self.prog_finish(False)
        except Exception:
            pass

    # ---------------- 見た目 ----------------

    def _make_style(self):
        self.font_ui = ("Yu Gothic UI", 10)
        self.font_big = ("Yu Gothic UI", 11, "bold")
        self.font_log = ("Consolas", 10)
        st = ttk.Style(self)
        try:
            st.theme_use("vista")
        except tk.TclError:
            pass
        for w in ("TLabel", "TButton", "TRadiobutton", "TCheckbutton"):
            st.configure(w, font=self.font_ui)
        st.configure("TLabelframe.Label", font=self.font_big)
        st.configure("Big.TButton", font=("Yu Gothic UI", 11, "bold"), padding=8)

    def _cb_width(self, texts):
        """Combobox の幅を、文字数ではなく実際の描画幅から決める。
        width= は「フォントの文字数」単位なので、日本語（1文字が2文字分の幅）を
        len() で数えると必ず足りずに右端が切れる。"""
        import tkinter.font as _tkf
        f = _tkf.Font(font=self.font_ui)
        need = max(f.measure(t) for t in texts)
        unit = max(1, f.measure("0"))
        return need // unit + 3

    def _build(self):
        pad = dict(padx=10, pady=5)

        # 1. 接続
        f0 = ttk.LabelFrame(self, text=" 1. 接続 ")
        f0.pack(fill="x", **pad)
        self.lbl_dev = tk.Label(f0, text="確認中…", anchor="w", justify="left",
                                font=self.font_ui, bg=BG_INFO, padx=10, pady=8)
        self.lbl_dev.pack(side="left", fill="x", expand=True, padx=8, pady=8)
        ttk.Button(f0, text="接続を確認", command=self.check_device).pack(side="right", padx=8)

        # 2. ドライブ
        f1 = ttk.LabelFrame(self, text=" 2. ドライブ設定 ")
        f1.pack(fill="x", **pad)
        row = ttk.Frame(f1); row.pack(fill="x", padx=8, pady=8)
        ttk.Label(row, text="ドライブ指定:").pack(side="left")
        self.cb_drive = ttk.Combobox(row, state="readonly",
                                     width=self._cb_width([d[0] for d in DRIVES]),
                                     values=[d[0] for d in DRIVES], font=self.font_ui)
        self.cb_drive.current(1)
        self.cb_drive.pack(side="left", padx=8)
        ttk.Button(row, text="正しい番号を自動で探す", command=self.auto_drive).pack(side="left", padx=6)
        ttk.Label(f1, text="※ 分からなければ「自動で探す」を押してください。順に試して当たりを見つけます。",
                  foreground="#555").pack(anchor="w", padx=12, pady=(0, 8))

        # 3. 動作テスト
        f2 = ttk.LabelFrame(self, text=" 3. 動作テスト ")
        f2.pack(fill="x", **pad)
        r2 = ttk.Frame(f2); r2.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Button(r2, text="ヘッドを動かす", width=18, command=self.do_seek).pack(side="left")
        ttk.Label(r2, text="ディスク不要。カタカタ音がすれば配線・電源・設定すべて正常",
                  foreground="#555").pack(side="left", padx=10)
        r3 = ttk.Frame(f2); r3.pack(fill="x", padx=8, pady=(0, 10))
        ttk.Button(r3, text="回転数を測る", width=18, command=self.do_rpm).pack(side="left")
        ttk.Label(r3, text="要ディスク。約300rpm(3.5\") / 360rpm(5\"2HD) が出れば完璧",
                  foreground="#555").pack(side="left", padx=10)

        # 4. 吸い出し
        f3 = ttk.LabelFrame(self, text=" 4. 吸い出し（読み取り専用・書き込みはしません） ")
        f3.pack(fill="x", **pad)
        self.mode = tk.StringVar(value="flux")
        ttk.Radiobutton(f3, variable=self.mode, value="flux", command=self._sync_mode,
                        text="そのまま保存（生フラックス .scp）　★保存目的ならこちら"
                        ).pack(anchor="w", padx=12, pady=(8, 0))
        ttk.Label(f3, text="　　磁気情報を丸ごと記録。プロテクトや特殊フォーマットも残せます。",
                  foreground="#555").pack(anchor="w", padx=12)
        ttk.Radiobutton(f3, variable=self.mode, value="image", command=self._sync_mode,
                        text="画像ファイルに変換して保存（.hdm / .img）"
                        ).pack(anchor="w", padx=12, pady=(6, 0))
        ttk.Label(f3, text="　　エミュレータですぐ使える形式。フォーマットが合わないと失敗します。",
                  foreground="#555").pack(anchor="w", padx=12)

        # フォーマット欄の幅は、実際のフォントで測って決める。
        # len() は日本語を1文字と数えるため、そのまま使うと足りずに文字が潰れる。
        # （最長の「自動判別（PC/AT系のみ・PC-98不可）」は len=19 だが表示幅は34相当）
        _fmt_w = self._cb_width([x[0] for x in FORMATS])

        r4 = ttk.Frame(f3); r4.pack(fill="x", padx=28, pady=(6, 2))
        ttk.Label(r4, text="フォーマット:").pack(side="left")
        self.cb_fmt = ttk.Combobox(r4, state="disabled", width=_fmt_w,
                                   values=[f[0] for f in FORMATS], font=self.font_ui)
        self.cb_fmt.current(0)
        self.cb_fmt.pack(side="left", padx=8)

        r4a = ttk.Frame(f3); r4a.pack(fill="x", padx=28, pady=(0, 6))
        self.lbl_retry = ttk.Label(r4a, text="リトライ:")
        self.lbl_retry.pack(side="left")
        self.sp_retry = ttk.Spinbox(r4a, from_=0, to=20, width=4, font=self.font_ui)
        self.sp_retry.set(3)
        self.sp_retry.pack(side="left", padx=(4, 0))
        self.lbl_retry_note = ttk.Label(r4a, text="")
        self.lbl_retry_note.pack(side="left", padx=(6, 0))
        self.var_probe = tk.BooleanVar(value=True)
        ttk.Checkbutton(r4a, text="先に2シリンダで動作確認（推奨）",
                        variable=self.var_probe).pack(side="left", padx=16)

        r4b = ttk.Frame(f3); r4b.pack(fill="x", padx=28, pady=(0, 4))
        self.var_autochk = tk.BooleanVar(value=True)
        ttk.Checkbutton(r4b, text="吸い出したあと、自動で復元率を調べる（画像ファイルも作る）",
                        variable=self.var_autochk).pack(side="left")
        ttk.Label(r4b, text="← 生フラックスで保存しても、上のフォーマットで自動判定します",
                  foreground="#555").pack(side="left", padx=8)

        r5 = ttk.Frame(f3); r5.pack(fill="x", padx=12, pady=6)
        ttk.Label(r5, text="保存先:").pack(side="left")
        self.ent_out = ttk.Entry(r5, font=self.font_ui)
        self.ent_out.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(r5, text="参照…", command=self.pick_out).pack(side="left")

        r6 = ttk.Frame(f3); r6.pack(fill="x", padx=12, pady=(4, 10))
        self.btn_read = ttk.Button(r6, text="▶ 吸い出し開始", style="Big.TButton", command=self.do_read)
        self.btn_read.pack(side="left")
        self.btn_stop = ttk.Button(r6, text="■ 中止", command=self.do_stop, state="disabled")
        self.btn_reread = ttk.Button(r6, text="↻ 同じディスクをもう一度読む",
                                     command=self.do_reread, state="disabled")
        self.btn_stop.pack(side="left", padx=10)
        self.btn_reread.pack(side="left", padx=4)

        # ---- 進捗インジケーター ----
        fp = ttk.LabelFrame(self, text=" 進捗 ")
        fp.pack(fill="x", **pad)
        pr = ttk.Frame(fp); pr.pack(fill="x", padx=10, pady=(10, 4))
        self.pbar = ttk.Progressbar(pr, mode="determinate", maximum=100)
        self.pbar.pack(side="left", fill="x", expand=True)
        self.lbl_pct = ttk.Label(pr, text="0%", width=6, anchor="e")
        self.lbl_pct.pack(side="left", padx=8)
        pr2 = ttk.Frame(fp); pr2.pack(fill="x", padx=10, pady=(0, 10))
        self.lbl_prog = ttk.Label(pr2, text="待機中", foreground="#333")
        self.lbl_prog.pack(side="left")
        self.lbl_time = ttk.Label(pr2, text="", foreground="#666")
        self.lbl_time.pack(side="right")
        self.var_notify = tk.BooleanVar(value=True)
        ttk.Checkbutton(pr2, text="終わったら音とメッセージで知らせる",
                        variable=self.var_notify).pack(side="left", padx=20)

        # 5. 変換
        f5 = ttk.LabelFrame(self, text=" 5. 変換（吸い出し済みの .scp を画像ファイルにする） ")
        f5.pack(fill="x", **pad)
        c1 = ttk.Frame(f5); c1.pack(fill="x", padx=12, pady=(8, 4))
        ttk.Label(c1, text="変換元:").pack(side="left")
        self.ent_cin = ttk.Entry(c1, font=self.font_ui)
        self.ent_cin.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(c1, text="参照…", command=self.pick_conv_in).pack(side="left")
        c2 = ttk.Frame(f5); c2.pack(fill="x", padx=12, pady=(0, 10))
        ttk.Label(c2, text="フォーマット:").pack(side="left")
        self.cb_cfmt = ttk.Combobox(c2, state="readonly", width=26,
                                    values=[f[0] for f in FORMATS], font=self.font_ui)
        self.cb_cfmt.current(9)
        self.cb_cfmt.pack(side="left", padx=8)
        ttk.Button(c2, text="画像に変換", command=self.do_convert).pack(side="left", padx=8)
        ttk.Label(c2, text="※ 迷ったら「自動判別」。復元率が表示されます。",
                  foreground="#555").pack(side="left", padx=6)

        # ログ
        f4 = ttk.LabelFrame(self, text=" 実行ログ ")
        f4.pack(fill="both", expand=True, **pad)
        wrap = ttk.Frame(f4); wrap.pack(fill="both", expand=True, padx=8, pady=8)
        self.txt = tk.Text(wrap, height=10, font=self.font_log, wrap="none",
                           bg="#1e1e1e", fg="#dcdcdc", insertbackground="#dcdcdc")
        sb = ttk.Scrollbar(wrap, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for tag, col in (("cmd", "#6cf"), ("err", "#f77"), ("ok", "#7d7"),
                         ("info", "#aaa"), ("head", "#fd0")):
            self.txt.tag_config(tag, foreground=col)

        bar = ttk.Frame(self); bar.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(bar, text="ログを消す",
                   command=lambda: self.txt.delete("1.0", "end")).pack(side="right")
        ttk.Button(bar, text="保存先フォルダを開く", command=self.open_folder).pack(side="right", padx=8)

    def _sync_mode(self):
        # フォーマットは「画像で保存」にも「吸い出し後の自動チェック」にも使うので常に有効
        self.cb_fmt.configure(state="readonly")
        # リトライは「画像で保存」のときだけ意味がある。
        # 生フラックス保存では gw はセクタを解読しないので、成否の判定基準が無く、
        # --retries を渡しても何も起きない。誤解を避けるため入力できなくする。
        flux = (self.mode.get() == "flux")
        try:
            self.sp_retry.configure(state=("disabled" if flux else "normal"))
            self.lbl_retry.configure(foreground=("#999999" if flux else ""))
            self.lbl_retry_note.configure(
                text=("← 生フラックス保存では効きません" if flux else ""),
                foreground="#999999")
        except Exception:
            pass

    # ---------------- ログ ----------------

    def _put(self, text, tag=None):
        self.txt.insert("end", text + "\n", tag)
        self.txt.see("end")
        try:
            with open(os.path.join(HERE, "gw_gui.log"), "a", encoding="utf-8") as f:
                f.write(datetime.datetime.now().strftime("%H:%M:%S ") + text + "\n")
        except Exception:
            pass

    def log_head(self, s): self._put("=== " + s + " ===", "head")
    def log_cmd(self, s):  self._put("> " + s, "cmd")
    def log_err(self, s):  self._put("[エラー] " + s, "err")
    def log_ok(self, s):   self._put("[OK] " + s, "ok")
    def log_info(self, s): self._put(s, "info")

    # ---------------- 進捗 ----------------

    def prog_reset(self, label="準備中…"):
        self.total_tracks = 0
        self.done_tracks = 0
        self.sec_got = 0
        self.sec_tot = 0
        self.bad_tracks = []
        self.t_start = time.time()
        self.pbar.configure(mode="indeterminate", maximum=100)
        self.pbar.start(60)
        self.lbl_pct.configure(text="--")
        self.lbl_prog.configure(text=label)

    def prog_finish(self, ok=True):
        self.pbar.stop()
        self.pbar.configure(mode="determinate", maximum=100,
                            value=100 if ok else self.pbar["value"])
        self.lbl_pct.configure(text="100%" if ok else "中断")
        el = int(time.time() - self.t_start) if self.t_start else 0
        self.lbl_prog.configure(
            text=("完了" if ok else "中断") +
                 ("　（%d トラック / %d 秒）" % (self.done_tracks, el) if self.done_tracks else ""))
        self.t_start = None

    def _scan_progress(self, line):
        m = RE_RANGE.search(line)
        if m:
            c0, c1, h0, h1 = (int(x) for x in m.groups())
            self.total_tracks = (c1 - c0 + 1) * (h1 - h0 + 1)
            self.done_tracks = 0
            self.pbar.stop()
            self.pbar.configure(mode="determinate", maximum=self.total_tracks, value=0)
            self.lbl_prog.configure(text="0 / %d トラック" % self.total_tracks)
            return
        m = RE_TSECT.match(line)
        if m:
            c, h, g, t = (int(x) for x in m.groups())
            self.sec_got += g
            self.sec_tot += t
            if g < t:
                self.bad_tracks.append((c, h, g, t))
                self._put("      ★ シリンダ %d / 面 %d は %d/%d セクタしか読めません（%d個欠け）"
                          % (c, h, g, t, t - g), "err")
        m = RE_TRACK.match(line)
        if m and self.total_tracks:
            self.done_tracks += 1
            self.pbar.configure(value=self.done_tracks)
            pct = self.done_tracks * 100 // self.total_tracks
            self.lbl_pct.configure(text="%d%%" % pct)
            self.lbl_prog.configure(text="シリンダ %s / 面 %s　…　%d / %d トラック"
                                    % (m.group(1), m.group(2), self.done_tracks, self.total_tracks))
            return
        m = RE_SECT.search(line)
        if m:
            self.sec_got, self.sec_tot = int(m.group(1)), int(m.group(2))

    def _report_sectors(self):
        """読み取り／変換のあとに、復元率と読めなかった場所をまとめて出す"""
        if not self.sec_tot:
            return
        pct = self.sec_got * 100.0 / self.sec_tot
        line = "セクタ復元率: %d / %d (%.1f%%)" % (self.sec_got, self.sec_tot, pct)
        if self.sec_got == self.sec_tot:
            self.log_ok("★ " + line + "　── 完全に読み取れました")
            try:
                self.btn_reread.configure(state="disabled")
            except Exception:
                pass
        else:
            self._put("[!] " + line, "err")
            self._put("    読めなかった場所:", "err")
            for c, h, g, t in self.bad_tracks:
                self._put("      ・シリンダ %-3d 面 %d  … %d/%d セクタ（%d個欠け）"
                          % (c, h, g, t, t - g), "err")
            self._put("    ※ 100%にならない＝失敗、とは限りません:", "info")
            self._put("       ・コピープロテクト付きのディスクは、わざと読めない部分が"
                      "作ってあるので 100% になりません（正常です）", "info")
            self._put("       ・空き領域だけが読めない場合も、中のデータは無事です", "info")
            self._put("       ・磁性体が弱っている箇所は、読むたびに結果が変わります。"
                      "もう一度読むと取れることがあります", "info")
            self._put("       ・いずれの場合も、生フラックス(.scp)には元の信号が"
                      "そのまま残っています", "info")
            if getattr(self, "last_read", None):
                self._put("", None)
                self._put("    → もう一度読んでみますか？ "
                          "下の「↻ 同じディスクをもう一度読む」を押すと、"
                          "別名で読み直します（今のファイルは消しません）", "info")
                try:
                    self.btn_reread.configure(state="normal")
                except Exception:
                    pass

    def _notify(self, ok):
        """時間のかかる処理（吸い出し・変換）が終わったら音とメッセージで知らせる"""
        job = getattr(self, "notify_job", None)
        if not job or not self.var_notify.get():
            self.notify_job = None
            return
        self.notify_job = None
        title, path = job
        try:
            import winsound
            if ok:
                for f in (880, 1175, 1568):
                    winsound.Beep(f, 130)
            else:
                for _ in range(2):
                    winsound.Beep(400, 250)
        except Exception:
            self.bell()
        el = ""
        if self.done_tracks:
            el = "\n読み取り: %d トラック" % self.done_tracks
        if getattr(self, "sec_tot", 0):
            el += chr(10) + "セクタ復元率: %d / %d (%.1f%%)" % (
                self.sec_got, self.sec_tot, self.sec_got * 100.0 / self.sec_tot)
            if self.bad_tracks:
                el += chr(10) + "読めなかった場所: " + ", ".join(
                    "シリンダ%d/面%d" % (c, h) for c, h, _g, _t in self.bad_tracks[:5])
                if len(self.bad_tracks) > 5:
                    el += " ほか%d箇所" % (len(self.bad_tracks) - 5)
        if ok:
            size = ""
            try:
                if path and os.path.exists(path):
                    size = "\nサイズ: {:,} bytes".format(os.path.getsize(path))
            except Exception:
                pass
            self.attributes("-topmost", True)
            messagebox.showinfo(title + " 完了",
                                title + "が完了しました。" + el + size +
                                ("\n\n保存先:\n" + path if path else ""))
            self.attributes("-topmost", False)
        else:
            self.attributes("-topmost", True)
            messagebox.showerror(title + " 失敗",
                                 title + "に失敗しました。\n\n"
                                 "ログの赤い行に原因が出ています。")
            self.attributes("-topmost", False)

    def _tick(self):
        if self.running and self.t_start:
            el = int(time.time() - self.t_start)
            txt = "経過 %d:%02d" % (el // 60, el % 60)
            if self.total_tracks and self.done_tracks >= 3:
                rate = el / self.done_tracks
                rem = int(rate * (self.total_tracks - self.done_tracks))
                txt += "　残り約 %d:%02d" % (rem // 60, rem % 60)
            self.lbl_time.configure(text=txt)
        self.after(500, self._tick)

    # ---------------- 実行 ----------------

    def drive(self):
        return DRIVES[self.cb_drive.current()][1]

    def _run(self, args, done=None, quiet=False):
        if not GW:
            self.log_err("gw.exe が見つかりません")
            return False
        if self.running:
            self.log_err("いま別の処理が動いています")
            return False
        self.running = True
        self.was_stopped = False
        self.err_seen = False
        self.last_err_text = ""
        self.quiet_run = quiet
        self._set_busy(True)
        cmd = [GW] + args
        if not quiet:
            self.log_cmd(" ".join(('"' + a + '"') if " " in a else a for a in cmd))

        def worker():
            code = -1
            try:
                self.proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    cwd=os.path.dirname(GW), bufsize=0,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                buf = b""
                while True:
                    ch = self.proc.stdout.read(1)
                    if not ch:
                        break
                    if ch in (b"\n", b"\r"):
                        if buf:
                            self.q.put(("line", buf.decode("utf-8", "replace")))
                            buf = b""
                    else:
                        buf += ch
                if buf:
                    self.q.put(("line", buf.decode("utf-8", "replace")))
                code = self.proc.wait()
            except Exception as e:
                self.q.put(("err", repr(e)))
            finally:
                self.proc = None
                self.q.put(("done", code))
                if done:
                    self.q.put(("cb", (done, code)))

        threading.Thread(target=worker, daemon=True).start()
        return True

    def why_failed(self):
        """直前のエラー本文から、いちばんありそうな原因を日本語で返す。"""
        e = getattr(self, "last_err_text", "") or ""
        if "No Index" in e:
            return ["→ ディスクが入っていない／回っていない可能性が高いです。",
                    "   フロッピーを入れて、もう一度お試しください。",
                    "   （5インチはディスクの穴でインデックスを検出するので、",
                    "     ディスクを入れないと必ずこのエラーになります）"]
        if "Track 0 not found" in e:
            return ["→ ドライブが応答していません。ドライブ番号が違う可能性があります。",
                    "   「正しい番号を自動で探す」を押してください。",
                    "   それでも駄目なら、電源とケーブルの向き（1番ピン）を確認してください。"]
        if "Track0 signal asserted" in e:
            return ["→ ヘッドが動いていません。ケーブルの向き（1番ピン）が逆の可能性があります。",
                    "   5インチのカードエッジは裏返しでも挿さってしまうので要注意です。"]
        return ["→ 上の赤い行が原因です。",
                "   ドライブ番号が違う場合は「正しい番号を自動で探す」を押してください。"]

    def _pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "line":
                    # gw は失敗しても終了コード0を返すので、出力の文言で成否を判定する
                    if ("Command Failed" in val or "FATAL ERROR" in val
                            or "Unrecognised" in val or "Error:" in val):
                        self.err_seen = True
                        self.last_err_text = val
                    if not self.quiet_run:      # 自動判定中の生ログは隠す
                        self._put(val)
                        note = ja_note(val)     # 英語メッセージに日本語の説明を添える
                        if note:
                            self._put("        ↑ " + note, "info")
                        self._scan_progress(val)
                elif kind == "err":
                    self.log_err(val)
                    self.err_seen = True
                    self.last_err_text = val
                elif kind == "done":
                    self.running = False
                    self.last_ok = (val == 0) and not self.err_seen and not self.was_stopped
                    self._set_busy(False)
                    self.prog_finish(ok=self.last_ok)
                    if self.was_stopped:
                        self.log_err("中止しました")
                        messagebox.showwarning(
                            "中止しました",
                            "処理を途中で止めました。\n\n"
                            "Greaseweazleが応答しなくなることがあります。\n"
                            "その場合は USBケーブルを一度抜いて挿し直してください。")
                    elif self.quiet_run:
                        # 自動判定などの「試行」。失敗は正常な過程なので静かに表示する
                        self._put("      → " + ("反応あり" if self.last_ok else "反応なし"), "info")
                    elif self.last_ok:
                        self.log_ok("完了しました")
                        self._report_sectors()
                        self._notify(True)
                    else:
                        self._put("[うまくいきませんでした] 上の赤い行が原因です", "err")
                        self._notify(False)
                    self._put("")
                elif kind == "cb":
                    cb, _code = val
                    cb(self.last_ok)
        except queue.Empty:
            pass
        self.after(80, self._pump)

    def _set_busy(self, busy):
        for w in (self.btn_read,):
            w.configure(state="disabled" if busy else "normal")
        self.btn_stop.configure(state="normal" if busy else "disabled")

    def do_stop(self):
        if self.proc:
            self.was_stopped = True
            try:
                self.proc.terminate()
            except Exception:
                pass

    # ---------------- 各機能 ----------------

    def check_device(self):
        self.lbl_dev.configure(text="確認中…", bg=BG_INFO)
        self.update_idletasks()
        if not GW:
            self.lbl_dev.configure(text="gw.exe が見つかりません", bg=BG_NG)
            return
        try:
            r = subprocess.run([GW, "info"], capture_output=True, timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            out = (r.stdout + r.stderr).decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            self.lbl_dev.configure(
                text="✕ 応答がありません\n　USBケーブルを一度抜いて挿し直してください。", bg=BG_NG)
            return
        except Exception as e:
            self.lbl_dev.configure(text="確認できません: " + repr(e), bg=BG_NG)
            return
        if "Not found" in out or "Cannot find" in out or "PermissionError" in out:
            self.lbl_dev.configure(
                text="✕ Greaseweazle が見つかりません\n"
                     "　USBケーブルを挿し直してください。"
                     "（ドライブをボードから給電していると電力不足でこうなります）", bg=BG_NG)
        else:
            info = {}
            for line in out.splitlines():
                if ":" in line:
                    k, _, v = line.partition(":")
                    info[k.strip()] = v.strip()
            self.lbl_dev.configure(
                text="✓ 接続OK　" + info.get("Model", "Greaseweazle") +
                     "　（ポート " + info.get("Port", "?") +
                     " / ファーム " + info.get("Firmware", "?") + "）", bg=BG_OK)

    def auto_drive(self):
        """seek を総当たりして反応するドライブ番号を見つける"""
        self.log_head("ドライブ番号の自動判定")
        self.log_info("順に試します。当たりが見つかったら自動で設定します。")
        self.prog_reset("ドライブ番号を探しています…")
        idx = [0]

        def step(ok=None):
            if ok is True and idx[0] > 0:
                i = idx[0] - 1
                self.cb_drive.current(i)
                self.log_ok("★ ドライブ「%s」が反応しました → 設定しました" % DRIVES[i][1])
                self.prog_finish(True)
                return
            if idx[0] >= len(DRIVES):
                self.log_err("どれも反応しませんでした。電源・34ピンの向き・ジャンパを確認してください。")
                self.prog_finish(False)
                return
            d = DRIVES[idx[0]][1]
            idx[0] += 1
            self.log_info("  試行: --drive=" + d)
            self._run(["seek", "--drive", d, "40"], done=step, quiet=True)

        step()

    def do_seek(self):
        d = self.drive()
        self.log_head("ヘッド動作テスト（--drive=%s）" % d)
        self.prog_reset("ヘッドを動かしています…")

        def back(ok):
            if ok:
                self._run(["seek", "--drive", d, "0"])
            else:
                self.log_err("ドライブが反応しません。「正しい番号を自動で探す」を試してください。")
        self._run(["seek", "--drive", d, "40"], done=back)

    def do_rpm(self):
        self.log_head("回転数の測定（--drive=%s）" % self.drive())
        self.prog_reset("回転数を測っています…")
        self._run(["rpm", "--drive", self.drive()])

    def pick_out(self):
        types, ext = (FLUX_TYPES, ".scp") if self.mode.get() == "flux" else (IMAGE_TYPES, ".d88")
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        p = filedialog.asksaveasfilename(title="保存先を選んでください", defaultextension=ext,
                                         initialfile="disk_" + stamp + ext, filetypes=types)
        if p:
            self.ent_out.delete(0, "end")
            self.ent_out.insert(0, p)

    def open_folder(self):
        out = self.ent_out.get().strip()
        d = os.path.dirname(out) if out else HERE
        if os.path.isdir(d):
            os.startfile(d)

    def do_read(self):
        out = self.ent_out.get().strip().strip('"')
        if not out:
            messagebox.showwarning("保存先が未設定", "「参照…」で保存先のファイル名を決めてください。")
            return

        # フォルダだけ指定された場合はファイル名を補う
        want = ".scp" if self.mode.get() == "flux" else ".hdm"
        if out.endswith(("/", "\\")) or os.path.isdir(out):
            auto = "disk_" + datetime.datetime.now().strftime("%Y%m%d_%H%M") + want
            out = os.path.join(out, auto)
            self.ent_out.delete(0, "end"); self.ent_out.insert(0, out)
            self.log_info("保存先がフォルダだったので、ファイル名を補いました → " + auto)
        elif not os.path.splitext(out)[1]:
            out = out + want
            self.ent_out.delete(0, "end"); self.ent_out.insert(0, out)
            self.log_info("拡張子が無かったので " + want + " を付けました")

        parent = os.path.dirname(out)
        if parent and not os.path.isdir(parent):
            messagebox.showerror("保存先が見つかりません", "このフォルダがありません:\n\n" + parent)
            return
        if os.path.exists(out) and not messagebox.askyesno(
                "上書き確認", "同じ名前のファイルがあります。上書きしますか？\n\n" + out):
            return
        d = self.drive()
        retry = str(self.sp_retry.get())
        fmt = FORMATS[self.cb_fmt.current()][1] if self.mode.get() == "image" else None

        def full(ok=None):
            if ok is False:
                self.log_err("動作確認に失敗したので、全面の読み取りは行いません。")
                for _l in self.why_failed():
                    self.log_err(_l)
                self.prog_finish(False)
                return
            try:
                p = os.path.join(os.path.dirname(out) or HERE, "_probe.scp")
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
            args = ["read", "--drive", d, "--retries", retry]
            if fmt:
                args += ["--format", fmt]
            args.append(out)
            # 再読み込みのために条件を控えておく
            self.last_read = {"drive": d, "retry": retry, "fmt": fmt, "out": out,
                              "flux": self.mode.get() == "flux",
                              "autochk": bool(self.var_autochk.get())}
            self.log_head("全面の吸い出し")
            self.prog_reset("読み取り中…")

            # 生フラックスで保存した場合は、続けて自動で復元率を調べる
            if self.mode.get() == "flux" and self.var_autochk.get():
                self.notify_job = None

                def autocheck(ok):
                    if not ok:
                        self.notify_job = ("吸い出し", out)
                        self._notify(False)
                        return
                    cf = FORMATS[self.cb_fmt.current()][1]
                    ext = ".img" if cf.startswith("ibm") else ".hdm"
                    dst = os.path.splitext(out)[0] + ext
                    self.log_head("復元率の自動チェック（%s）" % cf)
                    self.prog_reset("チェック中…")
                    self.notify_job = ("吸い出し", out)
                    self._run(["convert", "--format", cf, out, dst])
                self._run(args, done=autocheck)
            else:
                self.notify_job = ("吸い出し", out)
                self._run(args)

        if self.var_probe.get():
            self.log_head("まず2シリンダで動作確認")
            self.prog_reset("動作確認中…")
            probe = os.path.join(os.path.dirname(out) or HERE, "_probe.scp")
            self._run(["read", "--drive", d, "--tracks", "c=0-1", probe], done=full)
        else:
            full()


    def do_reread(self):
        """直前と同じ条件で、別名にもう一度読み直す。元のファイルは残す。"""
        info = getattr(self, "last_read", None)
        if not info:
            self.log_err("直前の読み取り条件が分かりません。もう一度吸い出してください。")
            return
        if self.running:
            self.log_err("いま実行中です。終わってからにしてください。")
            return
        base, ext = os.path.splitext(info["out"])
        i = 2
        while os.path.exists("%s_再読み%d%s" % (base, i, ext)):
            i += 1
        out = "%s_再読み%d%s" % (base, i, ext)
        self.btn_reread.configure(state="disabled")
        self.log_head("同じディスクをもう一度読みます（%d回目）" % i)
        self.log_info("保存先: " + out)
        self.log_info("※ 磁性体が弱っている箇所は読むたびに結果が変わるため、"
                      "取れることがあります")
        args = ["read", "--drive", info["drive"], "--retries", info["retry"]]
        if info["fmt"]:
            args += ["--format", info["fmt"]]
        args.append(out)
        self.prog_reset("読み取り中…")
        if info["flux"] and info["autochk"]:
            self.notify_job = None

            def autocheck(ok):
                if not ok:
                    self.notify_job = ("再読み込み", out)
                    self._notify(False)
                    return
                cf = FORMATS[self.cb_fmt.current()][1]
                e2 = ".img" if cf.startswith("ibm") else ".hdm"
                dst = os.path.splitext(out)[0] + e2
                self.log_head("復元率の自動チェック（%s）" % cf)
                self.prog_reset("チェック中…")
                self.notify_job = ("再読み込み", out)
                self._run(["convert", "--format", cf, out, dst])
            self._run(args, done=autocheck)
        else:
            self.notify_job = ("再読み込み", out)
            self._run(args)

    # ---------------- 変換 ----------------

    def pick_conv_in(self):
        p = filedialog.askopenfilename(title="変換元のファイルを選んでください",
                                       filetypes=[("フラックス", "*.scp *.hfe *.raw"), ("すべて", "*.*")])
        if p:
            self.ent_cin.delete(0, "end")
            self.ent_cin.insert(0, p)

    def do_convert(self):
        src = self.ent_cin.get().strip().strip('"')
        if not src or not os.path.isfile(src):
            messagebox.showwarning("変換元が未設定", "「参照…」で .scp などのファイルを選んでください。")
            return
        fmt = FORMATS[self.cb_cfmt.current()][1]
        ext = ".img" if fmt.startswith("ibm") else ".hdm"
        dst = filedialog.asksaveasfilename(
            title="変換後の保存先", defaultextension=ext,
            initialfile=os.path.splitext(os.path.basename(src))[0] + ext,
            initialdir=os.path.dirname(src), filetypes=IMAGE_TYPES)
        if not dst:
            return
        self.log_head("画像への変換（%s）" % fmt)
        self.prog_reset("変換中…")
        self.notify_job = ("変換", dst)
        self._run(["convert", "--format", fmt, src, dst])


if __name__ == "__main__":
    # pythonw では例外が画面に出ないので、必ずファイルに残す
    try:
        App().mainloop()
    except BaseException:
        import traceback
        try:
            with open(os.path.join(HERE, "gw_gui_error.log"), "a", encoding="utf-8") as f:
                f.write("[" + datetime.datetime.now().isoformat(" ", "seconds") + "] 起動時エラー\n")
                traceback.print_exc(file=f)
                f.write("\n")
        except Exception:
            pass
        raise
