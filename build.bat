@echo off
rem Build ExamSimulator.exe (requires Python + PyInstaller).
rem To regenerate the icon first: python src\make_icon.py
cd /d %~dp0
python -m PyInstaller --noconfirm --onefile --windowed --name ExamSimulator --icon "%~dp0src\app.ico" --add-data "%~dp0src\app.ico;." --distpath ExamSimulator --workpath build --specpath build src\exam_simulator.py
rmdir /s /q build
