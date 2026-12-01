$ErrorActionPreference = "Stop"
# Для Windows. Окружение и результаты остаются в корне лабораторной.
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Не удалось создать окружение Python" }
    & .\.venv\Scripts\python.exe -m pip install -r artifacts\requirements.txt pyinstaller==6.17.0
    if ($LASTEXITCODE -ne 0) { throw "Не удалось установить зависимости" }
    & .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --name secur artifacts\secur.py
    if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать secur.exe" }
    & .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --name sys_doc --add-data "artifacts\common.py;." --add-data "artifacts\document_crypto.py;." --add-data "artifacts\secur.py;." --add-data "artifacts\requirements.txt;." artifacts\sys_doc.py
    if ($LASTEXITCODE -ne 0) { throw "Не удалось собрать sys_doc.exe" }
    Write-Host "Готовы dist\sys_doc.exe и dist\secur.exe. Храните их рядом."
} finally {
    Pop-Location
}
