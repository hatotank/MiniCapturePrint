from pathlib import Path
import queue
import sys
import threading
import shutil
import zipfile
import urllib.request

import tkinter as tk
from tkinter.scrolledtext import ScrolledText

# GUIウィンドウ定義
class LogWindow:
    # ダウンロード処理が完了したことを示すためのセンチネルオブジェクト
    _DONE = object()
    _ERROR = object()

    def __init__(self):
        # Tkinterのルートウィンドウを作成
        self.root = tk.Tk()
        self.root.title("フォントをダウンロード中...")
        self.root.geometry("600x400")

        # ログ表示用のテキストウィジェットを作成
        self.text = ScrolledText(self.root, state='disabled', font=("Consolas", 10))
        self.text.pack(expand=True, fill="both")

        # ログメッセージを一時的に保存するためのキュー
        self.log_queue = queue.Queue()

        # ダウンロード処理が成功したかどうかを示すフラグ
        self.succeeded = False

        # 標準出力と標準エラー出力をこのウィンドウにリダイレクト
        sys.stdout = self
        sys.stderr = self

    def write(self, msg):
        if msg:
            self.log_queue.put(msg)

    def flush(self):
        pass

    def _poll_queue(self):
        try:
            while True:
                item = self.log_queue.get_nowait()
                if item is self._DONE:
                    # ダウンロード処理が完了後、3秒後にウィンドウを閉じる
                    self.root.after(3000, self.root.destroy)
                    return
                elif item is self._ERROR:
                    # エラーが発生した場合、そのままウィンドウを閉じずに残す
                    return

                self.text.configure(state='normal')
                self.text.insert("end", item)
                self.text.see("end")
                self.text.configure(state='disabled')
        except queue.Empty:
            pass

        # 100ミリ秒後に自分自身を予約
        self.root.after(100, self._poll_queue)

    def log(self, msg: str):
        """ログメッセージをキューに追加する"""
        self.log_queue.put(msg + "\n")

    def start(self, task):
        def wrapped_task():
            try:
                task(self.log)
                self.succeeded = True # ダウンロード処理が成功
                self.log("[INFO] 3秒後にウィンドウを閉じ、MiniCapturePrintを起動します...")
            except Exception as e:
                self.log(f"[ERROR] 処理中にエラーが発生しました: {e}")
            finally:
                # 処理の成否に応じて適切なセンチネルをキューに追加する
                if self.succeeded:
                    self.log_queue.put(self._DONE)
                else:
                    self.log_queue.put(self._ERROR)

        threading.Thread(target=wrapped_task, daemon=True).start()
        # ログキューのポーリングを開始し、GUIを表示する
        self._poll_queue()
        self.root.mainloop()

        # ダウンロード処理が成功したかどうかを返す
        return self.succeeded

# 実処理
def main_task(log):
    BASE_DIR = Path(__file__).resolve().parent.parent
    FONTS_DIR = BASE_DIR / "fonts"
    TEMP_ZIP1 = FONTS_DIR / "NotoSansCJKjp.zip"
    TEMP_ZIP2 = FONTS_DIR / "OpenMoji.zip"
    TEMP_ZIP3 = FONTS_DIR / "Jigmo.zip"

    # フォルダが存在しない場合は作成
    FONTS_DIR.mkdir(exist_ok=True)

    def download(url: str, dest: Path):
        if dest.exists():
            log(f"[SKIP] {dest.name} は既に存在します")
            return
        log(f"[GET] {dest.name} をダウンロード中...")
        urllib.request.urlretrieve(url, dest)

    log("=== フォントを準備中 ===")

    # --- フォント ---
    # NotoSansCJKjp (zip 展開)
    # https://github.com/notofonts/noto-cjk
    if not (FONTS_DIR / "NotoSansCJKjp-Medium.otf").exists():
        download("https://github.com/googlefonts/noto-cjk/releases/download/Sans2.004/06_NotoSansCJKjp.zip", TEMP_ZIP1)
        with zipfile.ZipFile(TEMP_ZIP1, 'r') as zp:
            for name in zp.namelist():
                if name.endswith("NotoSansCJKjp-Medium.otf"):
                    log("[UNZIP] NotoSansCJKjp-Medium.otf を抽出")
                    zp.extract(name, FONTS_DIR)
                    (FONTS_DIR / name).rename(FONTS_DIR / "NotoSansCJKjp-Medium.otf")
        log(f"[DEL] {TEMP_ZIP1.name} を削除")
        TEMP_ZIP1.unlink(missing_ok=True)
    else:
        log("[SKIP] NotoSansCJKjp-Medium.otf は既に存在します")

    # OpenMoji (zip 展開)
    # https://github.com/hfg-gmuend/openmoji
    if not (FONTS_DIR / "OpenMoji-black-glyf.ttf").exists():
        download("https://github.com/hfg-gmuend/openmoji/releases/download/16.0.0/openmoji-font.zip", TEMP_ZIP2)
        with zipfile.ZipFile(TEMP_ZIP2, 'r') as zp:
            for name in zp.namelist():
                if name.endswith("OpenMoji-black-glyf.ttf"):
                    log("[UNZIP] OpenMoji-black-glyf.ttf を抽出")
                    zp.extract(name, FONTS_DIR)
                    (FONTS_DIR / name).rename(FONTS_DIR / "OpenMoji-black-glyf.ttf")
                    subdir = FONTS_DIR / Path(name).parent
                    if subdir.exists() and subdir.is_dir():
                        shutil.rmtree(subdir)
        log(f"[DEL] {TEMP_ZIP2.name} を削除")
        TEMP_ZIP2.unlink(missing_ok=True)
    else:
        log("[SKIP] OpenMoji-black-glyf.ttf は既に存在します")

    # Unifont (JP & Upper) (直接ダウンロード)
    # https://unifoundry.com/unifont/
    download(
        "https://unifoundry.com/pub/unifont/unifont-17.0.03/font-builds/unifont_jp-17.0.03.otf",
        FONTS_DIR / "unifont_jp-17.0.03.otf"
    )
    download(
        "https://unifoundry.com/pub/unifont/unifont-17.0.03/font-builds/unifont_upper-17.0.03.otf",
        FONTS_DIR / "unifont_upper-17.0.03.otf"
    )

    # Jigmo (zip 展開)
    # https://kamichikoichi.github.io/jigmo/
    if not ((FONTS_DIR / "Jigmo.ttf").exists() and (FONTS_DIR / "Jigmo2.ttf").exists() and (FONTS_DIR / "Jigmo3.ttf").exists()):
        download("https://kamichikoichi.github.io/jigmo/Jigmo-20250912.zip", TEMP_ZIP3)
        with zipfile.ZipFile(TEMP_ZIP3, 'r') as zp:
            for name in zp.namelist():
                if name.endswith("Jigmo.ttf"):
                    log("[UNZIP] Jigmo.ttf を抽出")
                    zp.extract(name, FONTS_DIR)
                    (FONTS_DIR / name).rename(FONTS_DIR / "Jigmo.ttf")
                if name.endswith("Jigmo2.ttf"):
                    log("[UNZIP] Jigmo2.ttf を抽出")
                    zp.extract(name, FONTS_DIR)
                    (FONTS_DIR / name).rename(FONTS_DIR / "Jigmo2.ttf")
                if name.endswith("Jigmo3.ttf"):
                    log("[UNZIP] Jigmo3.ttf を抽出")
                    zp.extract(name, FONTS_DIR)
                    (FONTS_DIR / name).rename(FONTS_DIR / "Jigmo3.ttf")
        log(f"[DEL] {TEMP_ZIP3.name} を削除")
        TEMP_ZIP3.unlink(missing_ok=True)
    else:
        log("[SKIP] Jigmo.ttf Jigmo2.ttf Jigmo3.ttf は既に存在します")

    log("[完了] すべてのファイルが準備されました。")

# 実行
if __name__ == "__main__":
    gui = LogWindow()
    ok = gui.start(main_task)
    sys.exit(0 if ok else 1)
