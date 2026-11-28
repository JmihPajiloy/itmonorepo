$ErrorActionPreference = "Stop"
# Выполнять в Windows из папки лабораторной. PyInstaller не кросс-компилятор.
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller==6.17.0
if ($LASTEXITCODE -ne 0) { throw "Не удалось установить зависимости" }
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --name secur secur.py
if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать secur.exe" }
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --name sys_doc --add-data "common.py;." --add-data "secur.py;." --add-data "requirements.txt;." sys_doc.py
if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать sys_doc.exe" }
Write-Host "Готовы dist\sys_doc.exe и dist\secur.exe. Храните их рядом."
