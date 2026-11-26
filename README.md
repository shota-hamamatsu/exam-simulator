# 試験シミュレーター

生成AIに問題を作らせて、模擬試験として受験・採点できる Windows 向けアプリです。

## ダウンロード

[Releases](https://github.com/shota-hamamatsu/exam-simulator/releases/latest) から `ExamSimulator.zip` をダウンロードして展開し、`ExamSimulator.exe` を起動してください。使い方は zip 内の `README.txt` を参照してください。

## 構成

- `src/` … アプリのソース（Python / tkinter）
- `package/` … 配布 zip に同梱するマニュアルとサンプル問題
- `build.bat` … exe をビルドし、`dist/ExamSimulator.zip` を作成（Python + PyInstaller が必要）
