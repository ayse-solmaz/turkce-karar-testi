<#
Bir model sunucusunu yalnızca bu bilgisayarda (127.0.0.1) ve anahtarla başlatır.

  powershell -ExecutionPolicy Bypass -File kurulum\baslat.ps1 -Model von
  powershell -ExecutionPolicy Bypass -File kurulum\baslat.ps1 -Model laya
  powershell -ExecutionPolicy Bypass -File kurulum\baslat.ps1 -Model kev

Model dosyaları önceden indirilmiş olmalı. Sunucular çevrimdışı modda açılır:
kütüphaneler kendi başlarına yeni dosya indiremez.
#>
param([Parameter(Mandatory)][ValidateSet('von', 'laya', 'kev')][string]$Model)
$ErrorActionPreference = 'Stop'
$kok = Split-Path -Parent $PSScriptRoot

$envYolu = Join-Path $kok '.env'
if (-not (Test-Path $envYolu)) { throw ".env yok: önce 'python kiyas.py anahtar' çalıştırın" }
foreach ($satir in Get-Content $envYolu -Encoding UTF8) {
    # -cmatch: Türkçe sistemde -match harfe duyarsızken "I" harfini "ı" sayar ve API_KEY eşleşmez.
    if ($satir -cmatch '^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.+?)\s*$') { Set-Item "env:$($Matches[1])" $Matches[2] }
}

# Ortak: indirme yok, telemetri yok.
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'

switch ($Model) {
    'von' {
        if (-not $env:VON_API_KEY) { throw 'VON_API_KEY yok' }
        # Von'un varsayılanı 0.0.0.0 ve CORS '*'. İkisini de kapatıyoruz.
        $env:VON_CORS_ORIGINS = 'http://127.0.0.1:9'
        & (Join-Path $kok 'ortamlar\von\Scripts\von.exe') serve --host 127.0.0.1 --port 8101 `
            --device cpu --noul-decision raw --on-overflow refuse
    }
    'laya' {
        if (-not $env:LAYA_API_KEY) { throw 'LAYA_API_KEY yok' }
        # Laya'nın varsayılanı 0.0.0.0. Yalnızca çok dilli model yüklenir; başka modele yönlendirme kapalı.
        $env:LAYA_HOST = '127.0.0.1'
        $env:LAYA_PORT = '8102'
        $env:LAYA_DEVICE = 'cpu'
        $env:LAYA_MODELS = 'multilingual'
        $env:LAYA_DEFAULT_MODEL = 'multilingual'
        $env:LAYA_VEGA_DEFAULT = '0'
        $env:LAYA_AUTO_TASK = '0'
        & (Join-Path $kok 'ortamlar\laya\Scripts\laya-serve.exe')
    }
    'kev' {
        if (-not $env:KEV_API_KEY) { throw 'KEV_API_KEY yok' }
        $kev = Join-Path $kok 'kaynaklar\kev'
        Push-Location $kev
        try {
            & (Join-Path $kev '.venv\Scripts\python.exe') -m kev.serve --run jaredpalmer/kev-0.8b `
                --host 127.0.0.1 --port 8103 --device cpu
        }
        finally { Pop-Location }
    }
}
