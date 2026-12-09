# Pasang EA SniperFeedWeb ke MT5 yang sudah terpasang dan sudah login.
# Yang dikerjakan: cari folder data MT5, unduh EA dari GitHub, isi kunci rahasia, kompilasi.
# EA ini hanya membaca harga dan mengirimnya ke server Sniper XAU Desk; tidak ada fungsi order.
$ErrorActionPreference = 'Stop'
$src = 'https://raw.githubusercontent.com/prakosoharis/trade/main/sniper_desk/mt5/SniperFeedWeb.mq5'

Write-Host '== Pasang EA SniperFeedWeb ==' -ForegroundColor Cyan

# 1. Folder data MT5 (yang paling baru dipakai)
$root = Join-Path $env:APPDATA 'MetaQuotes\Terminal'
$cands = Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
  Where-Object { Test-Path (Join-Path $_.FullName 'MQL5\Experts') } |
  Sort-Object { (Get-Item (Join-Path $_.FullName 'MQL5')).LastWriteTime } -Descending
if (-not $cands) { Write-Host 'Folder data MT5 tidak ditemukan. Buka MT5 sekali, login, lalu jalankan lagi.' -ForegroundColor Red; return }
$data = $cands[0].FullName
$origin = Join-Path $data 'origin.txt'
$inst = if (Test-Path $origin) { (Get-Content $origin -Raw).Trim() } else { '' }
$editor = Join-Path $inst 'metaeditor64.exe'
if (-not (Test-Path $editor)) {
  $found = Get-ChildItem 'C:\Program Files', 'C:\Program Files (x86)', $env:USERPROFILE -Filter metaeditor64.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($found) { $editor = $found.FullName } else { Write-Host 'metaeditor64.exe tidak ditemukan.' -ForegroundColor Red; return }
}
Write-Host "Folder data MT5 : $data"
Write-Host "MetaEditor      : $editor"

# 2. Kunci rahasia (ditempel dari tab 'kunci EA', tidak dicetak ke layar)
$sec = Read-Host 'Tempel kunci (teks setelah FEED_TOKEN=) lalu Enter' -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
if ($token -notmatch '^[0-9a-fA-F]{20,}$') { Write-Host 'Kunci tidak dikenali (harus huruf a-f dan angka). Jalankan lagi.' -ForegroundColor Red; return }

# 3. Unduh EA dan isi kunci sebagai nilai bawaan
$dst = Join-Path $data 'MQL5\Experts\SniperFeedWeb.mq5'
$code = (Invoke-WebRequest $src -UseBasicParsing).Content
$code = $code -replace 'input string InpToken    = "";', ('input string InpToken    = "' + $token + '";')
[IO.File]::WriteAllText($dst, $code, (New-Object System.Text.UTF8Encoding $true))
Write-Host "EA disimpan     : $dst"

# 4. Kompilasi
$log = Join-Path $env:TEMP 'SniperFeedWeb_compile.log'
Remove-Item $log -ErrorAction SilentlyContinue
Start-Process -FilePath $editor -ArgumentList "/compile:`"$dst`"", "/log:`"$log`"" -Wait
$ex5 = [IO.Path]::ChangeExtension($dst, '.ex5')
if (Test-Path $ex5) {
  Write-Host 'Kompilasi berhasil.' -ForegroundColor Green
} else {
  Write-Host 'Kompilasi gagal. Isi log:' -ForegroundColor Red
  if (Test-Path $log) { Get-Content $log }
  return
}

Write-Host ''
Write-Host 'Langkah terakhir di MT5:' -ForegroundColor Cyan
Write-Host ' 1. Tools > Options > Expert Advisors: centang "Allow WebRequest for listed URL",'
Write-Host '    tambahkan https://trade.deluwang.online lalu OK.'
Write-Host ' 2. Navigator > Expert Advisors: klik kanan > Refresh.'
Write-Host ' 3. Seret SniperFeedWeb ke chart XAUUSD, lalu OK (kunci sudah terisi).'
Write-Host ' 4. Tutup jendela Remote Desktop dengan X, jangan Sign out.'
