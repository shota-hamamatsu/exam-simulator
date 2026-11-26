# -*- coding: utf-8 -*-
"""試験シミュレーター

exe と同じフォルダにある tests/<テスト名>/ を読み込み、模擬試験を実施する。
  tests/<テスト名>/test.json        … テスト概要
  tests/<テスト名>/questions.json   … 問題
  tests/<テスト名>/answers/*.json   … 解答データ（アプリが出力。AI採点時はAIが追記）
Python 3.8 + tkinter のみで動作（PyInstaller で exe 化）。
"""
import datetime
import json
import math
import os
import random
import re
import sys
import time
import unicodedata
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk

APP_NAME = "試験シミュレーター"
APP_VERSION = "1.0.0"
ANSWERS_DIRNAME = "answers"
MANUAL_NAME = "問題作成マニュアル.md"
WEAK_RATE = 0.7  # 正答率がこれ未満、または直近不正解なら「苦手」

TYPES = ("single", "multiple", "text", "essay")
TYPE_ALIASES = {
    "single_choice": "single", "choice": "single", "radio": "single", "単一選択": "single",
    "multiple_choice": "multiple", "multi": "multiple", "checkbox": "multiple", "複数選択": "multiple",
    "short": "text", "short_answer": "text", "fill": "text", "記述": "text", "短答": "text",
    "long": "essay", "descriptive": "essay", "論述": "essay",
}
TYPE_LABEL = {"single": "単一選択", "multiple": "複数選択", "text": "短答記述", "essay": "論述"}
MODE_LABEL = {"normal": "通常", "weak": "苦手問題", "retry": "解き直し", "practice": "練習"}
LETTERS = "abcdefghijklmnopqrstuvwxyz"

# ---------- colors ----------
BG = "#f4f6f9"
CARD = "#ffffff"
FG = "#1a202c"
SUB = "#5a6577"
BORDER = "#d5dbe3"
HEADER = "#1f3a5f"
ACCENT = "#2b6cb0"
ACCENT_D = "#245a93"
OK = "#2f855a"
NG = "#c53030"
PEND = "#b7791f"
NAV_UNANS = "#e2e8f0"
NAV_ANS = "#90cdf4"
NAV_FLAG = "#f6ad55"


def app_root():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


ROOT = app_root()
TESTS_DIR = os.path.join(ROOT, "tests")
MANUAL_PATH = os.path.join(ROOT, MANUAL_NAME)


# ====================================================================
# utilities
# ====================================================================
def read_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def to_num(x, default=None):
    if is_num(x):
        return float(x)
    try:
        return float(str(x).strip())
    except (TypeError, ValueError):
        return default


def fmt_num(x):
    if x is None:
        return "-"
    x = round(float(x), 1)
    return str(int(x)) if x == int(x) else str(x)


def fmt_secs(s):
    s = int(max(0, s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, sec) if h else "%02d:%02d" % (m, sec)


def fmt_dt(s):
    try:
        return datetime.datetime.fromisoformat(str(s)).strftime("%Y/%m/%d %H:%M")
    except Exception:
        return str(s or "-")


def question_snippet(text, n=16):
    """問題一覧用：問題文の先頭 n 文字（コードブロック記号・改行は除く）"""
    s = re.sub(r"```\w*", " ", str(text))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n] + "…"


def normalize_text(s):
    s = unicodedata.normalize("NFKC", str(s)).lower()
    return re.sub(r"\s+", "", s)


def norm_grader(v):
    s = str(v or "auto").strip().lower()
    return "ai" if s in ("ai", "生成ai", "llm", "claude", "chatgpt", "gpt", "gemini") else "auto"


_IME = None


def set_ime_font(widget):
    """IME 変換中（確定前）の文字を入力欄と同じフォント・サイズで表示させる（Windows）"""
    global _IME
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        if _IME is None:
            class LOGFONTW(ctypes.Structure):
                _fields_ = [("lfHeight", wintypes.LONG), ("lfWidth", wintypes.LONG),
                            ("lfEscapement", wintypes.LONG), ("lfOrientation", wintypes.LONG),
                            ("lfWeight", wintypes.LONG), ("lfItalic", wintypes.BYTE),
                            ("lfUnderline", wintypes.BYTE), ("lfStrikeOut", wintypes.BYTE),
                            ("lfCharSet", wintypes.BYTE), ("lfOutPrecision", wintypes.BYTE),
                            ("lfClipPrecision", wintypes.BYTE), ("lfQuality", wintypes.BYTE),
                            ("lfPitchAndFamily", wintypes.BYTE), ("lfFaceName", wintypes.WCHAR * 32)]
            imm = ctypes.windll.imm32
            imm.ImmGetContext.argtypes = [wintypes.HWND]
            imm.ImmGetContext.restype = wintypes.HANDLE
            imm.ImmReleaseContext.argtypes = [wintypes.HWND, wintypes.HANDLE]
            imm.ImmSetCompositionFontW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            imm.ImmSetCompositionFontW.restype = wintypes.BOOL
            imm.ImmGetCompositionFontW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            imm.ImmGetCompositionFontW.restype = wintypes.BOOL
            _IME = (imm, LOGFONTW, ctypes)
        imm, LOGFONTW, ctypes = _IME
        act = tkfont.Font(root=widget, font=widget.cget("font")).actual()
        size = float(act["size"])
        px = -size if size < 0 else size * widget.winfo_fpixels("1i") / 72.0
        lf = LOGFONTW()
        lf.lfHeight = -int(round(px))
        lf.lfWeight = 700 if act.get("weight") == "bold" else 400
        lf.lfCharSet = 1  # DEFAULT_CHARSET
        lf.lfFaceName = act["family"][:31]
        ok = False
        for hwnd in (widget.winfo_id(), widget.winfo_toplevel().winfo_id(),
                     int(widget.winfo_toplevel().wm_frame(), 16)):
            himc = imm.ImmGetContext(hwnd)
            if himc:
                ok = bool(imm.ImmSetCompositionFontW(himc, ctypes.byref(lf))) or ok
                imm.ImmReleaseContext(hwnd, himc)
        return ok
    except Exception:
        return False


def open_path(path):
    """フォルダ・ファイルを既定のアプリで開く。関連付けの無いファイル（.md など）はメモ帳で開く"""
    try:
        os.startfile(path)
        return
    except Exception as e:
        err = e
    if os.path.isfile(path):
        try:
            import subprocess
            subprocess.Popen(["notepad.exe", path])
            return
        except Exception as e:
            err = e
    messagebox.showerror(APP_NAME, "開けませんでした:\n%s\n\n%s" % (path, err))


# ====================================================================
# data model
# ====================================================================
def normalize_question(raw, idx):
    errs = []
    if not isinstance(raw, dict):
        return None, ["問題%d: オブジェクト({...})ではありません" % idx]
    q = dict(raw)
    q["id"] = str(q.get("id") or "q%03d" % idx)
    label = "問題%d (id=%s)" % (idx, q["id"])
    t = str(q.get("type", "")).strip().lower()
    t = TYPE_ALIASES.get(t, t)
    if t not in TYPES:
        return None, ["%s: type が不正です (%r)。single / multiple / text / essay のいずれか" % (label, q.get("type"))]
    q["type"] = t
    if not str(q.get("question", "")).strip():
        errs.append("%s: question（問題文）が空です" % label)
    pts = to_num(q.get("points", 1))
    if pts is None or pts <= 0:
        errs.append("%s: points は正の数にしてください" % label)
        pts = 1.0
    q["points"] = int(pts) if pts == int(pts) else pts

    if t in ("single", "multiple"):
        ch = q.get("choices")
        if not isinstance(ch, list) or len(ch) < 2:
            errs.append("%s: choices（選択肢）が2つ以上必要です" % label)
            q["choices"] = []
        else:
            norm = []
            for j, c in enumerate(ch):
                if isinstance(c, dict):
                    norm.append({"id": str(c.get("id") or LETTERS[j % 26]), "text": str(c.get("text", ""))})
                else:
                    norm.append({"id": LETTERS[j % 26], "text": str(c)})
            q["choices"] = norm
        ids = [c["id"] for c in q["choices"]]
        if len(set(ids)) != len(ids):
            errs.append("%s: 選択肢の id が重複しています" % label)
        ans = q.get("answer")
        if t == "single":
            if isinstance(ans, list) and len(ans) == 1:
                ans = ans[0]
            ans = None if ans is None else str(ans)
            if ans not in ids:
                errs.append("%s: answer (%r) が選択肢の id にありません" % (label, ans))
        else:
            if not isinstance(ans, list):
                ans = [ans] if ans not in (None, "") else []
            ans = [str(a) for a in ans]
            if not ans or any(a not in ids for a in ans):
                errs.append("%s: answer は選択肢 id の配列にしてください (%r)" % (label, ans))
        q["answer"] = ans
    elif t == "text":
        ans = q.get("answer")
        if isinstance(ans, (str, int, float)):
            ans = [ans]
        if not isinstance(ans, list) or not [a for a in ans if str(a).strip()]:
            errs.append("%s: answer（正解文字列または配列）が必要です" % label)
            ans = []
        q["answer"] = [str(a) for a in ans if str(a).strip()]
    else:  # essay
        q["answer"] = str(q.get("answer") or "")
        if not q["answer"].strip():
            errs.append("%s: answer（模範解答）が必要です" % label)
    q["explanation"] = str(q.get("explanation") or "")
    q["category"] = str(q.get("category") or "")
    return q, errs


class Test(object):
    def __init__(self, folder):
        self.folder = folder
        self.name = os.path.basename(folder)
        self.load()

    def load(self):
        self.errors, self.warnings = [], []
        self.meta, self.questions = {}, []
        try:
            m = read_json(os.path.join(self.folder, "test.json"))
            if isinstance(m, dict):
                self.meta = m
            else:
                self.errors.append("test.json の中身がオブジェクト({...})ではありません")
        except FileNotFoundError:
            self.errors.append("test.json が見つかりません")
        except Exception as e:
            self.errors.append("test.json を読み込めません: %s" % e)

        qlist = []
        try:
            qd = read_json(os.path.join(self.folder, "questions.json"))
            qlist = qd.get("questions", []) if isinstance(qd, dict) else qd
            if not isinstance(qlist, list):
                self.errors.append("questions.json の questions が配列ではありません")
                qlist = []
        except FileNotFoundError:
            self.errors.append("questions.json が見つかりません")
        except Exception as e:
            self.errors.append("questions.json を読み込めません: %s" % e)

        seen = set()
        for i, raw in enumerate(qlist, 1):
            q, errs = normalize_question(raw, i)
            self.errors.extend(errs)
            if q is None:
                continue
            if q["id"] in seen:
                self.errors.append("問題%d: id '%s' が重複しています" % (i, q["id"]))
                continue
            seen.add(q["id"])
            self.questions.append(q)
        if not self.questions and not self.errors:
            self.errors.append("問題が1問もありません")
        self.qmap = dict((q["id"], q) for q in self.questions)

        if self.meta:
            ms = to_num(self.meta.get("max_score"))
            if ms is None or ms <= 0:
                self.warnings.append("max_score が不正なため配点合計を満点とします")
            ps = to_num(self.meta.get("passing_score"))
            if ps is None:
                self.warnings.append("passing_score が無いため満点の60%を合格点とします")
            elif ps > self.max_score:
                self.errors.append("passing_score が max_score を超えています")
            if self.total_points and abs(self.total_points - self.max_score) > 1e-6:
                self.warnings.append("配点合計(%s)が満点(%s)と一致しません。得点は満点に換算されます"
                                     % (fmt_num(self.total_points), fmt_num(self.max_score)))
            if self.grader == "auto" and any(q["type"] == "essay" for q in self.questions):
                self.warnings.append("論述(essay)問題はAI採点が必要です。提出後は採点待ちになります")

    # ---- meta ----
    @property
    def ok(self):
        return not self.errors

    @property
    def title(self):
        return str(self.meta.get("title") or self.name)

    @property
    def description(self):
        return str(self.meta.get("description") or "")

    @property
    def total_points(self):
        return float(sum(q["points"] for q in self.questions))

    @property
    def max_score(self):
        ms = to_num(self.meta.get("max_score"))
        return ms if ms and ms > 0 else (self.total_points or 100.0)

    @property
    def passing_score(self):
        ps = to_num(self.meta.get("passing_score"))
        return ps if ps is not None else round(self.max_score * 0.6, 1)

    @property
    def time_limit(self):
        t = to_num(self.meta.get("time_limit_minutes"), 0) or 0
        return max(0.0, t)

    @property
    def grader(self):
        return norm_grader(self.meta.get("grader"))

    @property
    def answers_dir(self):
        return os.path.join(self.folder, ANSWERS_DIRNAME)

    def load_attempts(self):
        res = []
        d = self.answers_dir
        if not os.path.isdir(d):
            return res
        for fn in os.listdir(d):
            if not fn.lower().endswith(".json"):
                continue
            p = os.path.join(d, fn)
            try:
                a = read_json(p)
            except Exception:
                continue
            if isinstance(a, dict) and isinstance(a.get("responses"), list):
                res.append((p, a))
        res.sort(key=lambda x: str(x[1].get("submitted_at", "")), reverse=True)
        return res


def load_tests():
    os.makedirs(TESTS_DIR, exist_ok=True)
    tests = []
    for name in sorted(os.listdir(TESTS_DIR)):
        p = os.path.join(TESTS_DIR, name)
        if os.path.isdir(p) and not name.startswith((".", "_")):
            tests.append(Test(p))
    return tests


# ---------- grading ----------
def response_correct(r):
    ep, pts = r.get("earned_points"), to_num(r.get("points"), 0)
    if not is_num(ep):
        return None
    if isinstance(r.get("is_correct"), bool):
        return r["is_correct"]
    return float(ep) >= pts - 1e-9


def summarize(att):
    total, earned, pending, correct = 0.0, 0.0, 0, 0
    resps = att.get("responses", [])
    for r in resps:
        pts = to_num(r.get("points"), 0)
        total += pts
        ep = r.get("earned_points")
        if is_num(ep):
            earned += max(0.0, min(pts, float(ep)))
            if response_correct(r):
                correct += 1
        else:
            pending += 1
    max_score = to_num(att.get("max_score"), total) or total
    passing = to_num(att.get("passing_score"), max_score * 0.6)
    score = round(earned / total * max_score, 1) if total else 0.0
    graded = pending == 0
    return {"score": score, "max_score": max_score, "passing": passing, "graded": graded,
            "passed": graded and score >= passing - 1e-9, "pending": pending,
            "correct": correct, "count": len(resps)}


def auto_grade(q, v, grader):
    """True/False = 自動採点済み, None = AI採点待ち"""
    if v is None:
        return False
    t = q["type"]
    if t == "single":
        return v == q["answer"]
    if t == "multiple":
        return set(v) == set(q["answer"])
    if t == "text":
        if normalize_text(v) in set(normalize_text(a) for a in q["answer"]):
            return True
        return None if grader == "ai" else False
    return None  # essay


def question_stats(test, attempts=None):
    if attempts is None:
        attempts = test.load_attempts()
    stats = {}
    for _p, a in sorted(attempts, key=lambda x: str(x[1].get("submitted_at", ""))):
        for r in a.get("responses", []):
            ok = response_correct(r)
            if ok is None:
                continue
            s = stats.setdefault(str(r.get("question_id")), {"n": 0, "ok": 0, "last": None})
            s["n"] += 1
            s["ok"] += 1 if ok else 0
            s["last"] = ok
    for s in stats.values():
        s["rate"] = s["ok"] / float(s["n"])
        s["weak"] = s["last"] is False or s["rate"] < WEAK_RATE
    return stats


def weak_ids(test, stats):
    return [q["id"] for q in test.questions if stats.get(q["id"], {}).get("weak")]


class ExamSession(object):
    def __init__(self, test, qids, mode="normal"):
        self.test, self.mode = test, mode
        self.questions = [test.qmap[i] for i in qids if i in test.qmap]
        if mode == "normal" and str(test.meta.get("shuffle_questions", "")).lower() in ("true", "1"):
            random.shuffle(self.questions)
        self.responses = dict((q["id"], None) for q in self.questions)
        self.flags = set()
        self.start = time.time()
        self.started_at = now_iso()
        n = len(self.questions)
        pts = sum(q["points"] for q in self.questions)
        if mode == "normal":
            self.max_score, self.passing, self.time_limit = test.max_score, test.passing_score, test.time_limit
        else:
            ratio = pts / test.total_points if test.total_points else 1.0
            self.max_score = round(test.max_score * ratio, 1)
            self.passing = round(test.passing_score * ratio, 1)
            self.time_limit = (math.ceil(test.time_limit * n / float(len(test.questions)))
                               if test.time_limit and mode != "practice" else 0)

    def is_answered(self, qid):
        v = self.responses.get(qid)
        if v is None:
            return False
        if isinstance(v, list):
            return len(v) > 0
        return str(v).strip() != ""

    @property
    def practice(self):
        return self.mode == "practice"

    def submit(self, timed_out=False):
        """解答を採点してファイルに保存しパスを返す。練習モードは保存せず解答データ(dict)を返す"""
        grader = self.test.grader
        resps = []
        for q in self.questions:
            v = self.responses[q["id"]] if self.is_answered(q["id"]) else None
            r = {"question_id": q["id"], "type": q["type"], "points": q["points"], "response": v,
                 "flagged": q["id"] in self.flags, "is_correct": None, "earned_points": None,
                 "graded_by": None, "feedback": ""}
            res = auto_grade(q, v, grader)
            if res is not None:
                r["is_correct"] = res
                r["earned_points"] = q["points"] if res else 0
                r["graded_by"] = "auto"
            resps.append(r)
        aid = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = None
        if not self.practice:
            os.makedirs(self.test.answers_dir, exist_ok=True)
            path = os.path.join(self.test.answers_dir, aid + ".json")
            k = 2
            while os.path.exists(path):
                path = os.path.join(self.test.answers_dir, "%s_%d.json" % (aid, k))
                k += 1
            aid = os.path.splitext(os.path.basename(path))[0]
        att = {
            "schema_version": 1,
            "attempt_id": aid,
            "test_folder": self.test.name,
            "test_title": self.test.title,
            "mode": self.mode,
            "grader": grader,
            "status": "",
            "started_at": self.started_at,
            "submitted_at": now_iso(),
            "elapsed_seconds": int(time.time() - self.start),
            "time_limit_minutes": self.time_limit,
            "timed_out": bool(timed_out),
            "question_count": len(self.questions),
            "max_score": self.max_score,
            "passing_score": self.passing,
            "score": None,
            "passed": None,
            "graded_at": None,
            "graded_by": None,
            "overall_feedback": "",
            "responses": resps,
        }
        s = summarize(att)
        if s["graded"]:
            att.update(status="graded", score=s["score"], passed=s["passed"], graded_at=now_iso(), graded_by="auto")
        else:
            att["status"] = "pending_ai_grading"
        if self.practice:
            return att
        write_json(path, att)
        return path


# ====================================================================
# UI helpers
# ====================================================================
class ScrollFrame(tk.Frame):
    """縦スクロール可能なフレーム（ホイールは App の dispatcher で処理）"""

    def __init__(self, master, bg=CARD, width=None, **kw):
        tk.Frame.__init__(self, master, bg=bg, **kw)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=bg)
        if width:
            self.canvas.configure(width=width)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width), add="+")
        self.canvas._scrollframe = True

    def to_top(self):
        self.canvas.yview_moveto(0)


def make_text(master, font, height=10, bg=CARD):
    frame = tk.Frame(master, bg=BORDER, bd=0)
    t = tk.Text(frame, wrap="char", font=font, relief="flat", bd=0, padx=12, pady=10,
                bg=bg, fg=FG, height=height, highlightthickness=0, spacing1=2, spacing3=2,
                selectbackground="#bee3f8", selectforeground=FG, insertbackground=FG)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y", padx=(0, 1), pady=1)
    t.pack(side="left", fill="both", expand=True, padx=(1, 0), pady=1)
    return frame, t


def insert_rich(t, text, tags=(), code_tag="code"):
    """``` で囲まれた部分を等幅表示で挿入"""
    in_code = False
    for line in str(text).replace("\r\n", "\n").split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        t.insert("end", line + "\n", tuple(tags) + ((code_tag,) if in_code else ()))


def header_bar(master, title, sub=None):
    bar = tk.Frame(master, bg=HEADER)
    bar.pack(fill="x")
    left = tk.Frame(bar, bg=HEADER)
    left.pack(side="left", padx=16, pady=10)
    tk.Label(left, text=title, bg=HEADER, fg="white", font=master.app.f_h2).pack(anchor="w")
    if sub:
        tk.Label(left, text=sub, bg=HEADER, fg="#c3d3e8", font=master.app.f_small).pack(anchor="w")
    right = tk.Frame(bar, bg=HEADER)
    right.pack(side="right", padx=12)
    return bar, right


# ====================================================================
# screens
# ====================================================================
class Screen(ttk.Frame):
    def __init__(self, app):
        ttk.Frame.__init__(self, app.container)
        self.app = app
        self._afters = []

    def later(self, ms, fn):
        aid = self.after(ms, fn)
        self._afters.append(aid)
        return aid

    def destroy(self):
        for a in self._afters:
            try:
                self.after_cancel(a)
            except Exception:
                pass
        ttk.Frame.destroy(self)


class HomeScreen(Screen):
    def __init__(self, app, select=None):
        Screen.__init__(self, app)
        _bar, right = header_bar(self, APP_NAME, "テストを選んで開始してください")
        ttk.Button(right, text="マニュアルを開く", command=self.open_manual).pack(side="right", padx=4, pady=10)
        ttk.Button(right, text="tests フォルダを開く", command=lambda: open_path(TESTS_DIR)).pack(side="right", padx=4)
        ttk.Button(right, text="再読み込み", command=self.reload).pack(side="right", padx=4)

        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=12, pady=(12, 6))

        lf = ttk.Frame(pw)
        pw.add(lf, weight=3)
        cols = ("title", "n", "time", "grader", "tries", "best")
        self.tree = ttk.Treeview(lf, columns=cols, show="headings", selectmode="browse")
        for c, label, w, anc in (("title", "テスト名", 300, "w"), ("n", "問題数", 70, "center"),
                                 ("time", "時間", 70, "center"), ("grader", "採点", 70, "center"),
                                 ("tries", "受験回数", 80, "center"), ("best", "最高点", 90, "center")):
            self.tree.heading(c, text=label)
            self.tree.column(c, width=app.px(w), anchor=anc, stretch=(c == "title"))
        self.tree.tag_configure("bad", foreground=NG)
        vsb = ttk.Scrollbar(lf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_detail())
        self.tree.bind("<Double-1>", lambda e: self.start("normal"))

        rf = tk.Frame(pw, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        pw.add(rf, weight=2)
        self.detail = rf

        hint = ttk.Frame(self)
        hint.pack(fill="x", padx=12, pady=(0, 12))
        self.hint_text = "%s を読んで、「〇〇」の模擬試験を作って" % MANUAL_PATH
        ttk.Label(hint, text="AIへの指示例:", foreground=SUB).pack(side="left")
        ttk.Label(hint, text="「%s を読んで、〇〇の模擬試験を作って」" % MANUAL_NAME).pack(side="left", padx=6)
        ttk.Button(hint, text="指示文をコピー", command=self.copy_hint).pack(side="right")

        self.tests = []
        self.reload(select)

    def copy_hint(self):
        self.app.copy(self.hint_text)

    def open_manual(self):
        if os.path.exists(MANUAL_PATH):
            open_path(MANUAL_PATH)
        else:
            messagebox.showwarning(APP_NAME, "マニュアルが見つかりません:\n" + MANUAL_PATH)

    def reload(self, select=None):
        sel = select or (self.tree.selection()[0] if self.tree.selection() else None)
        self.tree.delete(*self.tree.get_children())
        self.tests = load_tests()
        self.attempt_cache = {}
        for t in self.tests:
            atts = t.load_attempts() if t.ok else []
            self.attempt_cache[t.folder] = atts
            best = None
            for _p, a in atts:
                s = summarize(a)
                if s["graded"] and a.get("mode", "normal") == "normal":
                    best = s["score"] if best is None else max(best, s["score"])
            if t.ok:
                vals = (t.title, len(t.questions), ("%s分" % fmt_num(t.time_limit)) if t.time_limit else "なし",
                        "AI" if t.grader == "ai" else "自動", len(atts),
                        "-" if best is None else "%s/%s" % (fmt_num(best), fmt_num(t.max_score)))
                self.tree.insert("", "end", iid=t.folder, values=vals)
            else:
                self.tree.insert("", "end", iid=t.folder, values=("⚠ " + t.title, "-", "-", "-", "-", "エラー"),
                                 tags=("bad",))
        kids = self.tree.get_children()
        if sel in kids:
            self.tree.selection_set(sel)
        elif kids:
            self.tree.selection_set(kids[0])
        self.show_detail()

    def current(self):
        sel = self.tree.selection()
        if not sel:
            return None
        for t in self.tests:
            if t.folder == sel[0]:
                return t
        return None

    def show_detail(self):
        app = self.app
        for w in self.detail.winfo_children():
            w.destroy()
        t = self.current()
        box = tk.Frame(self.detail, bg=CARD)
        box.pack(fill="both", expand=True, padx=18, pady=16)
        if t is None:
            tk.Label(box, text="テストがありません", bg=CARD, fg=FG, font=app.f_h2).pack(anchor="w")
            msg = ("生成AIに次のように指示すると、tests フォルダにテストが作成されます。\n\n"
                   "「%s を読んで、〇〇の模擬試験を作って」\n\n作成後「再読み込み」を押してください。" % MANUAL_PATH)
            tk.Label(box, text=msg, bg=CARD, fg=SUB, justify="left", wraplength=app.px(380),
                     font=app.f_body).pack(anchor="w", pady=8)
            return
        tk.Label(box, text=t.title, bg=CARD, fg=FG, font=app.f_h1, wraplength=app.px(420),
                 justify="left").pack(anchor="w")
        tk.Label(box, text="フォルダ: " + t.name, bg=CARD, fg=SUB, font=app.f_small).pack(anchor="w", pady=(0, 8))

        if not t.ok:
            tk.Label(box, text="このテストは読み込みエラーのため開始できません。\nAIに次の内容を伝えて修正してもらってください。",
                     bg=CARD, fg=NG, font=app.f_body, justify="left").pack(anchor="w")
            fr, tx = make_text(box, app.f_small, height=12, bg="#fff5f5")
            fr.pack(fill="both", expand=True, pady=8)
            tx.insert("end", "\n".join("・" + e for e in t.errors + t.warnings))
            tx.configure(state="disabled")
            ttk.Button(box, text="エラー内容をコピー",
                       command=lambda: app.copy("テスト「%s」の読み込みエラーを修正してください:\n%s"
                                                % (t.name, "\n".join(t.errors)))).pack(anchor="e")
            return

        if t.description:
            tk.Label(box, text=t.description, bg=CARD, fg=FG, font=app.f_body, wraplength=app.px(420),
                     justify="left").pack(anchor="w", pady=(0, 10))

        atts = self.attempt_cache.get(t.folder, [])
        stats = question_stats(t, atts)
        weak = weak_ids(t, stats)
        last = None
        for _p, a in atts:
            s = summarize(a)
            last = (a, s)
            break

        grid = tk.Frame(box, bg=CARD)
        grid.pack(anchor="w", fill="x")
        rows = [
            ("問題数", "%d 問（配点合計 %s）" % (len(t.questions), fmt_num(t.total_points))),
            ("満点 / 合格点", "%s 点 / %s 点" % (fmt_num(t.max_score), fmt_num(t.passing_score))),
            ("試験時間", ("%s 分" % fmt_num(t.time_limit)) if t.time_limit else "制限なし"),
            ("採点者", "AI（提出後、AIに採点を依頼）" if t.grader == "ai" else "自動（提出後すぐ採点）"),
            ("受験回数", "%d 回" % len(atts)),
        ]
        if last:
            a, s = last
            rows.append(("直近の結果", "%s  %s" % (fmt_dt(a.get("submitted_at")),
                                                 ("%s/%s点 %s" % (fmt_num(s["score"]), fmt_num(s["max_score"]),
                                                                 "合格" if s["passed"] else "不合格"))
                                                 if s["graded"] else "AI採点待ち")))
        rows.append(("苦手問題", "%d 問" % len(weak)))
        for i, (k, v) in enumerate(rows):
            tk.Label(grid, text=k, bg=CARD, fg=SUB, font=app.f_body).grid(row=i, column=0, sticky="w", pady=2)
            tk.Label(grid, text=v, bg=CARD, fg=FG, font=app.f_body).grid(row=i, column=1, sticky="w",
                                                                          padx=(14, 0), pady=2)
        if t.warnings:
            tk.Label(box, text="\n".join("⚠ " + w for w in t.warnings), bg=CARD, fg=PEND, font=app.f_small,
                     justify="left", wraplength=app.px(420)).pack(anchor="w", pady=(10, 0))

        btns = tk.Frame(box, bg=CARD)
        btns.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Button(btns, text="▶  試験を開始", style="Accent.TButton",
                   command=lambda: self.start("normal")).pack(fill="x", pady=3)
        wb = ttk.Button(btns, text="苦手問題だけ解く（%d問）" % len(weak), command=lambda: self.start("weak"))
        wb.pack(fill="x", pady=3)
        if not weak:
            wb.state(["disabled"])
        row = tk.Frame(btns, bg=CARD)
        row.pack(fill="x", pady=3)
        ttk.Button(row, text="成績・履歴", command=lambda: app.show(StatsScreen, t)).pack(side="left", fill="x",
                                                                                     expand=True, padx=(0, 3))
        ttk.Button(row, text="フォルダを開く", command=lambda: open_path(t.folder)).pack(side="left", fill="x",
                                                                                  expand=True, padx=(3, 0))

    def start(self, mode):
        t = self.current()
        if t is None or not t.ok:
            return
        if mode == "weak":
            ids = weak_ids(t, question_stats(t))
            if not ids:
                messagebox.showinfo(APP_NAME, "苦手問題はありません。")
                return
        else:
            ids = [q["id"] for q in t.questions]
        self.app.start_exam(t, ids, mode)


class ExamScreen(Screen):
    def __init__(self, app, session):
        Screen.__init__(self, app)
        self.s = session
        self.idx = 0
        self.submitted = False
        self.images = []
        self.wrap_widgets = []
        t = session.test

        _bar, right = header_bar(self, t.title, "%sモード ・ %d問 ・ 満点 %s点 ・ 合格 %s点" % (
            MODE_LABEL.get(session.mode, session.mode), len(session.questions),
            fmt_num(session.max_score), fmt_num(session.passing)))
        ttk.Button(right, text="採点する" if session.practice else "提出する", style="Accent.TButton",
                   command=self.confirm_submit).pack(
            side="right", padx=4, pady=10)
        ttk.Button(right, text="← 戻る" if session.practice else "中断", command=self.abort).pack(side="right", padx=4)
        self.timer_lbl = tk.Label(right, text="", bg=HEADER, fg="white", font=app.f_timer)
        self.timer_lbl.pack(side="right", padx=16)

        body = ttk.PanedWindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=10, pady=10)

        nav = ttk.Frame(body)
        body.add(nav, weight=0)
        ttk.Label(nav, text="問題一覧", font=app.f_bold).pack(anchor="w", pady=(0, 4))
        self.progress_lbl = ttk.Label(nav, text="", foreground=SUB)
        self.progress_lbl.pack(anchor="w", pady=(0, 6))
        self.nav_sf = ScrollFrame(nav, bg=BG, width=app.px(270))
        self.nav_sf.pack(fill="both", expand=True)
        self.nav_rows = []
        for i, q in enumerate(session.questions):
            row = tk.Frame(self.nav_sf.inner, bg=CARD, cursor="hand2", highlightthickness=2,
                           highlightbackground=BG)
            row.pack(fill="x", pady=1, padx=(0, 4))
            num = tk.Label(row, text=str(i + 1), width=3, font=app.f_bold, bg=NAV_UNANS, fg=FG, pady=4)
            num.pack(side="left", fill="y")
            snip = tk.Label(row, text=question_snippet(q.get("question", "")), font=app.f_small, bg=CARD,
                            fg=FG, anchor="w", padx=8)
            snip.pack(side="left", fill="x", expand=True)
            for w in (row, num, snip):
                w.bind("<Button-1>", lambda e, k=i: self.goto(k))
            self.nav_rows.append((row, num, snip))
        leg = tk.Frame(nav, bg=BG)
        leg.pack(anchor="w", pady=(8, 0))
        for color, txt in ((NAV_UNANS, "未解答"), (NAV_ANS, "解答済"), (NAV_FLAG, "見直し")):
            tk.Label(leg, text="  ", bg=color).pack(side="left")
            tk.Label(leg, text=txt, bg=BG, fg=SUB, font=app.f_small).pack(side="left", padx=(3, 10))

        main = ttk.Frame(body)
        body.add(main, weight=1)
        head = ttk.Frame(main)
        head.pack(fill="x", padx=(10, 0))
        self.head_lbl = ttk.Label(head, text="", font=app.f_h2)
        self.head_lbl.pack(side="left")
        self.meta_lbl = ttk.Label(head, text="", foreground=SUB)
        self.meta_lbl.pack(side="left", padx=12)

        vp = ttk.PanedWindow(main, orient="vertical")
        vp.pack(fill="both", expand=True, padx=(10, 0), pady=6)
        qf, self.qtext = make_text(vp, app.f_q, height=8)
        self.qtext.tag_configure("code", font=app.f_code, background="#f1f3f6")
        vp.add(qf, weight=3)
        af = ttk.LabelFrame(vp, text=" 解答 ", padding=6)
        vp.add(af, weight=2)
        self.ans_sf = ScrollFrame(af, bg=CARD)
        self.ans_sf.pack(fill="both", expand=True)
        self.ans_sf.canvas.bind("<Configure>", self._rewrap, add="+")

        bot = ttk.Frame(main)
        bot.pack(fill="x", padx=(10, 0))
        self.prev_btn = ttk.Button(bot, text="◀ 前の問題", command=lambda: self.goto(self.idx - 1))
        self.prev_btn.pack(side="left")
        self.flag_var = tk.BooleanVar()
        ttk.Checkbutton(bot, text="見直しフラグ", variable=self.flag_var, command=self.toggle_flag).pack(
            side="left", padx=16)
        ttk.Button(bot, text="解答をクリア", command=self.clear_answer).pack(side="left")
        self.next_btn = ttk.Button(bot, text="次の問題 ▶", command=lambda: self.goto(self.idx + 1))
        self.next_btn.pack(side="right")

        self.render()
        self.tick()

    # ---- navigation ----
    def goto(self, i):
        if 0 <= i < len(self.s.questions):
            self.collect()
            self.idx = i
            self.render()

    def q(self):
        return self.s.questions[self.idx]

    def collect(self):
        if getattr(self, "essay_text", None) is not None:
            try:
                self.s.responses[self.q()["id"]] = self.essay_text.get("1.0", "end-1c")
            except tk.TclError:
                pass

    def _rewrap(self, e=None):
        w = max(200, self.ans_sf.canvas.winfo_width() - self.app.px(40))
        for wd in self.wrap_widgets:
            try:
                wd.configure(wraplength=w)
            except tk.TclError:
                pass

    def render(self):
        app, q, n = self.app, self.q(), len(self.s.questions)
        qid = q["id"]
        self.head_lbl.configure(text="問 %d / %d" % (self.idx + 1, n))
        meta = "[%s]  配点 %s点" % (TYPE_LABEL[q["type"]], fmt_num(q["points"]))
        if q["type"] == "multiple":
            meta += "  ※当てはまるものをすべて選択"
        if q.get("category"):
            meta += "  ・  " + q["category"]
        self.meta_lbl.configure(text=meta)

        self.qtext.configure(state="normal")
        self.qtext.delete("1.0", "end")
        insert_rich(self.qtext, q.get("question", ""))
        self.images = []
        img = q.get("image")
        if img:
            p = img if os.path.isabs(img) else os.path.join(self.s.test.folder, img)
            try:
                ph = tk.PhotoImage(file=p)
                f = max(1, int(math.ceil(ph.width() / float(app.px(760)))))
                if f > 1:
                    ph = ph.subsample(f, f)
                self.images.append(ph)
                self.qtext.insert("end", "\n")
                self.qtext.image_create("end", image=ph)
                self.qtext.insert("end", "\n")
            except Exception as e:
                self.qtext.insert("end", "\n[画像を表示できません: %s (%s)]\n" % (img, e))
        self.qtext.configure(state="disabled")
        self.qtext.yview_moveto(0)

        for w in self.ans_sf.inner.winfo_children():
            w.destroy()
        self.wrap_widgets = []
        self.essay_text = None
        inner = self.ans_sf.inner
        cur = self.s.responses.get(qid)
        common = dict(anchor="w", justify="left", font=app.f_q, bg=CARD, fg=FG, activebackground="#ebf4ff",
                      selectcolor="#d6e8fa", indicatoron=0, relief="flat", offrelief="flat", overrelief="flat",
                      padx=10, pady=7, highlightthickness=1, highlightbackground=BORDER, bd=0, cursor="hand2")
        self.choice_widgets = []
        if q["type"] == "single":
            self.var = tk.StringVar(value=cur or "")
            for c in q["choices"]:
                rb = tk.Radiobutton(inner, variable=self.var, value=c["id"], command=self._on_single, **common)
                rb.pack(fill="x", anchor="w", pady=3, padx=4)
                self.choice_widgets.append((rb, c, lambda cid=c["id"]: self.var.get() == cid, ("○", "●")))
                self.wrap_widgets.append(rb)
        elif q["type"] == "multiple":
            sel = set(cur or [])
            self.mvars = []
            for c in q["choices"]:
                v = tk.BooleanVar(value=c["id"] in sel)
                cb = tk.Checkbutton(inner, variable=v, command=self._on_multi, **common)
                cb.pack(fill="x", anchor="w", pady=3, padx=4)
                self.mvars.append((c["id"], v))
                self.choice_widgets.append((cb, c, v.get, ("☐", "☑")))
                self.wrap_widgets.append(cb)
        elif q["type"] == "text":
            tk.Label(inner, text="解答を入力してください（全角/半角・大文字/小文字・空白の違いは無視して採点）",
                     bg=CARD, fg=SUB, font=app.f_small).pack(anchor="w", padx=6, pady=(4, 2))
            self.tvar = tk.StringVar(value=cur or "")
            ent = ttk.Entry(inner, textvariable=self.tvar, font=app.f_q)
            ent.pack(fill="x", padx=6, pady=4)
            self.tvar.trace_add("write", lambda *a: self._on_text())
            ent.focus_set()
        else:
            tk.Label(inner, text="解答を記述してください（AIが採点します）", bg=CARD, fg=SUB,
                     font=app.f_small).pack(anchor="w", padx=6, pady=(4, 2))
            fr, tx = make_text(inner, app.f_q, height=10, bg="#fbfcfe")
            fr.pack(fill="both", expand=True, padx=6, pady=4)
            tx.insert("1.0", cur or "")
            tx.bind("<KeyRelease>", lambda e: (self.collect(), self.refresh_nav()))
            tx.focus_set()
            self.essay_text = tx
        self._update_marks()
        self.after_idle(self._rewrap)
        self.ans_sf.to_top()

        self.flag_var.set(qid in self.s.flags)
        self.prev_btn.state(["!disabled"] if self.idx > 0 else ["disabled"])
        self.next_btn.state(["!disabled"] if self.idx < n - 1 else ["disabled"])
        self.refresh_nav()

    def _update_marks(self):
        for w, c, is_on, marks in self.choice_widgets:
            on = bool(is_on())
            w.configure(text="%s  %s.  %s" % (marks[1] if on else marks[0], c["id"], c["text"]),
                        highlightbackground=ACCENT if on else BORDER)

    def _on_single(self):
        self.s.responses[self.q()["id"]] = self.var.get() or None
        self._update_marks()
        self.refresh_nav()

    def _on_multi(self):
        self.s.responses[self.q()["id"]] = [cid for cid, v in self.mvars if v.get()]
        self._update_marks()
        self.refresh_nav()

    def _on_text(self):
        self.s.responses[self.q()["id"]] = self.tvar.get()
        self.refresh_nav()

    def clear_answer(self):
        self.s.responses[self.q()["id"]] = None
        self.render()

    def toggle_flag(self):
        qid = self.q()["id"]
        if self.flag_var.get():
            self.s.flags.add(qid)
        else:
            self.s.flags.discard(qid)
        self.refresh_nav()

    def _nav_see(self):
        """現在の問題が問題一覧の表示範囲に入るようにスクロール"""
        try:
            row = self.nav_rows[self.idx][0]
            c = self.nav_sf.canvas
            total = max(1, self.nav_sf.inner.winfo_height())
            top, bottom = row.winfo_y(), row.winfo_y() + row.winfo_height()
            v0, v1 = c.yview()
            if top < v0 * total or bottom > v1 * total:
                c.yview_moveto(max(0.0, (top - row.winfo_height()) / float(total)))
        except (tk.TclError, IndexError):
            pass

    def refresh_nav(self):
        done = 0
        for i, ((row, num, snip), q) in enumerate(zip(self.nav_rows, self.s.questions)):
            ans = self.s.is_answered(q["id"])
            done += 1 if ans else 0
            bg = NAV_FLAG if q["id"] in self.s.flags else (NAV_ANS if ans else NAV_UNANS)
            cur = i == self.idx
            num.configure(bg=bg)
            snip.configure(bg="#e6f0fb" if cur else CARD, font=self.app.f_small_b if cur else self.app.f_small)
            row.configure(highlightbackground=ACCENT if cur else BG)
        self.after_idle(self._nav_see)
        self.progress_lbl.configure(text="解答済み %d / %d ・ 見直し %d" % (done, len(self.s.questions),
                                                                       len(self.s.flags)))

    # ---- timer / submit ----
    def tick(self):
        if self.submitted:
            return
        el = time.time() - self.s.start
        if self.s.time_limit:
            rem = self.s.time_limit * 60 - el
            color = "#feb2b2" if rem <= 60 else ("#fbd38d" if rem <= 300 else "white")
            self.timer_lbl.configure(text="残り " + fmt_secs(rem), fg=color)
            if rem <= 0:
                self.finish(timed_out=True)
                return
        else:
            self.timer_lbl.configure(text="経過 " + fmt_secs(el))
        self.later(500, self.tick)

    def confirm_submit(self):
        self.collect()
        un = sum(1 for q in self.s.questions if not self.s.is_answered(q["id"]))
        if self.s.practice:
            if not un or messagebox.askyesno("確認", "未解答のまま採点しますか？", parent=self):
                self.finish()
            return
        msg = "解答を提出しますか？"
        if un:
            msg += "\n\n未解答の問題が %d 問あります。" % un
        if self.s.flags:
            msg += "\n見直しフラグの付いた問題が %d 問あります。" % len(self.s.flags)
        if messagebox.askyesno("提出の確認", msg, parent=self):
            self.finish()

    def finish(self, timed_out=False):
        if self.submitted:
            return
        self.collect()
        self.submitted = True
        try:
            path = self.s.submit(timed_out)
        except Exception as e:
            self.submitted = False
            messagebox.showerror(APP_NAME, "解答データを保存できませんでした:\n%s" % e)
            return
        if timed_out:
            messagebox.showinfo("時間切れ", "試験時間が終了したため、自動で提出しました。")
        if self.s.practice:
            self.app.show(ResultScreen, self.s.test, None, path)
        else:
            self.app.show(ResultScreen, self.s.test, path)

    def abort(self):
        if self.s.practice:
            self.submitted = True
            self.app.show(StatsScreen, self.s.test)
            return
        if messagebox.askyesno("中断の確認", "試験を中断してホームに戻りますか？\n（解答は保存されません）", parent=self):
            self.submitted = True
            self.app.show(HomeScreen, self.s.test.folder)


class ResultScreen(Screen):
    def __init__(self, app, test, path, practice_att=None):
        """path: 解答ファイル。practice_att を渡すと保存しない練習結果として表示する"""
        Screen.__init__(self, app)
        self.test, self.path = test, path
        self.practice_att = practice_att
        self.practice = practice_att is not None
        self.mtime = None
        self.att = None
        self.collapsed = set()
        self.retry_btn = None
        if self.practice:
            _bar, right = header_bar(self, "練習結果 — " + test.title, "練習モード（成績・履歴には記録されません）")
            qids = [r["question_id"] for r in practice_att.get("responses", [])]
            ttk.Button(right, text="もう一度解く", style="Accent.TButton",
                       command=lambda: app.start_exam(test, qids, "practice")).pack(side="right", padx=4, pady=10)
            ttk.Button(right, text="← 成績・履歴", command=lambda: app.show(StatsScreen, test)).pack(side="right", padx=4)
        else:
            _bar, right = header_bar(self, "結果 — " + test.title, os.path.basename(path))
            ttk.Button(right, text="解答ファイルの場所", command=lambda: open_path(os.path.dirname(path))).pack(
                side="right", padx=4, pady=10)
            self.retry_btn = ttk.Button(right, text="不正解の問題を解き直す", command=self.retry)
            self.retry_btn.pack(side="right", padx=4)
            ttk.Button(right, text="成績・履歴", command=lambda: app.show(StatsScreen, test)).pack(side="right", padx=4)
            ttk.Button(right, text="← ホーム", command=lambda: app.show(HomeScreen, test.folder)).pack(side="right",
                                                                                                    padx=4)

        self.banner = tk.Frame(self, bg="#fefcbf", highlightbackground="#ecc94b", highlightthickness=1)
        self.filter_var = tk.StringVar(value="all")
        self.filter_bar = ttk.Frame(self)
        self.filter_bar.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Label(self.filter_bar, text="問題の表示:", font=app.f_bold).pack(side="left", padx=(0, 8))
        self.filter_btns = {}
        for key in ("all", "ok", "ng", "pend"):
            rb = ttk.Radiobutton(self.filter_bar, text=key, value=key, variable=self.filter_var,
                                 style="Filter.Toolbutton", command=self.on_filter)
            rb.pack(side="left", padx=2)
            self.filter_btns[key] = rb
        ttk.Button(self.filter_bar, text="すべて閉じる", command=lambda: self.set_all_collapsed(True)).pack(
            side="right", padx=2)
        ttk.Button(self.filter_bar, text="すべて開く", command=lambda: self.set_all_collapsed(False)).pack(
            side="right", padx=2)
        fr, self.text = make_text(self, app.f_body, height=20)
        fr.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self.fr = fr
        t = self.text
        t.tag_configure("h1", font=app.f_h1, spacing3=6)
        t.tag_configure("h2", font=app.f_h2, spacing1=10, spacing3=4)
        t.tag_configure("score", font=app.f_score)
        t.tag_configure("pass", foreground=OK, font=app.f_score)
        t.tag_configure("fail", foreground=NG, font=app.f_score)
        t.tag_configure("ok", foreground=OK, font=app.f_h2)
        t.tag_configure("ng", foreground=NG, font=app.f_h2)
        t.tag_configure("pend", foreground=PEND, font=app.f_bold)
        t.tag_configure("sub", foreground=SUB)
        t.tag_configure("label", foreground=SUB, font=app.f_bold, spacing1=6)
        t.tag_configure("ind", lmargin1=app.px(18), lmargin2=app.px(18))
        t.tag_configure("code", font=app.f_code, background="#f1f3f6")
        t.tag_configure("fb", background="#f0fff4", lmargin1=app.px(18), lmargin2=app.px(18))
        t.tag_configure("rule", foreground=BORDER)
        t.tag_configure("hdr", lmargin1=0)
        t.tag_bind("hdr", "<Enter>", lambda e: t.configure(cursor="hand2"))
        t.tag_bind("hdr", "<Leave>", lambda e: t.configure(cursor="xterm"))
        self.load()
        if not self.practice:
            self.poll()

    def load(self):
        if self.practice:
            self.att = self.practice_att
            self.render()
            return
        try:
            self.att = read_json(self.path)
            self.mtime = os.path.getmtime(self.path)
        except Exception as e:
            self.att = None
            self.mtime = None
            self.text.configure(state="normal")
            self.text.delete("1.0", "end")
            self.text.insert("end", "解答ファイルを読み込めません:\n%s\n\n%s" % (self.path, e))
            self.text.configure(state="disabled")
            return
        self.test.load()
        self.render()

    def poll(self):
        try:
            m = os.path.getmtime(self.path)
            if m != self.mtime:
                self.load()
        except OSError:
            pass
        self.later(2000, self.poll)

    def render(self):
        app, a, t, test = self.app, self.att, self.text, self.test
        s = summarize(a)
        # banner
        for w in self.banner.winfo_children():
            w.destroy()
        if self.practice:
            if not s["graded"]:
                tk.Label(self.banner, text="AI採点の対象問題は練習モードでは採点されません。模範解答・解説と見比べて確認してください。",
                         bg="#fefcbf", fg="#744210", font=app.f_bold).pack(anchor="w", padx=12, pady=8)
                self.banner.pack(fill="x", padx=12, pady=(12, 0), before=self.filter_bar)
            else:
                self.banner.pack_forget()
        elif not s["graded"]:
            msg = "「%s」の回答が終わりました。採点してください。" % test.name
            self.ai_msg = msg
            tk.Label(self.banner, text="AI採点待ち（%d問）— 生成AIに次のように伝えてください:" % s["pending"],
                     bg="#fefcbf", fg="#744210", font=app.f_bold).pack(anchor="w", padx=12, pady=(8, 2))
            row = tk.Frame(self.banner, bg="#fefcbf")
            row.pack(fill="x", padx=12, pady=(0, 8))
            tk.Label(row, text=msg, bg="#fefcbf", fg=FG, font=app.f_q).pack(side="left")
            ttk.Button(row, text="コピー", command=lambda: app.copy(self.ai_msg)).pack(side="left", padx=10)
            tk.Label(row, text="採点が完了すると自動で表示が更新されます", bg="#fefcbf", fg=SUB,
                     font=app.f_small).pack(side="right")
            self.banner.pack(fill="x", padx=12, pady=(12, 0), before=self.filter_bar)
        else:
            self.banner.pack_forget()

        wrong = [r for r in a.get("responses", []) if response_correct(r) is False and r.get("question_id") in test.qmap]
        self.retry_ids = [r["question_id"] for r in wrong]
        if self.retry_btn is not None:
            self.retry_btn.state(["!disabled"] if (self.retry_ids and test.ok) else ["disabled"])
            self.retry_btn.configure(text="不正解の問題を解き直す（%d問）" % len(self.retry_ids))

        y = t.yview()[0]
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", a.get("test_title") or test.title, "h1")
        t.insert("end", "\n")
        el = a.get("elapsed_seconds") or 0
        info = "%sモード ・ 受験日時 %s ・ 所要時間 %s" % (
            MODE_LABEL.get(a.get("mode"), a.get("mode")), fmt_dt(a.get("submitted_at")), fmt_secs(el))
        if a.get("time_limit_minutes"):
            info += "（制限 %s分）" % fmt_num(a.get("time_limit_minutes"))
        if a.get("timed_out"):
            info += " ・ 時間切れ"
        t.insert("end", info + "\n\n", "sub")
        if s["graded"]:
            t.insert("end", "%s / %s 点   " % (fmt_num(s["score"]), fmt_num(s["max_score"])), "score")
            t.insert("end", "合格" if s["passed"] else "不合格", "pass" if s["passed"] else "fail")
            t.insert("end", "   （合格点 %s 点）\n" % fmt_num(s["passing"]), "sub")
        else:
            t.insert("end", "採点中（AI採点待ち %d 問）\n" % s["pending"], "pend")
        t.insert("end", "正解 %d / %d 問\n" % (s["correct"], s["count"]))
        if a.get("overall_feedback"):
            t.insert("end", "\nAIによる総評\n", "label")
            insert_rich(t, a["overall_feedback"], ("fb",))

        # category breakdown
        cats = {}
        for r in a.get("responses", []):
            q = test.qmap.get(r.get("question_id"))
            c = (q or {}).get("category") or ""
            ok = response_correct(r)
            if not c or ok is None:
                continue
            d = cats.setdefault(c, [0, 0])
            d[1] += 1
            d[0] += 1 if ok else 0
        if cats:
            t.insert("end", "\n分野別の正答率\n", "label")
            for c, (ok, n) in sorted(cats.items(), key=lambda x: x[1][0] / float(x[1][1])):
                pct = int(round(100.0 * ok / n))
                bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
                t.insert("end", "%s  %3d%%  %d/%d  %s\n" % (bar, pct, ok, n, c), ("ind",))

        resps = a.get("responses", [])
        counts = {"all": len(resps), "ok": 0, "ng": 0, "pend": 0}
        for r in resps:
            ok = response_correct(r)
            counts["ok" if ok else ("ng" if ok is False else "pend")] += 1
        names = {"all": "すべて", "ok": "○ 正解", "ng": "× 不正解", "pend": "… 採点待ち"}
        for key, rb in self.filter_btns.items():
            rb.configure(text="%s（%d）" % (names[key], counts[key]))
            rb.state(["!disabled"] if counts[key] else ["disabled"])
            if key == "pend" and not counts["pend"]:
                rb.pack_forget()
            elif key == "pend" and not rb.winfo_ismapped():
                rb.pack(side="left", padx=2)
        flt = self.filter_var.get()
        if flt != "all" and not counts.get(flt):
            flt = "all"
            self.filter_var.set("all")

        t.insert("end", "\n", "")
        t.mark_set("qsec", "end-1c")
        t.mark_gravity("qsec", "left")
        t.insert("end", "問題ごとの結果%s\n" % ("" if flt == "all" else "（%sのみ）" % names[flt]), "h2")
        for i, r in enumerate(resps, 1):
            q = test.qmap.get(r.get("question_id"))
            ok = response_correct(r)
            if flt != "all" and flt != ("ok" if ok else ("ng" if ok is False else "pend")):
                continue
            t.insert("end", "─" * 60 + "\n", "rule")
            key = str(i)
            closed = key in self.collapsed
            htag = "hdr_" + key
            t.mark_set("qh_" + key, "end-1c")
            t.mark_gravity("qh_" + key, "left")
            mark = "○ 正解" if ok else ("× 不正解" if ok is False else "… 採点待ち")
            t.insert("end", ("▶ " if closed else "▼ ") + "問%d  " % i, ("h2", "hdr", htag))
            t.insert("end", mark, ("ok" if ok else ("ng" if ok is False else "pend"), "hdr", htag))
            ep = r.get("earned_points")
            t.insert("end", "   %s / %s 点  [%s]%s%s" % (
                fmt_num(ep) if is_num(ep) else "-", fmt_num(r.get("points")),
                TYPE_LABEL.get(r.get("type"), r.get("type")),
                ("  ・  " + q["category"]) if q and q.get("category") else "",
                "  ・ 見直しフラグ" if r.get("flagged") else ""), ("sub", "hdr", htag))
            if closed and q is not None:
                t.insert("end", "   " + question_snippet(q.get("question", ""), 30), ("sub", "hdr", htag))
            t.insert("end", "\n", ("hdr", htag))
            t.tag_bind(htag, "<Button-1>", lambda e, k=key: self.toggle(k))
            if closed:
                continue
            if q is None:
                t.insert("end", "（この問題は questions.json に見つかりません: %s）\n" % r.get("question_id"), "sub")
                continue
            insert_rich(t, q.get("question", ""), ("ind",))
            t.insert("end", "あなたの解答\n", ("label", "ind"))
            insert_rich(t, self.fmt_response(q, r.get("response")), ("ind",))
            t.insert("end", "正解・模範解答\n", ("label", "ind"))
            insert_rich(t, self.fmt_answer(q), ("ind",))
            if r.get("feedback"):
                t.insert("end", "採点コメント\n", ("label", "ind"))
                insert_rich(t, r["feedback"], ("fb",))
            if q.get("explanation"):
                t.insert("end", "解説\n", ("label", "ind"))
                insert_rich(t, q["explanation"], ("ind",))
        t.configure(state="disabled")
        t.yview_moveto(y)

    @staticmethod
    def fmt_response(q, v):
        if v is None or v == [] or (isinstance(v, str) and not v.strip()):
            return "（未解答）"
        if q["type"] in ("single", "multiple"):
            cm = dict((c["id"], c["text"]) for c in q["choices"])
            ids = [v] if isinstance(v, str) else list(v)
            return "\n".join("%s. %s" % (i, cm.get(i, "?")) for i in ids)
        return str(v)

    @staticmethod
    def fmt_answer(q):
        if q["type"] in ("single", "multiple"):
            return ResultScreen.fmt_response(q, q["answer"])
        if q["type"] == "text":
            return " / ".join(q["answer"])
        return q["answer"]

    def on_filter(self):
        if self.att is None:
            return
        self.render()
        self.text.yview("qsec")

    def toggle(self, key):
        """問題の詳細を開閉。クリックした見出しの画面上の位置は保つ"""
        t = self.text
        info = t.dlineinfo("qh_" + key)
        yoff = info[1] if info else 0
        if key in self.collapsed:
            self.collapsed.discard(key)
        else:
            self.collapsed.add(key)
        self.render()
        t.update_idletasks()
        t.yview("qh_" + key)
        if yoff:
            t.yview_scroll(-yoff, "pixels")
        return "break"

    def set_all_collapsed(self, closed):
        if self.att is None:
            return
        n = len(self.att.get("responses", []))
        self.collapsed = set(str(i) for i in range(1, n + 1)) if closed else set()
        self.render()
        self.text.yview("qsec")

    def retry(self):
        if self.retry_ids:
            self.app.start_exam(self.test, self.retry_ids, "retry")


class StatsScreen(Screen):
    def __init__(self, app, test):
        Screen.__init__(self, app)
        test.load()
        self.test = test
        atts = test.load_attempts()
        stats = question_stats(test, atts)
        weak = weak_ids(test, stats)
        self.paths = {}

        _bar, right = header_bar(self, "成績・履歴 — " + test.title,
                                 "苦手問題 = 直近の解答が不正解、または正答率 %d%% 未満" % int(WEAK_RATE * 100))
        wb = ttk.Button(right, text="苦手問題だけ解く（%d問）" % len(weak), style="Accent.TButton",
                        command=lambda: app.start_exam(test, weak, "weak"))
        wb.pack(side="right", padx=4, pady=10)
        if not weak or not test.ok:
            wb.state(["disabled"])
        ttk.Button(right, text="← ホーム", command=lambda: app.show(HomeScreen, test.folder)).pack(side="right", padx=4)

        graded = [(a, summarize(a)) for _p, a in atts]
        normal = [s for a, s in graded if s["graded"] and a.get("mode", "normal") == "normal"]
        summ = "受験回数 %d 回" % len(atts)
        if normal:
            summ += "   ・ 通常モード: 平均 %s 点 / 最高 %s 点 / 合格 %d 回" % (
                fmt_num(sum(s["score"] for s in normal) / len(normal)), fmt_num(max(s["score"] for s in normal)),
                sum(1 for s in normal if s["passed"]))
        ttk.Label(self, text=summ, font=app.f_bold).pack(anchor="w", padx=14, pady=(10, 0))

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=10)

        # history
        f1 = ttk.Frame(nb, padding=6)
        nb.add(f1, text="受験履歴")
        cols = ("date", "mode", "n", "score", "result", "status")
        tv = ttk.Treeview(f1, columns=cols, show="headings", selectmode="browse")
        for c, lab, w in (("date", "受験日時", 160), ("mode", "モード", 90), ("n", "問題数", 70),
                          ("score", "得点", 110), ("result", "合否", 80), ("status", "状態", 120)):
            tv.heading(c, text=lab)
            tv.column(c, width=app.px(w), anchor="center")
        tv.tag_configure("pass", foreground=OK)
        tv.tag_configure("fail", foreground=NG)
        tv.tag_configure("pend", foreground=PEND)
        for p, a in atts:
            s = summarize(a)
            if s["graded"]:
                vals = (fmt_dt(a.get("submitted_at")), MODE_LABEL.get(a.get("mode"), a.get("mode")), s["count"],
                        "%s/%s" % (fmt_num(s["score"]), fmt_num(s["max_score"])), "合格" if s["passed"] else "不合格",
                        "採点済み")
                tag = "pass" if s["passed"] else "fail"
            else:
                vals = (fmt_dt(a.get("submitted_at")), MODE_LABEL.get(a.get("mode"), a.get("mode")), s["count"],
                        "-", "-", "AI採点待ち")
                tag = "pend"
            iid = tv.insert("", "end", values=vals, tags=(tag,))
            self.paths[iid] = p
        sb = ttk.Scrollbar(f1, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        tv.bind("<Double-1>", lambda e: self.open_result(tv))

        # per question
        f2 = ttk.Frame(nb, padding=6)
        nb.add(f2, text="問題別成績（苦手 %d問）" % len(weak))
        cols = ("no", "weak", "rate", "n", "last", "cat", "type", "q")
        tq = ttk.Treeview(f2, columns=cols, show="headings")
        for c, lab, w, anc in (("no", "No", 50, "center"), ("weak", "苦手", 60, "center"),
                               ("rate", "正答率", 80, "center"), ("n", "解答数", 70, "center"),
                               ("last", "直近", 60, "center"), ("cat", "カテゴリ", 140, "w"),
                               ("type", "形式", 80, "center"), ("q", "問題文", 420, "w")):
            tq.heading(c, text=lab)
            tq.column(c, width=app.px(w), anchor=anc, stretch=(c == "q"))
        tq.tag_configure("weak", background="#fff5f5", foreground=NG)
        rows = []
        for i, q in enumerate(test.questions, 1):
            st = stats.get(q["id"])
            snippet = question_snippet(q.get("question", ""), 80)
            if st:
                rows.append((0 if st["weak"] else 1, st["rate"], i, (
                    i, "●" if st["weak"] else "", "%d%%" % round(st["rate"] * 100), st["n"],
                    "○" if st["last"] else "×", q.get("category", ""), TYPE_LABEL[q["type"]], snippet),
                    "weak" if st["weak"] else ""))
            else:
                rows.append((2, 0, i, (i, "", "-", 0, "-", q.get("category", ""), TYPE_LABEL[q["type"]], snippet), ""))
        for r in sorted(rows, key=lambda x: (x[0], x[1], x[2])):
            tq.insert("", "end", iid=test.questions[r[2] - 1]["id"], values=r[3], tags=(r[4],) if r[4] else ())
        tq.bind("<Double-1>", lambda e: self.practice(tq))
        ttk.Label(f2, text="ダブルクリックでその問題だけ練習できます（成績・履歴には記録されません）",
                  foreground=SUB).pack(side="bottom", anchor="w", pady=(4, 0))
        sb2 = ttk.Scrollbar(f2, orient="vertical", command=tq.yview)
        tq.configure(yscrollcommand=sb2.set)
        tq.pack(side="left", fill="both", expand=True)
        sb2.pack(side="left", fill="y")

    def practice(self, tq):
        sel = tq.selection()
        if sel and sel[0] in self.test.qmap:
            self.app.start_exam(self.test, [sel[0]], "practice")

    def open_result(self, tv):
        sel = tv.selection()
        if sel and sel[0] in self.paths:
            self.app.show(ResultScreen, self.test, self.paths[sel[0]])


# ====================================================================
# app
# ====================================================================
class App(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        self.title("%s  v%s" % (APP_NAME, APP_VERSION))
        # ウィンドウ/タスクバーのアイコン（exe 実行時は同梱した app.ico、開発時は src/app.ico）
        ico = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "app.ico")
        if os.path.isfile(ico):
            try:
                self.iconbitmap(ico)            # このウィンドウ
                self.iconbitmap(default=ico)    # 以降のダイアログ等
            except tk.TclError:
                pass
        self.scale = self.winfo_fpixels("1i") / 96.0
        self.geometry("%dx%d" % (self.px(1240), self.px(800)))
        self.minsize(self.px(900), self.px(600))
        self.configure(bg=BG)
        fams = set(tkfont.families(self))
        ff = next((f for f in ("Yu Gothic UI", "Meiryo UI", "Meiryo", "MS UI Gothic") if f in fams), "TkDefaultFont")
        mono = next((f for f in ("BIZ UDGothic", "MS Gothic", "Consolas") if f in fams), "TkFixedFont")
        self.f_body = (ff, 10)
        self.f_small = (ff, 9)
        self.f_small_b = (ff, 9, "bold")
        self.f_bold = (ff, 10, "bold")
        self.f_q = (ff, 12)
        self.f_h1 = (ff, 16, "bold")
        self.f_h2 = (ff, 13, "bold")
        self.f_score = (ff, 22, "bold")
        self.f_timer = ("Consolas", 16, "bold")
        self.f_code = (mono, 11)
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
            try:
                tkfont.nametofont(name).configure(family=ff, size=10)
            except tk.TclError:
                pass
        self._style(ff)
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.container.app = self
        self.current = None
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<FocusIn>", self._focus_in, add="+")
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show(HomeScreen)

    def px(self, v):
        return int(round(v * self.scale))

    def _style(self, ff):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, font=(ff, 10), bordercolor=BORDER,
                     lightcolor=BG, darkcolor=BG, troughcolor="#e6eaf0")
        st.configure("TFrame", background=BG)
        st.configure("TLabel", background=BG, foreground=FG)
        st.configure("TButton", padding=(12, 6), background=CARD, bordercolor=BORDER,
                     lightcolor=CARD, darkcolor=CARD, focuscolor=CARD)
        st.map("TButton", background=[("disabled", "#eef1f5"), ("pressed", "#dfe6ef"), ("active", "#edf2f7")],
               foreground=[("disabled", "#a0aec0")])
        st.configure("Accent.TButton", background=ACCENT, foreground="white", bordercolor=ACCENT_D,
                     lightcolor=ACCENT, darkcolor=ACCENT, focuscolor=ACCENT, font=(ff, 10, "bold"))
        st.map("Accent.TButton", background=[("disabled", "#a9bdd3"), ("pressed", "#1e4e80"), ("active", ACCENT_D)],
               foreground=[("disabled", "#edf2f7")])
        st.configure("Treeview", background=CARD, fieldbackground=CARD, rowheight=self.px(28), bordercolor=BORDER)
        st.map("Treeview", background=[("selected", "#cfe3f7")], foreground=[("selected", FG)])
        st.configure("Treeview.Heading", background="#e9eef4", font=(ff, 10, "bold"), relief="flat", padding=4)
        st.configure("TNotebook", background=BG, bordercolor=BORDER)
        st.configure("TNotebook.Tab", padding=(16, 6), background="#e6eaf0")
        st.map("TNotebook.Tab", background=[("selected", CARD)])
        st.configure("TLabelframe", background=BG)
        st.configure("TLabelframe.Label", background=BG, foreground=SUB, font=(ff, 10, "bold"))
        st.configure("Filter.Toolbutton", padding=(12, 5), background=CARD, bordercolor=BORDER,
                     lightcolor=CARD, darkcolor=CARD, relief="solid", borderwidth=1)
        st.map("Filter.Toolbutton", background=[("selected", ACCENT), ("active", "#edf2f7")],
               foreground=[("disabled", "#b4bfcc"), ("selected", "white")], bordercolor=[("selected", ACCENT_D)])
        st.configure("TCheckbutton", background=BG, indicatorsize=self.px(15), indicatordiameter=self.px(15))
        st.map("TCheckbutton", background=[("active", BG)])
        st.configure("TEntry", padding=6, fieldbackground=CARD)
        st.configure("TPanedwindow", background=BG)

    def _focus_in(self, e):
        w = e.widget
        if isinstance(w, (tk.Entry, ttk.Entry, tk.Text)):
            set_ime_font(w)

    def _wheel(self, e):
        w = self.winfo_containing(e.x_root, e.y_root)
        if w is None or isinstance(w, (tk.Text, ttk.Treeview)):
            return
        while w is not None:
            if getattr(w, "_scrollframe", False):
                w.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
                return
            if isinstance(w, ScrollFrame):
                w.canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
                return
            w = w.master

    def copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo(APP_NAME, "クリップボードにコピーしました:\n\n" + text)

    def show(self, cls, *args):
        if self.current is not None:
            self.current.destroy()
        self.current = cls(self, *args)
        self.current.pack(fill="both", expand=True)

    def start_exam(self, test, qids, mode):
        test.load()
        if not test.ok:
            messagebox.showerror(APP_NAME, "テストにエラーがあります:\n" + "\n".join(test.errors[:10]))
            return
        sess = ExamSession(test, qids, mode)
        if not sess.questions:
            messagebox.showinfo(APP_NAME, "出題できる問題がありません。")
            return
        tl = ("%s分" % fmt_num(sess.time_limit)) if sess.time_limit else "制限なし"
        if mode != "practice" and not messagebox.askokcancel("試験開始", "%s\n\n%sモード ・ %d問 ・ 試験時間 %s\n\nOKを押すと開始します。" % (
                test.title, MODE_LABEL.get(mode, mode), len(sess.questions), tl)):
            return
        sess.start = time.time()
        sess.started_at = now_iso()
        self.show(ExamScreen, sess)

    def on_close(self):
        if isinstance(self.current, ExamScreen) and not self.current.submitted and not self.current.s.practice:
            if not messagebox.askyesno(APP_NAME, "試験中です。終了すると解答は保存されません。終了しますか？"):
                return
        self.destroy()


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
