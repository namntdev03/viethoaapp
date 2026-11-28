# Ra một phiên bản mới:   .\tools\release.ps1 1.1.0
# Ghi số phiên bản vào app/VERSION, tạo thẻ v1.1.0 rồi đẩy lên GitHub; GitHub build và đăng bản phát hành.
# Hãy commit mọi thay đổi trước khi chạy.
param([Parameter(Mandatory = $true)][string]$Version)

Set-Location (Split-Path $PSScriptRoot -Parent)

function Stop-Release([string]$why) { Write-Host "Dừng: $why" -ForegroundColor Red; exit 1 }

if ($Version -notmatch '^\d+\.\d+\.\d+$') { Stop-Release "phiên bản phải có dạng 1.2.3" }
if (-not (Test-Path .git)) { Stop-Release "thư mục này chưa là kho Git" }
if (-not (git remote)) { Stop-Release "chưa nối kho GitHub (git remote add origin ...)" }
$current = (Get-Content app/VERSION -Raw).Trim()
if ([version]$Version -lt [version]$current) { Stop-Release "$Version cũ hơn bản hiện tại $current" }
if (git tag --list "v$Version") { Stop-Release "thẻ v$Version đã có" }
if (git status --porcelain) { Stop-Release "còn thay đổi chưa commit" }

& .\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { Stop-Release "kiểm thử chưa đạt" }

if ($Version -ne $current) {
    Set-Content app/VERSION $Version -Encoding Ascii
    git add app/VERSION
    git commit -m "Phiên bản $Version"
    if ($LASTEXITCODE -ne 0) { Stop-Release "không commit được số phiên bản" }
}
git tag -a "v$Version" -m "v$Version"
if ($LASTEXITCODE -ne 0) { Stop-Release "không tạo được thẻ" }
git push origin HEAD "v$Version"
if ($LASTEXITCODE -ne 0) { Stop-Release "đẩy lên GitHub không thành công (thẻ vẫn còn trên máy: git push origin HEAD v$Version)" }
Write-Host "Đã đẩy v$Version. Xem tiến trình build ở tab Actions của kho trên GitHub." -ForegroundColor Green
