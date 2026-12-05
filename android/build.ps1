$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try { gradle --no-daemon assembleDebug; Copy-Item 'app/build/outputs/apk/debug/app-debug.apk' 'YinonPush.apk' -Force } finally { Pop-Location }
