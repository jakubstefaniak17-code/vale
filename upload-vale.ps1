param(
    [string]$RepoUrl = "https://github.com/jakubstefaniak17-code/vale.git"
)

$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "VALE - wysyłanie projektu na GitHub"

Write-Host ""
Write-Host "VALE: przygotowanie wysyłania projektu na GitHub" -ForegroundColor Cyan
Write-Host "Repozytorium docelowe: $RepoUrl"
Write-Host ""

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "Nie znaleziono programu Git." -ForegroundColor Red
    Write-Host "Zainstaluj Git for Windows, uruchom ponownie ten skrypt i spróbuj ponownie."
    Read-Host "Naciśnij Enter, aby zamknąć"
    exit 1
}

$bundleCandidates = @(
    (Join-Path $PSScriptRoot "vale-mvp-0.1.0-approved.bundle"),
    (Join-Path $env:USERPROFILE "Downloads\vale-mvp-0.1.0-approved.bundle")
)

$bundlePath = $bundleCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $bundlePath) {
    Write-Host "Nie znaleziono pliku vale-mvp-0.1.0-approved.bundle." -ForegroundColor Red
    Write-Host "Umieść plik obok tego skryptu i uruchom go ponownie."
    Read-Host "Naciśnij Enter, aby zamknąć"
    exit 1
}

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$workDir = Join-Path $env:TEMP "vale-upload-$stamp"

try {
    Write-Host "1/4 Odtwarzam zatwierdzone repozytorium..." -ForegroundColor Yellow
    git clone "$bundlePath" "$workDir"
    if ($LASTEXITCODE -ne 0) { throw "Nie udało się odtworzyć repozytorium z bundle." }

    Set-Location "$workDir"

    Write-Host "2/4 Ustawiam repozytorium GitHub..." -ForegroundColor Yellow
    git remote set-url origin "$RepoUrl"
    if ($LASTEXITCODE -ne 0) { throw "Nie udało się ustawić repozytorium zdalnego." }

    Write-Host "3/4 Wysyłam gałąź main..." -ForegroundColor Yellow
    git push -u origin main
    if ($LASTEXITCODE -ne 0) {
        throw "GitHub odrzucił wysyłanie. Zaloguj się w wyświetlonym oknie na konto mające zapis do repozytorium."
    }

    Write-Host "4/4 Wysyłam tag v0.1.0..." -ForegroundColor Yellow
    git push origin refs/tags/v0.1.0
    if ($LASTEXITCODE -ne 0) { throw "Gałąź została wysłana, ale nie udało się wysłać tagu v0.1.0." }

    Write-Host ""
    Write-Host "Gotowe. Projekt VALE został wysłany na GitHub." -ForegroundColor Green
    Start-Process ($RepoUrl -replace "\.git$", "")
}
catch {
    Write-Host ""
    Write-Host "Nie udało się zakończyć operacji:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ""
    Write-Host "Najczęstsza przyczyna: zalogowano inne konto GitHub albo konto nie ma prawa zapisu."
}
finally {
    Write-Host ""
    Read-Host "Naciśnij Enter, aby zamknąć"
}
