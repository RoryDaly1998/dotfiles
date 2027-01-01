function dot-view { code "$HOME\dotfiles" }


function dot-commit {
    param(
        [Parameter(Mandatory=$true, Position=0)]
        [string]$Message
    )

    Write-Host "-> Pulling latest changes..." -ForegroundColor Cyan
    git pull
    if ($LASTEXITCODE -ne 0) { Write-Host "Git pull failed. Aborting." -ForegroundColor Red; return }

    Write-Host "-> Staging all changes..." -ForegroundColor Cyan
    git add .

    Write-Host "-> Committing with message: '$Message'..." -ForegroundColor Cyan
    git commit -m "$Message"
    if ($LASTEXITCODE -ne 0) { Write-Host "Git commit failed or nothing to commit. Aborting." -ForegroundColor Red; return }

    Write-Host "-> Pushing to remote..." -ForegroundColor Cyan
    git push
}


function dot-help {
    Write-Host @"
dot-commit "message"   Pull, stage all, commit and push
dot-venv               Create and activate .venv, install requirements.txt if present
dot-new-python <name>  New uv project with the Python template, ruff, ty, pytest, pytest-mock and pytest-cov
dot-new-shell <name>   New shell project with git and the shared template files
dot-publish-repo       Create a GitHub repo named after this folder and push to it (private, or -public with an MIT licence)
dot-python-check       Run pytest with coverage, ty and ruff in the current project
dot-setup-claude       Install Claude Code agents, skills, hooks, scripts and settings
dot-setup-computer     Install dev apps and set up Claude Code and VS Code
dot-setup-vscode       Install VS Code extensions and replace VS Code settings
dot-upgrade-apps       Upgrade all installed apps, tools and VS Code extensions
dot-view               Open this dotfiles repo in VS Code
dot-help               Show this list
"@
}


function dot-new-python {
    param(
        [Parameter(Mandatory=$true, Position=0)]
        [string]$Name
    )

    $template = "$PSScriptRoot\templates\python"

    Write-Host "-> Running uv init $Name..." -ForegroundColor Cyan
    uv init $Name
    if ($LASTEXITCODE -ne 0) { return }

    Write-Host "-> Moving into $Name..." -ForegroundColor Cyan
    Set-Location -LiteralPath $Name -ErrorAction Stop

    Write-Host "-> Running git init..." -ForegroundColor Cyan
    git init

    Write-Host "-> Copying template files..." -ForegroundColor Cyan
    Get-ChildItem "$PSScriptRoot\templates\common\files" -Force | Copy-Item -Destination . -Recurse -Force
    Get-ChildItem "$template\files" -Force | Copy-Item -Destination . -Recurse -Force

    Write-Host "-> Adding tool config to pyproject.toml..." -ForegroundColor Cyan
    Get-Content "$template\pyproject.append.toml" -Raw | Add-Content pyproject.toml

    Write-Host "-> Installing dev dependencies..." -ForegroundColor Cyan
    uv add --dev ruff ty pytest pytest-mock pytest-cov
}


function dot-new-shell {
    param(
        [Parameter(Mandatory=$true, Position=0)]
        [string]$Name
    )

    Write-Host "-> Creating folder $Name..." -ForegroundColor Cyan
    New-Item -ItemType Directory $Name -ErrorAction Stop | Out-Null

    Write-Host "-> Moving into $Name..." -ForegroundColor Cyan
    Set-Location -LiteralPath $Name -ErrorAction Stop

    Write-Host "-> Running git init..." -ForegroundColor Cyan
    git init

    Write-Host "-> Copying template files..." -ForegroundColor Cyan
    Get-ChildItem "$PSScriptRoot\templates\common\files" -Force | Copy-Item -Destination . -Recurse -Force
}


function dot-publish-repo {
    param([switch]$Public)

    $name = Split-Path -Leaf (Get-Location)
    $visibility = if ($Public) { 'public' } else { 'private' }

    Write-Host "-> Running git init..." -ForegroundColor Cyan
    git init

    git rev-parse --verify --quiet HEAD | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "-> Making the initial commit..." -ForegroundColor Cyan
        git add .
        git commit -m "Initial commit."
        if ($LASTEXITCODE -ne 0) { Write-Host "Git commit failed. Aborting." -ForegroundColor Red; return }
    }

    if ($Public -and -not (Test-Path LICENSE)) {
        Write-Host "-> Adding the MIT licence..." -ForegroundColor Cyan
        $licence = (Get-Content "$PSScriptRoot\templates\public\LICENSE" -Raw -ErrorAction Stop) -replace '\[year\]', (Get-Date).Year
        Set-Content LICENSE $licence -NoNewline

        Write-Host "-> Committing the licence..." -ForegroundColor Cyan
        git add LICENSE
        # Quoted so PowerShell passes -- on to git instead of treating it as its own end-of-parameters marker.
        git commit -m "Add MIT licence" '--' LICENSE
        if ($LASTEXITCODE -ne 0) { Write-Host "Git commit failed. Aborting." -ForegroundColor Red; return }
    }

    Write-Host "-> Creating $visibility GitHub repo '$name' and pushing to it..." -ForegroundColor Cyan
    gh repo create $name --source=. "--$visibility" --push
}


function dot-python-check {
    Write-Host "-> Running pytest with coverage..." -ForegroundColor Cyan
    uv run pytest --cov

    Write-Host "-> Running ty check..." -ForegroundColor Cyan
    uv run ty check

    Write-Host "-> Running ruff check..." -ForegroundColor Cyan
    uv run ruff check

    Write-Host "-> Running ruff format check..." -ForegroundColor Cyan
    uv run ruff format --check
}


function dot-setup-claude {
    $claude = "$HOME\.claude"
    $settingsPath = "$claude\settings.json"

    foreach ($folder in 'agents', 'skills', 'hooks', 'scripts', 'review_history') {
        Write-Host "-> Copying Claude Code $folder..." -ForegroundColor Cyan
        New-Item -ItemType Directory -Force "$claude\$folder" | Out-Null
        Get-ChildItem "$PSScriptRoot\claude\$folder" -Force | Copy-Item -Destination "$claude\$folder" -Recurse -Force
        if (-not $?) { Write-Host "Copying Claude Code $folder failed. Aborting." -ForegroundColor Red; return }
    }

    # With the hook in the settings but no script to run, Claude Code blocks every file read and shell command.
    if (-not (Test-Path "$claude\hooks\block-env-files.py")) { Write-Host "The hook script block-env-files.py is missing, so the Claude Code settings were left unchanged. Aborting." -ForegroundColor Red; return }

    Write-Host "-> Merging Claude Code settings..." -ForegroundColor Cyan
    try {
        $repoSettings = [IO.File]::ReadAllText("$PSScriptRoot\claude\settings.json") | ConvertFrom-Json
        $settings = [pscustomobject]@{}
        if (Test-Path $settingsPath) { $settings = [IO.File]::ReadAllText($settingsPath) | ConvertFrom-Json }
        if ($settings -isnot [System.Management.Automation.PSCustomObject]) { throw 'not a JSON object' }

        foreach ($section in 'env', 'hooks', 'permissions') {
            if ($null -eq $settings.$section) { $settings | Add-Member $section ([pscustomobject]@{}) -Force }
            if ($settings.$section -isnot [System.Management.Automation.PSCustomObject]) { throw "$section is not a JSON object" }
        }
        foreach ($variable in $repoSettings.env.PSObject.Properties) {
            $settings.env | Add-Member $variable.Name $variable.Value -Force
        }
        foreach ($hookEvent in $repoSettings.hooks.PSObject.Properties) {
            $commands = @($hookEvent.Value.hooks.command | Where-Object { $_ })
            $keptEntries = @(foreach ($entry in $settings.hooks.($hookEvent.Name)) {
                    $entry.hooks = @($entry.hooks | Where-Object command -CNotIn $commands)
                    if ($entry.hooks) { $entry }
                })
            $settings.hooks | Add-Member $hookEvent.Name ($keptEntries + $hookEvent.Value) -Force
        }
        foreach ($list in $repoSettings.permissions.PSObject.Properties) {
            $rules = $settings.permissions.($list.Name)
            if ($null -eq $rules) { $rules = @() }
            if ($rules -isnot [array]) { throw "$($list.Name) is not a list" }
            $newRules = @($list.Value | Where-Object { $_ -cnotin $rules })
            $settings.permissions | Add-Member $list.Name ($rules + $newRules) -Force
        }
        $json = $settings | ConvertTo-Json -Depth 100
    } catch {
        Write-Host "Merging failed, so ~/.claude/settings.json was left unchanged. Check that it and the repo's claude/settings.json hold valid settings, then run dot-setup-claude again." -ForegroundColor Red
        return
    }
    [IO.File]::WriteAllText($settingsPath, $json)

    if (-not (Get-Command codegraph -ErrorAction SilentlyContinue)) { Write-Host "CodeGraph is not installed, so it was not set up in Claude Code. Install it, then run dot-setup-claude again." -ForegroundColor Red; return }

    # codegraph install reports the install straight away, unless telemetry is already off.
    Write-Host "-> Turning off CodeGraph telemetry..." -ForegroundColor Cyan
    codegraph telemetry off

    Write-Host "-> Setting up CodeGraph in Claude Code..." -ForegroundColor Cyan
    codegraph install --target claude --location global --yes
}


function dot-setup-computer {
    foreach ($app in Get-Content "$PSScriptRoot\apps\winget.txt") {
        $app = $app.Trim(" `t")
        if (-not $app) { continue }
        Write-Host "-> Installing $app..." -ForegroundColor Cyan
        winget install --id $app --exact --accept-package-agreements --accept-source-agreements
    }

    Write-Host "-> Installing MSVC C++ build tools (needed by Rust, large download)..." -ForegroundColor Cyan
    winget install --id Microsoft.VisualStudio.BuildTools --exact --accept-package-agreements --accept-source-agreements --override "--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"

    Write-Host "-> Installing Claude Code CLI..." -ForegroundColor Cyan
    irm https://claude.ai/install.ps1 | iex

    Write-Host "-> Installing uv..." -ForegroundColor Cyan
    irm https://astral.sh/uv/install.ps1 | iex

    Write-Host "-> Installing CodeGraph..." -ForegroundColor Cyan
    irm https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.ps1 | iex

    foreach ($dir in "$env:LOCALAPPDATA\Programs\draw.io", "$env:ProgramFiles\PostgreSQL\18\bin") {
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        if ($userPath -notlike "*$dir*") {
            Write-Host "-> Adding $dir to PATH..." -ForegroundColor Cyan
            [Environment]::SetEnvironmentVariable('Path', "$userPath;$dir", 'User')
        }
    }

    Write-Host "-> Reloading PATH so the new commands are found..." -ForegroundColor Cyan
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

    Write-Host "-> Installing the stable Rust toolchain..." -ForegroundColor Cyan
    rustup default stable

    Write-Host "-> Installing Python with uv..." -ForegroundColor Cyan
    uv python install --default

    Write-Host "-> Installing bats (bash test runner)..." -ForegroundColor Cyan
    npm install -g bats

    Write-Host "-> Installing the NuGet package provider for PowerShell 5.1 (needed by Install-Module)..." -ForegroundColor Cyan
    powershell -NoProfile -Command "Install-PackageProvider -Name NuGet -Scope CurrentUser -Force"

    foreach ($module in 'Pester', 'PSScriptAnalyzer') {
        Write-Host "-> Installing PowerShell module $module for PowerShell 5.1 and 7..." -ForegroundColor Cyan
        powershell -NoProfile -Command "Install-Module $module -Scope CurrentUser -Force -SkipPublisherCheck"
        pwsh -NoProfile -Command "Install-Module $module -Scope CurrentUser -Force -SkipPublisherCheck"
    }

    Write-Host "-> Loading this profile in PowerShell 7..." -ForegroundColor Cyan
    $pwshProfile = [Environment]::GetFolderPath('MyDocuments') + '\PowerShell\profile.ps1'
    $hook = '. "$HOME\dotfiles\profile.ps1"'
    New-Item -ItemType Directory -Force (Split-Path $pwshProfile) | Out-Null
    if (-not (Test-Path $pwshProfile) -or -not (Select-String -Path $pwshProfile -SimpleMatch $hook -Quiet)) {
        Add-Content $pwshProfile $hook
    }

    $terminalSettings = "$env:LOCALAPPDATA\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json"
    if (Test-Path $terminalSettings) {
        Write-Host "-> Making PowerShell 7 the default in Windows Terminal..." -ForegroundColor Cyan
        $settings = [IO.File]::ReadAllText($terminalSettings) -replace '"defaultProfile":\s*"[^"]*"', '"defaultProfile": "{574e775e-4f2a-5b96-ac1e-a2962a402336}"'
        [IO.File]::WriteAllText($terminalSettings, $settings)
    } else {
        Write-Host "-> Windows Terminal settings not found: open Windows Terminal once, then run dot-setup-computer again to make PowerShell 7 the default." -ForegroundColor Yellow
    }

    Write-Host "-> Making Ctrl+Alt+T open Windows Terminal..." -ForegroundColor Cyan
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs') + '\Windows Terminal.lnk')
    $shortcut.TargetPath = "$env:LOCALAPPDATA\Microsoft\WindowsApps\wt.exe"
    $shortcut.Hotkey = 'Ctrl+Alt+T'
    $shortcut.Save()

    dot-setup-claude
    dot-setup-vscode

    Write-Host "-> Making main the default branch name for new git repos..." -ForegroundColor Cyan
    git config --global init.defaultBranch main
}


function dot-setup-vscode {
    foreach ($extension in Get-Content "$PSScriptRoot\vscode\extensions.txt") {
        $extension = $extension.Trim(" `t")
        if (-not $extension) { continue }
        Write-Host "-> Installing VS Code extension $extension..." -ForegroundColor Cyan
        code --install-extension $extension
    }

    Write-Host "-> Copying VS Code settings..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force "$env:APPDATA\Code\User" | Out-Null
    Copy-Item "$PSScriptRoot\vscode\settings.json" "$env:APPDATA\Code\User\settings.json" -Force
}


function dot-upgrade-apps {
    Write-Host "-> Upgrading all winget apps..." -ForegroundColor Cyan
    winget upgrade --all --accept-package-agreements --accept-source-agreements

    Write-Host "-> Upgrading global npm packages..." -ForegroundColor Cyan
    npm update -g

    Write-Host "-> Upgrading PowerShell modules for PowerShell 5.1 and 7..." -ForegroundColor Cyan
    powershell -NoProfile -Command "Update-Module Pester, PSScriptAnalyzer"
    pwsh -NoProfile -Command "Update-Module Pester, PSScriptAnalyzer"

    Write-Host "-> Upgrading Claude Code..." -ForegroundColor Cyan
    claude update

    Write-Host "-> Upgrading uv..." -ForegroundColor Cyan
    uv self update

    Write-Host "-> Upgrading CodeGraph..." -ForegroundColor Cyan
    codegraph upgrade

    Write-Host "-> Upgrading Rust..." -ForegroundColor Cyan
    rustup update

    Write-Host "-> Upgrading Python installed by uv..." -ForegroundColor Cyan
    uv python upgrade

    Write-Host "-> Upgrading VS Code extensions..." -ForegroundColor Cyan
    code --update-extensions
}


function dot-venv {
    Write-Host "-> Creating virtual environment (.venv)..." -ForegroundColor Cyan
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Write-Host "Failed to create virtual environment." -ForegroundColor Red; return }

    Write-Host "-> Upgrading pip..." -ForegroundColor Cyan
    .venv\Scripts\python.exe -m pip install --upgrade pip --quiet

    if (Test-Path requirements.txt) {
        Write-Host "-> Installing dependencies from requirements.txt..." -ForegroundColor Cyan
        .venv\Scripts\python.exe -m pip install -r requirements.txt
    } else {
        Write-Host "-> No requirements.txt found. Skipping package installation." -ForegroundColor Yellow
    }

    Write-Host "-> Activating virtual environment..." -ForegroundColor Cyan
    . .venv\Scripts\Activate.ps1
}
