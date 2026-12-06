# Bootstrap a Windows machine:
#   1. installs git if missing
#   2. clones this repo to ~/dotfiles (or pulls if it's already there)
#   3. hooks the shared profile into your PowerShell profile(s)
#
# On a brand-new machine, run this in PowerShell (change the URL to your repo):
#   irm https://raw.githubusercontent.com/<your-username>/dotfiles/main/install.ps1 | iex

$RepoUrl = 'https://github.com/<your-username>/dotfiles.git'
$Dest    = Join-Path $HOME 'dotfiles'

function Update-SessionPath {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host 'Installing git...' -ForegroundColor Cyan
    winget install --id Git.Git --exact --silent --accept-package-agreements --accept-source-agreements
    Update-SessionPath
}

if (Test-Path (Join-Path $Dest '.git')) {
    git -C $Dest pull --ff-only
} else {
    git clone $RepoUrl $Dest
}

# Windows PowerShell 5.1 blocks local scripts by default; allow them for this user.
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force

# Hook both PowerShell 7 and Windows PowerShell 5.1 profiles.
$docs = [Environment]::GetFolderPath('MyDocuments')
$profiles = @(
    Join-Path $docs 'PowerShell\profile.ps1'
    Join-Path $docs 'WindowsPowerShell\profile.ps1'
)
$hook = ". `"$Dest\powershell\profile.ps1`""

foreach ($p in $profiles) {
    New-Item -ItemType Directory -Force -Path (Split-Path $p) | Out-Null
    if (-not (Test-Path $p) -or -not (Select-String -Path $p -SimpleMatch $hook -Quiet)) {
        Add-Content -Path $p -Value $hook
        Write-Host "Hooked $p" -ForegroundColor Green
    }
}

Write-Host "`nDone. Open a new terminal, then run 'setup-machine' to install your tools." -ForegroundColor Green
