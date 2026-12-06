# Installs the standard toolset on Windows with winget.
# Safe to re-run: anything already installed is skipped.
# Edit the list below to add or remove tools. Find IDs with: winget search <name>

$packages = @(
    'Git.Git'
    'GitHub.cli'
    'astral-sh.uv'                 # Python is installed through uv (below)
    'Rustlang.Rustup'
    'Docker.DockerDesktop'         # needs WSL2; the installer will prompt / reboot
    'Microsoft.VisualStudioCode'
    'Microsoft.PowerShell'         # PowerShell 7
    'Microsoft.WindowsTerminal'
)

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Error 'winget not found. Install "App Installer" from the Microsoft Store, then re-run.'
    return
}

foreach ($id in $packages) {
    winget list --id $id --exact --accept-source-agreements *> $null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[skip] $id already installed" -ForegroundColor DarkGray
        continue
    }
    Write-Host "[install] $id" -ForegroundColor Cyan
    winget install --id $id --exact --silent --accept-package-agreements --accept-source-agreements
}

# Rust on Windows needs the MSVC C++ build tools to link anything.
winget list --id Microsoft.VisualStudio.2022.BuildTools --exact *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host '[install] MSVC Build Tools (for Rust) - this one is large and slow' -ForegroundColor Cyan
    winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --silent `
        --accept-package-agreements --accept-source-agreements `
        --override '--wait --quiet --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended'
}

# Make tools installed above visible in this session without restarting the shell
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
            [Environment]::GetEnvironmentVariable('Path', 'User')

if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Host '[python] installing latest Python via uv' -ForegroundColor Cyan
    uv python install
}

if (Get-Command rustup -ErrorAction SilentlyContinue) {
    rustup default stable
}

Write-Host "`nDone. Open a new terminal so PATH changes apply everywhere." -ForegroundColor Green
Write-Host 'If Docker Desktop was just installed, a reboot may be needed for WSL2.'
