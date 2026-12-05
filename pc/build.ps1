param([string]$Out = ".\\pc\\YinonPush.exe")
$ErrorActionPreference = "Stop"
python -m pip install --upgrade pip
python -m pip install -r pc/requirements.txt
python -m PyInstaller --noconfirm --onefile --windowed --name YinonPush pc/main.py
New-Item -ItemType Directory -Force -Path (Split-Path $Out) | Out-Null
Copy-Item "dist/YinonPush.exe" $Out -Force
Write-Host "Built $Out"
