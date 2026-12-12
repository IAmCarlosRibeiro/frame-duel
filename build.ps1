param([string]$Compiler = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")
$ErrorActionPreference = 'Stop'
if (!(Test-Path -LiteralPath $Compiler)) { throw 'Informe o caminho do ISCC.exe com -Compiler.' }
Push-Location $PSScriptRoot
try {
    $presentMon = 'PresentMon-2.6.1-x64.exe'
    if (!(Test-Path -LiteralPath $presentMon)) {
        Invoke-WebRequest "https://github.com/GameTechDev/PresentMon/releases/download/v2.6.1/$presentMon" -OutFile $presentMon
    }
    if ((Get-FileHash -LiteralPath $presentMon).Hash -ne '809C339627136CB618B1C702A330045614D90BED42A9A4C74F0D817D8142845A') {
        throw 'O SHA-256 do PresentMon não corresponde ao release 2.6.1.'
    }
    & python -c "from visual import badge; badge().save('FrameDuel.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o ícone.' }
    & python -m PyInstaller --noconfirm --windowed --name FrameDuel --icon FrameDuel.ico --exclude-module numpy --add-data "FrameDuel.ico;." --add-data "capturar.ps1;." --add-data "captura-concluida.wav;." --add-binary "$presentMon;." --add-data "PresentMon-LICENSE.txt;." --add-data "Third-Party.txt;." --add-data "LGPL-3.0-only.txt;." --add-data "GPL-3.0-only.txt;." comparar.py
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao empacotar o aplicativo.' }
    & $Compiler FrameDuel.iss
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar o instalador.' }
}
finally {
    Pop-Location
}
