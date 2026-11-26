@echo off
rem Build dist\ExamSimulator.zip for GitHub Releases (requires Python + PyInstaller).
rem   dist\ExamSimulator\     = ExamSimulator.exe + contents of package\ (manual, sample tests)
rem   dist\ExamSimulator.zip  = zipped dist\ExamSimulator\
rem To regenerate the icon first: python src\make_icon.py
cd /d %~dp0
if exist dist rmdir /s /q dist
python -m PyInstaller --noconfirm --onefile --windowed --name ExamSimulator --icon "%~dp0src\app.ico" --add-data "%~dp0src\app.ico;." --distpath dist\ExamSimulator --workpath build --specpath build src\exam_simulator.py
if errorlevel 1 exit /b 1
rmdir /s /q build
xcopy /e /i /y /q package dist\ExamSimulator >nul
powershell -NoProfile -Command "Compress-Archive -Path 'dist\ExamSimulator' -DestinationPath 'dist\ExamSimulator.zip' -Force"
echo Built dist\ExamSimulator.zip
