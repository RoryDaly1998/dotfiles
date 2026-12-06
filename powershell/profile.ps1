# Shared PowerShell profile. Your real $PROFILE just dot-sources this file,
# so `git pull` in the dotfiles repo updates every machine.

$global:DotfilesRoot = Split-Path -Parent $PSScriptRoot

# ---------------------------------------------------------------------------
# Aliases
# Note: Set-Alias can only point a name at a command. Anything that needs
# arguments or more than one step has to be a function.
# ---------------------------------------------------------------------------
Set-Alias -Name g -Value git

function gst  { git status @args }
function glog { git log --oneline --graph --decorate -20 @args }
function ll   { Get-ChildItem -Force @args }
function up   { Set-Location .. }
function which([string]$Name) { (Get-Command $Name -ErrorAction SilentlyContinue).Source }
function reload { . $PROFILE }

# Paste your existing aliases/functions below this line.


# ---------------------------------------------------------------------------
# uvnew: `uv init` + copy the Python template into the new project
#   uvnew my-project              -> app layout (main.py)
#   uvnew my-lib -Kind lib        -> src/ layout library
#   uvnew my-cli -Kind package    -> src/ layout with a console script
#   uvnew my-project -Python 3.12 -> pin a Python version
# ---------------------------------------------------------------------------
function uvnew {
    param(
        [Parameter(Mandatory)][string]$Name,
        [ValidateSet('app', 'lib', 'package')][string]$Kind = 'app',
        [string]$Python
    )

    $template = Join-Path $global:DotfilesRoot 'templates/python'
    if (-not (Test-Path $template)) { Write-Error "Template not found: $template"; return }
    if (Test-Path $Name) { Write-Error "'$Name' already exists"; return }

    $initArgs = @('init', $Name, "--$Kind")
    if ($Python) { $initArgs += @('--python', $Python) }
    uv @initArgs
    if ($LASTEXITCODE -ne 0) { return }

    Set-Location $Name

    # -Force so dotfiles like .gitignore are included (they count as hidden on mac/linux)
    Get-ChildItem (Join-Path $template 'files') -Force |
        Copy-Item -Destination . -Recurse -Force

    Add-Content -Path pyproject.toml -Value (Get-Content (Join-Path $template 'pyproject.append.toml') -Raw)

    $devDeps = Get-Content (Join-Path $template 'dev-dependencies.txt') | Where-Object { $_.Trim() }
    if ($devDeps) { uv add --dev @devDeps }

    Write-Host "`nCreated $Name. Run tests with: uv run pytest" -ForegroundColor Green
}

# ---------------------------------------------------------------------------
# setup-machine: install the standard toolset on a fresh Windows machine
# ---------------------------------------------------------------------------
function setup-machine {
    & (Join-Path $global:DotfilesRoot 'setup/windows.ps1') @args
}

# Pull the latest dotfiles and reload this profile
function update-dotfiles {
    git -C $global:DotfilesRoot pull --ff-only
    . (Join-Path $global:DotfilesRoot 'powershell/profile.ps1')
}
