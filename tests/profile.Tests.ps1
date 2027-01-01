BeforeAll {
    function code { }
    function gh { }
    function git { }
    function uv { }
    function winget { }
    function npm { }
    function powershell { }
    function pwsh { }
    function claude { }
    function codegraph { }
    function rustup { }
    function python { }
    function .venv\Scripts\python.exe { }

    $repo = (Resolve-Path "$PSScriptRoot/..").Path
    $profilePath = "$repo\profile.ps1"
    . $profilePath

    function Get-UncopiedFile {
        param($Template, $Destination)
        Get-ChildItem $Template -Recurse -File -Force | Where-Object {
            $copy = Join-Path $Destination $_.FullName.Substring($Template.Length)
            -not (Test-Path -LiteralPath $copy) -or (Get-FileHash -LiteralPath $copy).Hash -ne (Get-FileHash -LiteralPath $_.FullName).Hash
        }
    }

    function Copy-Profile {
        $copy = (New-Item -ItemType Directory (Join-Path $TestDrive ([guid]::NewGuid()))).FullName
        Copy-Item $profilePath, "$repo\templates", "$repo\vscode", "$repo\apps", "$repo\claude" $copy -Recurse
        $copy
    }
}

Describe 'dot-view' {
    BeforeEach {
        Mock code { }
    }

    It 'opens the dotfiles repo in VS Code' {
        dot-view
        Should -Invoke code -Times 1 -Exactly -ParameterFilter { "$args" -ceq "$HOME\dotfiles" }
    }
}

Describe 'dot-commit' {
    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 0 }
    }

    It 'refuses to run without a message' {
        $shell = [powershell]::Create().AddScript('param($path) . $path; function git { }; dot-commit').AddArgument($profilePath)
        $shell.Invoke() | Out-Null
        $shell.Streams.Error[0].FullyQualifiedErrorId | Should -Be 'MissingMandatoryParameter,dot-commit'
    }

    It 'runs no git command without a message' {
        $shell = [powershell]::Create().AddScript('param($path, $log) . $path; function git { $log.Add("git $args") }; dot-commit').AddArgument($profilePath).AddArgument($log)
        $shell.Invoke() | Out-Null
        $log.Count | Should -Be 0
    }

    It 'refuses to run with an empty message' {
        { dot-commit '' } | Should -Throw -ErrorId 'ParameterArgumentValidationErrorEmptyStringNotAllowed,dot-commit'
    }

    It 'runs no git command with an empty message' {
        try { dot-commit '' } catch { Write-Verbose "dot-commit refused the empty message: $_" }
        Should -Invoke git -Times 0 -Exactly
    }

    It 'runs git pull first' {
        dot-commit 'message' 6>$null
        $log[0] | Should -BeExactly 'git pull'
    }

    It 'prints Git pull failed. Aborting. when git pull fails' {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'pull' }
        $output = dot-commit 'message' 6>&1 | ForEach-Object { "$_" }
        $output[1] | Should -BeExactly 'Git pull failed. Aborting.'
    }

    It 'does not run git <Step> when git pull fails' -ForEach @(
        @{ Step = 'add' }
        @{ Step = 'commit' }
        @{ Step = 'push' }
    ) {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'pull' }
        dot-commit 'message' 6>$null
        Should -Invoke git -Times 0 -Exactly -ParameterFilter { $args[0] -eq $Step }
    }

    It 'runs git add . after the pull' {
        dot-commit 'message' 6>$null
        ($log[0..1] -join '|') | Should -BeExactly 'git pull|git add .'
    }

    It 'runs git commit -m with the message after staging' {
        dot-commit 'message' 6>$null
        ($log[1..2] -join '|') | Should -BeExactly 'git add .|git commit -m message'
    }

    It 'passes a message containing spaces and quotes to git commit unchanged' {
        $message = "fix the `"quoted`"  bug's   spacing"
        dot-commit $message 6>$null
        Should -Invoke git -Times 1 -Exactly -ParameterFilter { $args[0] -ceq 'commit' -and $args[1] -ceq '-m' -and $args[2] -ceq $message }
    }

    It 'prints Git commit failed or nothing to commit. Aborting. when git commit fails' {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        $output = dot-commit 'message' 6>&1 | ForEach-Object { "$_" }
        $output[3] | Should -BeExactly 'Git commit failed or nothing to commit. Aborting.'
    }

    It 'does not push when git commit fails' {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        dot-commit 'message' 6>$null
        Should -Invoke git -Times 0 -Exactly -ParameterFilter { $args[0] -eq 'push' }
    }

    It 'runs git push after the commit' {
        dot-commit 'message' 6>$null
        ($log[2..3] -join '|') | Should -BeExactly 'git commit -m message|git push'
    }

    It 'prints the four step messages in order, with the message in the commit step' {
        $output = dot-commit 'my change' 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ("-> Pulling latest changes...", "-> Staging all changes...", "-> Committing with message: 'my change'...", "-> Pushing to remote..." -join "`n")
    }
}

Describe 'dot-help' {
    BeforeAll {
        function Get-ProfileCommand {
            [System.Management.Automation.Language.Parser]::ParseFile($profilePath, [ref]$null, [ref]$null).FindAll({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false).Name
        }

        function Get-HelpText {
            (dot-help 6>&1 | ForEach-Object { "$_" }) -join "`n"
        }

        function Get-ListedCommand {
            (Get-HelpText) -split "`n" | ForEach-Object { ($_ -split ' ')[0] }
        }
    }

    It 'prints the expected list' {
        Get-HelpText | Should -BeExactly @'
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
'@
    }

    It 'prints the same text as profile.sh' {
        Get-HelpText | Should -BeExactly ([regex]::Match((Get-Content "$repo\profile.sh" -Raw), '(?s)<<''LIST''\n(.*?)\nLIST\n').Groups[1].Value)
    }

    It 'lists every command defined in the profile' {
        $listed = Get-ListedCommand
        Get-ProfileCommand | Where-Object { $_ -notin $listed } | Should -BeNullOrEmpty
    }

    It 'lists only commands that are defined in the profile' {
        $defined = Get-ProfileCommand
        Get-ListedCommand | Where-Object { $_ -notin $defined } | Should -BeNullOrEmpty
    }
}

Describe 'dot-new-python' {
    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        $work = (New-Item -ItemType Directory -Force (Join-Path (Join-Path $TestDrive ([guid]::NewGuid())) 'work')).FullName
        Push-Location $work
        Mock uv {
            $log.Add("uv $args")
            if ($args[0] -eq 'init') {
                New-Item -ItemType Directory $args[1] | Out-Null
                Set-Content (Join-Path $args[1] 'pyproject.toml') "[project]`nname = `"demo`""
            }
            $global:LASTEXITCODE = 0
        }
        Mock git { $log.Add("$((Get-Location).Path): git $args"); $global:LASTEXITCODE = 0 }
    }

    AfterEach {
        Pop-Location
    }

    It 'refuses to run without a name' {
        $shell = [powershell]::Create().AddScript('param($path) . $path; function uv { }; dot-new-python').AddArgument($profilePath)
        $shell.Invoke() | Out-Null
        $shell.Streams.Error[0].FullyQualifiedErrorId | Should -Be 'MissingMandatoryParameter,dot-new-python'
    }

    It 'runs no command without a name' {
        $shell = [powershell]::Create().AddScript('param($path, $log) . $path; function uv { $log.Add("uv $args") }; function git { $log.Add("git $args") }; dot-new-python').AddArgument($profilePath).AddArgument($log)
        $shell.Invoke() | Out-Null
        $log.Count | Should -Be 0
    }

    It 'runs uv init with the name' {
        dot-new-python demo 6>$null
        $log[0] | Should -BeExactly 'uv init demo'
    }

    It 'does not move into the folder when uv init fails' {
        Mock uv { New-Item -ItemType Directory $args[1] | Out-Null; $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'init' }
        dot-new-python demo 6>$null
        (Get-Location).Path | Should -Be $work
    }

    It 'does not run git init when uv init fails' {
        Mock uv { New-Item -ItemType Directory $args[1] | Out-Null; $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'init' }
        dot-new-python demo 6>$null
        Should -Invoke git -Times 0 -Exactly
    }

    It 'does not copy anything when uv init fails' {
        Mock uv { New-Item -ItemType Directory $args[1] | Out-Null; $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'init' }
        dot-new-python demo 6>$null
        Get-ChildItem $work -Recurse -File -Force | Should -BeNullOrEmpty
    }

    It 'does not install anything when uv init fails' {
        Mock uv { New-Item -ItemType Directory $args[1] | Out-Null; $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'init' }
        dot-new-python demo 6>$null
        Should -Invoke uv -Times 0 -Exactly -ParameterFilter { $args[0] -eq 'add' }
    }

    It 'moves into the new folder' {
        dot-new-python demo 6>$null
        (Get-Location).Path | Should -Be "$work\demo"
    }

    It "stops with an error when it can't move into the new folder" {
        Mock uv { $global:LASTEXITCODE = 0 } -ParameterFilter { $args[0] -eq 'init' }
        { dot-new-python demo 6>$null } | Should -Throw -ErrorId 'PathNotFound,Microsoft.PowerShell.Commands.SetLocationCommand'
    }

    It "does not run git init when it can't move into the new folder" {
        Mock uv { $global:LASTEXITCODE = 0 } -ParameterFilter { $args[0] -eq 'init' }
        try { dot-new-python demo 6>$null } catch { Write-Verbose "dot-new-python stopped: $_" }
        Should -Invoke git -Times 0 -Exactly
    }

    It "does not copy anything when it can't move into the new folder" {
        Mock uv { $global:LASTEXITCODE = 0 } -ParameterFilter { $args[0] -eq 'init' }
        try { dot-new-python demo 6>$null } catch { Write-Verbose "dot-new-python stopped: $_" }
        Get-ChildItem $work -Force | Should -BeNullOrEmpty
    }

    It 'runs git init inside the new folder' {
        dot-new-python demo 6>$null
        $log[1] | Should -BeExactly "$work\demo: git init"
    }

    It 'copies every file in templates\common\files, including hidden files' {
        dot-new-python demo 6>$null
        Get-UncopiedFile "$repo\templates\common\files" "$work\demo" | Should -BeNullOrEmpty
    }

    It 'copies nested folders from templates\common\files' {
        $copy = Copy-Profile
        New-Item -ItemType File -Force "$copy\templates\common\files\some\folder\marker.txt" | Out-Null
        . "$copy\profile.ps1"
        dot-new-python demo 6>$null
        "$work\demo\some\folder\marker.txt" | Should -Exist
    }

    It 'copies a file with the Hidden attribute from templates\common\files' {
        $copy = Copy-Profile
        (New-Item -ItemType File "$copy\templates\common\files\marker.txt").Attributes = 'Hidden'
        . "$copy\profile.ps1"
        dot-new-python demo 6>$null
        "$work\demo\marker.txt" | Should -Exist
    }

    It 'reads the templates from the folder profile.ps1 was loaded from' {
        $copy = Copy-Profile
        Set-Content "$copy\templates\common\files\marker.txt" 'marker'
        . "$copy\profile.ps1"
        dot-new-python demo 6>$null
        "$work\demo\marker.txt" | Should -Exist
    }

    It 'finds the templates when run from any folder' {
        Set-Location (New-Item -ItemType Directory "$work\some\other\folder").FullName
        dot-new-python demo 6>$null
        "$work\some\other\folder\demo\.gitignore" | Should -Exist
    }

    It 'copies every file in templates\python\files, including hidden files and nested folders' {
        dot-new-python demo 6>$null
        Get-UncopiedFile "$repo\templates\python\files" "$work\demo" | Should -BeNullOrEmpty
    }

    It 'copies a file with the Hidden attribute from templates\python\files' {
        $copy = Copy-Profile
        (New-Item -ItemType File "$copy\templates\python\files\marker.txt").Attributes = 'Hidden'
        . "$copy\profile.ps1"
        dot-new-python demo 6>$null
        "$work\demo\marker.txt" | Should -Exist
    }

    It 'lets a python template file replace a common template file with the same name' {
        $copy = Copy-Profile
        Set-Content "$copy\templates\python\files\.gitignore" 'python version'
        . "$copy\profile.ps1"
        dot-new-python demo 6>$null
        (Get-Content "$work\demo\.gitignore" -Raw).Trim() | Should -BeExactly 'python version'
    }

    It 'appends templates\python\pyproject.append.toml to the end of pyproject.toml' {
        dot-new-python demo 6>$null
        $append = Get-Content "$repo\templates\python\pyproject.append.toml" -Raw
        (Get-Content "$work\demo\pyproject.toml" -Raw).TrimEnd().EndsWith($append.TrimEnd()) | Should -BeTrue
    }

    It 'keeps the existing content of pyproject.toml when appending' {
        dot-new-python demo 6>$null
        (Get-Content "$work\demo\pyproject.toml" -Raw).StartsWith("[project]`nname = `"demo`"") | Should -BeTrue
    }

    It 'runs uv add --dev ruff ty pytest pytest-mock pytest-cov inside the new folder' {
        Mock uv { $log.Add("$((Get-Location).Path): uv $args"); $global:LASTEXITCODE = 0 } -ParameterFilter { $args[0] -eq 'add' }
        dot-new-python demo 6>$null
        $log[-1] | Should -BeExactly "$work\demo: uv add --dev ruff ty pytest pytest-mock pytest-cov"
    }

    It 'handles a name containing spaces' {
        dot-new-python 'my project' 6>$null
        "$work\my project\.gitignore" | Should -Exist
    }

    It 'prints the step messages in order' {
        $output = dot-new-python demo 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Running uv init demo...', '-> Moving into demo...', '-> Running git init...', '-> Copying template files...', '-> Adding tool config to pyproject.toml...', '-> Installing dev dependencies...' -join "`n")
    }
}

Describe 'dot-new-shell' {
    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        $work = (New-Item -ItemType Directory -Force (Join-Path (Join-Path $TestDrive ([guid]::NewGuid())) 'work')).FullName
        Push-Location $work
        Mock git { $log.Add("$((Get-Location).Path): git $args"); $global:LASTEXITCODE = 0 }
    }

    AfterEach {
        Pop-Location
    }

    It 'refuses to run without a name' {
        $shell = [powershell]::Create().AddScript('param($path) . $path; function git { }; dot-new-shell').AddArgument($profilePath)
        $shell.Invoke() | Out-Null
        $shell.Streams.Error[0].FullyQualifiedErrorId | Should -Be 'MissingMandatoryParameter,dot-new-shell'
    }

    It 'creates nothing without a name' {
        $shell = [powershell]::Create().AddScript('param($path, $folder) Set-Location $folder; . $path; function git { }; dot-new-shell').AddArgument($profilePath).AddArgument($work)
        $shell.Invoke() | Out-Null
        Get-ChildItem $work -Force | Should -BeNullOrEmpty
    }

    It 'creates the folder' {
        dot-new-shell demo 6>$null
        "$work\demo" | Should -Exist
    }

    It 'stops with an error when the folder already exists' {
        New-Item -ItemType Directory demo | Out-Null
        { dot-new-shell demo 6>$null } | Should -Throw -ErrorId 'DirectoryExist,Microsoft.PowerShell.Commands.NewItemCommand'
    }

    It 'does not run git init when the folder already exists' {
        New-Item -ItemType Directory demo | Out-Null
        try { dot-new-shell demo 6>$null } catch { Write-Verbose "dot-new-shell stopped: $_" }
        Should -Invoke git -Times 0 -Exactly
    }

    It 'does not copy anything when the folder already exists' {
        New-Item -ItemType Directory demo | Out-Null
        try { dot-new-shell demo 6>$null } catch { Write-Verbose "dot-new-shell stopped: $_" }
        Get-ChildItem $work -Recurse -File -Force | Should -BeNullOrEmpty
    }

    It 'moves into the new folder' {
        dot-new-shell demo 6>$null
        (Get-Location).Path | Should -Be "$work\demo"
    }

    It "stops with an error when it can't move into the new folder" {
        Mock New-Item { }
        { dot-new-shell demo 6>$null } | Should -Throw -ErrorId 'PathNotFound,Microsoft.PowerShell.Commands.SetLocationCommand'
    }

    It "does not run git init when it can't move into the new folder" {
        Mock New-Item { }
        try { dot-new-shell demo 6>$null } catch { Write-Verbose "dot-new-shell stopped: $_" }
        Should -Invoke git -Times 0 -Exactly
    }

    It "does not copy anything when it can't move into the new folder" {
        Mock New-Item { }
        try { dot-new-shell demo 6>$null } catch { Write-Verbose "dot-new-shell stopped: $_" }
        Get-ChildItem $work -Force | Should -BeNullOrEmpty
    }

    It 'runs git init inside the new folder' {
        dot-new-shell demo 6>$null
        $log[0] | Should -BeExactly "$work\demo: git init"
    }

    It 'copies every file in templates\common\files, including hidden files' {
        dot-new-shell demo 6>$null
        Get-UncopiedFile "$repo\templates\common\files" "$work\demo" | Should -BeNullOrEmpty
    }

    It 'copies nested folders from templates\common\files' {
        $copy = Copy-Profile
        New-Item -ItemType File -Force "$copy\templates\common\files\some\folder\marker.txt" | Out-Null
        . "$copy\profile.ps1"
        dot-new-shell demo 6>$null
        "$work\demo\some\folder\marker.txt" | Should -Exist
    }

    It 'copies a file with the Hidden attribute from templates\common\files' {
        $copy = Copy-Profile
        (New-Item -ItemType File "$copy\templates\common\files\marker.txt").Attributes = 'Hidden'
        . "$copy\profile.ps1"
        dot-new-shell demo 6>$null
        "$work\demo\marker.txt" | Should -Exist
    }

    It 'reads the templates from the folder profile.ps1 was loaded from' {
        $copy = Copy-Profile
        Set-Content "$copy\templates\common\files\marker.txt" 'marker'
        . "$copy\profile.ps1"
        dot-new-shell demo 6>$null
        "$work\demo\marker.txt" | Should -Exist
    }

    It 'finds the templates when run from any folder' {
        Set-Location (New-Item -ItemType Directory "$work\some\other\folder").FullName
        dot-new-shell demo 6>$null
        "$work\some\other\folder\demo\.gitignore" | Should -Exist
    }

    It 'handles a name containing spaces' {
        dot-new-shell 'my project' 6>$null
        "$work\my project\.gitignore" | Should -Exist
    }

    It 'handles a name containing square brackets' {
        dot-new-shell '[demo]' 6>$null
        Test-Path -LiteralPath "$work\[demo]\.gitignore" | Should -BeTrue
    }

    It 'prints the step messages in order' {
        $output = dot-new-shell demo 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Creating folder demo...', '-> Moving into demo...', '-> Running git init...', '-> Copying template files...' -join "`n")
    }
}

Describe 'dot-publish-repo' {
    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        $work = (New-Item -ItemType Directory -Force (Join-Path (Join-Path $TestDrive ([guid]::NewGuid())) 'work')).FullName
        Push-Location $work
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 0 }
        Mock gh { $log.Add("gh $args") }
    }

    AfterEach {
        Pop-Location
    }

    It 'names the repo after the current folder' {
        dot-publish-repo 6>$null
        Should -Invoke gh -Times 1 -Exactly -ParameterFilter { $args[2] -ceq 'work' }
    }

    It 'passes a folder name containing spaces as one argument' {
        Set-Location (New-Item -ItemType Directory 'my repo').FullName
        dot-publish-repo 6>$null
        Should -Invoke gh -Times 1 -Exactly -ParameterFilter { $args[2] -ceq 'my repo' }
    }

    It 'keeps the letter case of the folder name' {
        Set-Location (New-Item -ItemType Directory 'MyRepo').FullName
        dot-publish-repo 6>$null
        Should -Invoke gh -Times 1 -Exactly -ParameterFilter { $args[2] -ceq 'MyRepo' }
    }

    It 'creates a private repo by default' {
        dot-publish-repo 6>$null
        Should -Invoke gh -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'repo create work --source=. --private --push' }
    }

    It 'creates a private repo when given <Argument>' -ForEach @(
        @{ Argument = 'other' }
        @{ Argument = '-private' }
    ) {
        $arguments = @($Argument)
        dot-publish-repo @arguments 6>$null
        Should -Invoke gh -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'repo create work --source=. --private --push' }
    }

    It 'runs git init first, in the current folder' {
        Mock git { $log.Add("$((Get-Location).Path): git $args"); $global:LASTEXITCODE = 0 }
        dot-publish-repo 6>$null
        $log[0] | Should -BeExactly "${work}: git init"
    }

    It 'checks for an existing commit with git rev-parse --verify --quiet HEAD after git init' {
        dot-publish-repo 6>$null
        ($log[0..1] -join '|') | Should -BeExactly 'git init|git rev-parse --verify --quiet HEAD'
    }

    It 'does not print the commit hash when the repo already has commits' {
        Mock git { $global:LASTEXITCODE = 0; 'abc123' } -ParameterFilter { $args[0] -eq 'rev-parse' }
        dot-publish-repo 6>&1 | ForEach-Object { "$_" } | Should -Not -Contain 'abc123'
    }

    It 'does not make an initial commit when the repo already has commits' {
        dot-publish-repo 6>$null
        Should -Invoke git -Times 0 -Exactly -ParameterFilter { $args[0] -in 'add', 'commit' }
    }

    It 'runs git add . then git commit -m "Initial commit." when the repo has no commits' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        dot-publish-repo 6>$null
        ($log[2..3] -join '|') | Should -BeExactly 'git add .|git commit -m Initial commit.'
    }

    It 'passes Initial commit. to git commit as one argument' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        dot-publish-repo 6>$null
        Should -Invoke git -Times 1 -Exactly -ParameterFilter { $args[0] -ceq 'commit' -and $args[1] -ceq '-m' -and $args[2] -ceq 'Initial commit.' }
    }

    It 'prints Git commit failed. Aborting. when the initial commit fails' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        $output = dot-publish-repo 6>&1 | ForEach-Object { "$_" }
        $output[2] | Should -BeExactly 'Git commit failed. Aborting.'
    }

    It 'does not add a LICENSE when the initial commit fails' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        dot-publish-repo -public 6>$null
        "$work\LICENSE" | Should -Not -Exist
    }

    It 'does not create the repo when the initial commit fails' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        dot-publish-repo 6>$null
        Should -Invoke gh -Times 0 -Exactly
    }

    It 'makes the initial commit before adding the licence when public, there is no LICENSE and the repo has no commits' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        dot-publish-repo -public 6>$null
        ($log[3..4] -join '|') | Should -BeExactly 'git commit -m Initial commit.|git add LICENSE'
    }

    It 'does not add a LICENSE when private' {
        dot-publish-repo 6>$null
        "$work\LICENSE" | Should -Not -Exist
    }

    It 'copies the licence template from the folder profile.ps1 was loaded from when public and there is no LICENSE' {
        $copy = Copy-Profile
        Set-Content "$copy\templates\public\LICENSE" 'marker'
        . "$copy\profile.ps1"
        dot-publish-repo -public 6>$null
        Get-Content "$work\LICENSE" -Raw | Should -BeExactly (Get-Content "$copy\templates\public\LICENSE" -Raw)
    }

    It 'replaces [year] with the current year and keeps the rest of the template unchanged' {
        $copy = Copy-Profile
        [IO.File]::WriteAllText("$copy\templates\public\LICENSE", "MIT License`n`nCopyright (c) [year] Someone`n`nLast line`n")
        . "$copy\profile.ps1"
        Mock Get-Date { [datetime]'2031-05-01' }
        dot-publish-repo -public 6>$null
        [IO.File]::ReadAllText("$work\LICENSE") | Should -BeExactly "MIT License`n`nCopyright (c) 2031 Someone`n`nLast line`n"
    }

    It 'leaves no [year] placeholder in the copied licence' {
        dot-publish-repo -public 6>$null
        Get-Content "$work\LICENSE" -Raw | Should -Not -Match '\[year\]'
    }

    It "copies the repo's own MIT licence apart from the copyright line" {
        dot-publish-repo -public 6>$null
        (Get-Content "$work\LICENSE" | Where-Object { $_ -notlike 'Copyright*' }) -join "`n" | Should -BeExactly ((Get-Content "$repo\LICENSE" | Where-Object { $_ -notlike 'Copyright*' }) -join "`n")
    }

    It "stops with an error when the licence template can't be read" {
        $copy = Copy-Profile
        Remove-Item "$copy\templates\public\LICENSE"
        . "$copy\profile.ps1"
        { dot-publish-repo -public 6>$null } | Should -Throw -ErrorId 'PathNotFound,Microsoft.PowerShell.Commands.GetContentCommand'
    }

    It "does not create a LICENSE when the licence template can't be read" {
        $copy = Copy-Profile
        Remove-Item "$copy\templates\public\LICENSE"
        . "$copy\profile.ps1"
        try { dot-publish-repo -public 6>$null } catch { Write-Verbose "dot-publish-repo stopped: $_" }
        "$work\LICENSE" | Should -Not -Exist
    }

    It "does not stage, commit or create the repo when the licence template can't be read" {
        $copy = Copy-Profile
        Remove-Item "$copy\templates\public\LICENSE"
        . "$copy\profile.ps1"
        try { dot-publish-repo -public 6>$null } catch { Write-Verbose "dot-publish-repo stopped: $_" }
        ($log -join '|') | Should -BeExactly 'git init|git rev-parse --verify --quiet HEAD'
    }

    It 'runs git add LICENSE after the commit check when public and there is no LICENSE' {
        dot-publish-repo -public 6>$null
        ($log[1..2] -join '|') | Should -BeExactly 'git rev-parse --verify --quiet HEAD|git add LICENSE'
    }

    It 'runs git commit -m "Add MIT licence" -- LICENSE after staging' {
        dot-publish-repo -public 6>$null
        ($log[2..3] -join '|') | Should -BeExactly 'git add LICENSE|git commit -m Add MIT licence -- LICENSE'
    }

    It 'passes Add MIT licence to git commit as one argument' {
        dot-publish-repo -public 6>$null
        Should -Invoke git -Times 1 -Exactly -ParameterFilter { $args[0] -ceq 'commit' -and $args[1] -ceq '-m' -and $args[2] -ceq 'Add MIT licence' }
    }

    It 'prints Git commit failed. Aborting. when git commit fails' {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        $output = dot-publish-repo -public 6>&1 | ForEach-Object { "$_" }
        $output[3] | Should -BeExactly 'Git commit failed. Aborting.'
    }

    It 'does not create the repo when git commit fails' {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'commit' }
        dot-publish-repo -public 6>$null
        Should -Invoke gh -Times 0 -Exactly
    }

    It 'creates a public repo with -public after committing the licence' {
        dot-publish-repo -public 6>$null
        ($log[3..4] -join '|') | Should -BeExactly 'git commit -m Add MIT licence -- LICENSE|gh repo create work --source=. --public --push'
    }

    It 'creates a public repo with -public in any letter case, such as -<Spelling>' -ForEach @(
        @{ Spelling = 'Public' }
        @{ Spelling = 'PUBLIC' }
        @{ Spelling = 'pUbLiC' }
    ) {
        $switch = @{ $Spelling = $true }
        dot-publish-repo @switch 6>$null
        Should -Invoke gh -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'repo create work --source=. --public --push' }
    }

    It 'leaves an existing LICENSE unchanged when public' {
        Set-Content LICENSE 'my own licence'
        dot-publish-repo -public 6>$null
        Get-Content "$work\LICENSE" | Should -BeExactly 'my own licence'
    }

    It 'only runs git init, the commit check and gh repo create when public and a LICENSE already exists' {
        Set-Content LICENSE 'my own licence'
        dot-publish-repo -public 6>$null
        ($log -join '|') | Should -BeExactly 'git init|git rev-parse --verify --quiet HEAD|gh repo create work --source=. --public --push'
    }

    It 'prints the git init and private messages by default' {
        $output = dot-publish-repo 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Running git init...', "-> Creating private GitHub repo 'work' and pushing to it..." -join "`n")
    }

    It 'prints the git init, initial commit and private messages in order when the repo has no commits' {
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'rev-parse' }
        $output = dot-publish-repo 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Running git init...', '-> Making the initial commit...', "-> Creating private GitHub repo 'work' and pushing to it..." -join "`n")
    }

    It 'prints the git init, licence, commit and public messages in order when public and there is no LICENSE' {
        $output = dot-publish-repo -public 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Running git init...', '-> Adding the MIT licence...', '-> Committing the licence...', "-> Creating public GitHub repo 'work' and pushing to it..." -join "`n")
    }

    It 'prints the git init and public messages when a LICENSE already exists' {
        Set-Content LICENSE 'my own licence'
        $output = dot-publish-repo -public 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Running git init...', "-> Creating public GitHub repo 'work' and pushing to it..." -join "`n")
    }
}

Describe 'dot-python-check' {
    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        Mock uv { $log.Add("uv $args"); $global:LASTEXITCODE = 0 }
    }

    It 'runs uv run pytest --cov first' {
        dot-python-check 6>$null
        $log[0] | Should -BeExactly 'uv run pytest --cov'
    }

    It 'runs uv run ty check second' {
        dot-python-check 6>$null
        $log[1] | Should -BeExactly 'uv run ty check'
    }

    It 'runs uv run ruff check third' {
        dot-python-check 6>$null
        $log[2] | Should -BeExactly 'uv run ruff check'
    }

    It 'runs uv run ruff format --check fourth' {
        dot-python-check 6>$null
        $log[3] | Should -BeExactly 'uv run ruff format --check'
    }

    It 'still runs the later checks when <Check> fails' -ForEach @(
        @{ Check = 'pytest --cov' }
        @{ Check = 'ty check' }
        @{ Check = 'ruff check' }
    ) {
        Mock uv { $log.Add("uv $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { "$args" -eq "run $Check" }
        dot-python-check 6>$null
        ($log -join '|') | Should -BeExactly 'uv run pytest --cov|uv run ty check|uv run ruff check|uv run ruff format --check'
    }

    It 'prints the four step messages in order' {
        $output = dot-python-check 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Running pytest with coverage...', '-> Running ty check...', '-> Running ruff check...', '-> Running ruff format check...' -join "`n")
    }
}

Describe 'dot-setup-claude' {
    BeforeAll {
        $script:realHome = $HOME
        $script:mergeFailed = 'Merging failed, so ~/.claude/settings.json was left unchanged. Check that it and the repo''s claude/settings.json hold valid settings, then run dot-setup-claude again.'

        function Set-ExistingSetting {
            param($Json)
            New-Item -ItemType Directory -Force "$HOME\.claude" | Out-Null
            [IO.File]::WriteAllText("$HOME\.claude\settings.json", $Json)
        }

        function Get-MergedSetting {
            param($Section)
            $settings = [IO.File]::ReadAllText("$HOME\.claude\settings.json") | ConvertFrom-Json
            if ($Section) { $settings = $settings.$Section }
            $settings | ConvertTo-Json -Depth 100 -Compress
        }

        function Get-ClaudeFile {
            (Get-ChildItem "$HOME\.claude" -Recurse -File -Force).FullName | Sort-Object
        }
    }

    BeforeEach {
        $fakeHome = (New-Item -ItemType Directory (Join-Path $TestDrive ([guid]::NewGuid()))).FullName
        Set-Variable HOME $fakeHome -Force
        if ($HOME -ne $fakeHome) { throw 'HOME still points at the real home folder' }
        Mock codegraph { }

        $copy = Copy-Profile
        [IO.File]::WriteAllText("$copy\claude\settings.json", '{"env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]},"permissions":{"allow":["Read","Grep"],"deny":["Write"]}}')
        . "$copy\profile.ps1"
    }

    AfterEach {
        Set-Variable HOME $script:realHome -Force
    }

    It "creates ~\.claude\<Name> when it doesn't exist" -ForEach @(
        @{ Name = 'agents' }
        @{ Name = 'skills' }
        @{ Name = 'hooks' }
        @{ Name = 'scripts' }
        @{ Name = 'review_history' }
    ) {
        dot-setup-claude 6>$null
        "$HOME\.claude\$Name" | Should -Exist
    }

    It 'copies every file in claude\<Name>, including nested folders' -ForEach @(
        @{ Name = 'agents' }
        @{ Name = 'skills' }
        @{ Name = 'hooks' }
        @{ Name = 'scripts' }
        @{ Name = 'review_history' }
    ) {
        dot-setup-claude 6>$null
        Get-UncopiedFile "$repo\claude\$Name" "$HOME\.claude\$Name" | Should -BeNullOrEmpty
    }

    It 'copies a file with the Hidden attribute from claude\<Name>' -ForEach @(
        @{ Name = 'agents' }
        @{ Name = 'skills' }
        @{ Name = 'hooks' }
        @{ Name = 'scripts' }
        @{ Name = 'review_history' }
    ) {
        (New-Item -ItemType File "$copy\claude\$Name\marker.md").Attributes = 'Hidden'
        dot-setup-claude 6>$null
        "$HOME\.claude\$Name\marker.md" | Should -Exist
    }

    It 'reads the files from the folder profile.ps1 was loaded from' {
        Set-Content "$copy\claude\agents\marker.md" 'marker'
        dot-setup-claude 6>$null
        "$HOME\.claude\agents\marker.md" | Should -Exist
    }

    It 'overwrites <File> when it already exists' -ForEach @(
        @{ File = 'agents\developer.md' }
        @{ File = 'skills\documentation-writing\SKILL.md' }
        @{ File = 'hooks\block-env-files.py' }
        @{ File = 'scripts\run_breaks.py' }
        @{ File = 'review_history\review_doc.md' }
    ) {
        New-Item -ItemType File -Force "$HOME\.claude\$File" -Value 'old' | Out-Null
        dot-setup-claude 6>$null
        (Get-FileHash "$HOME\.claude\$File").Hash | Should -Be (Get-FileHash "$repo\claude\$File").Hash
    }

    It 'keeps <File>, which is not in the repo' -ForEach @(
        @{ File = 'agents\mine.md' }
        @{ File = 'skills\synced\mine\SKILL.md' }
        @{ File = 'skills\documentation-writing\mine.md' }
        @{ File = 'hooks\mine.py' }
        @{ File = 'scripts\mine.py' }
        @{ File = 'review_history\mine.md' }
        @{ File = 'CLAUDE.md' }
    ) {
        New-Item -ItemType File -Force "$HOME\.claude\$File" -Value 'mine' | Out-Null
        dot-setup-claude 6>$null
        [IO.File]::ReadAllText("$HOME\.claude\$File") | Should -BeExactly 'mine'
    }

    It 'leaves the same files in the same folders when run again' {
        dot-setup-claude 6>$null
        $first = Get-ClaudeFile
        dot-setup-claude 6>$null
        (Get-ClaudeFile) -join '|' | Should -BeExactly ($first -join '|')
    }

    It "prints Copying Claude Code <Name> failed. Aborting. when claude\<Name> can't be copied" -ForEach @(
        @{ Name = 'agents' }
        @{ Name = 'skills' }
        @{ Name = 'hooks' }
        @{ Name = 'scripts' }
        @{ Name = 'review_history' }
    ) {
        Remove-Item "$copy\claude\$Name" -Recurse
        $output = dot-setup-claude 6>&1 2>$null | ForEach-Object { "$_" }
        $output[-1] | Should -BeExactly "Copying Claude Code $Name failed. Aborting."
    }

    It "leaves settings.json unchanged when claude\<Name> can't be copied" -ForEach @(
        @{ Name = 'agents' }
        @{ Name = 'skills' }
        @{ Name = 'hooks' }
        @{ Name = 'scripts' }
        @{ Name = 'review_history' }
    ) {
        Remove-Item "$copy\claude\$Name" -Recurse
        Set-ExistingSetting '{"model":"mine"}'
        dot-setup-claude 6>$null 2>$null
        [IO.File]::ReadAllText("$HOME\.claude\settings.json") | Should -BeExactly '{"model":"mine"}'
    }

    It 'prints that the hook script is missing when it is not in place' {
        Remove-Item "$copy\claude\hooks\block-env-files.py"
        $output = dot-setup-claude 6>&1 | ForEach-Object { "$_" }
        $output[-1] | Should -BeExactly 'The hook script block-env-files.py is missing, so the Claude Code settings were left unchanged. Aborting.'
    }

    It 'leaves settings.json unchanged when the hook script is missing' {
        Remove-Item "$copy\claude\hooks\block-env-files.py"
        Set-ExistingSetting '{"model":"mine"}'
        dot-setup-claude 6>$null
        [IO.File]::ReadAllText("$HOME\.claude\settings.json") | Should -BeExactly '{"model":"mine"}'
    }

    It 'does not create settings.json when the hook script is missing' {
        Remove-Item "$copy\claude\hooks\block-env-files.py"
        dot-setup-claude 6>$null
        "$HOME\.claude\settings.json" | Should -Not -Exist
    }

    It "creates settings.json with the repo's settings when it doesn't exist" {
        Copy-Item "$repo\claude\settings.json" "$copy\claude\settings.json" -Force
        dot-setup-claude 6>$null
        Get-MergedSetting | Should -BeExactly ([IO.File]::ReadAllText("$repo\claude\settings.json") | ConvertFrom-Json | ConvertTo-Json -Depth 100 -Compress)
    }

    It "fills in the repo's settings when settings.json is an empty object" {
        Set-ExistingSetting '{}'
        dot-setup-claude 6>$null
        Get-MergedSetting | Should -BeExactly '{"env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]},"permissions":{"allow":["Read","Grep"],"deny":["Write"]}}'
    }

    It 'prints the merge failed message when settings.json holds <Description>' -ForEach @(
        @{ Description = 'broken JSON'; Json = '{"model":' }
        @{ Description = 'nothing'; Json = '' }
        @{ Description = 'two JSON objects'; Json = '{"a":1} {"b":2}' }
        @{ Description = 'a list'; Json = '["mine"]' }
        @{ Description = 'a string'; Json = '"mine"' }
        @{ Description = 'null'; Json = 'null' }
        @{ Description = "an env setting that isn't an object"; Json = '{"env":["mine"]}' }
        @{ Description = "a hooks setting that isn't an object"; Json = '{"hooks":["mine"]}' }
        @{ Description = "a permissions setting that isn't an object"; Json = '{"permissions":["mine"]}' }
        @{ Description = "a permission list that isn't a list"; Json = '{"permissions":{"allow":"mine"}}' }
    ) {
        Set-ExistingSetting $Json
        $output = dot-setup-claude 6>&1 | ForEach-Object { "$_" }
        $output[-1] | Should -BeExactly $script:mergeFailed
    }

    It 'leaves settings.json unchanged when it holds <Description>' -ForEach @(
        @{ Description = 'broken JSON'; Json = '{"model":' }
        @{ Description = 'nothing'; Json = '' }
        @{ Description = 'two JSON objects'; Json = '{"a":1} {"b":2}' }
        @{ Description = 'a list'; Json = '["mine"]' }
        @{ Description = 'a string'; Json = '"mine"' }
        @{ Description = 'null'; Json = 'null' }
        @{ Description = "an env setting that isn't an object"; Json = '{"env":["mine"]}' }
        @{ Description = "a hooks setting that isn't an object"; Json = '{"hooks":["mine"]}' }
        @{ Description = "a permissions setting that isn't an object"; Json = '{"permissions":["mine"]}' }
        @{ Description = "a permission list that isn't a list"; Json = '{"permissions":{"allow":"mine"}}' }
    ) {
        Set-ExistingSetting $Json
        dot-setup-claude 6>$null
        [IO.File]::ReadAllText("$HOME\.claude\settings.json") | Should -BeExactly $Json
    }

    It "prints the merge failed message when the repo's settings aren't valid JSON" {
        [IO.File]::WriteAllText("$copy\claude\settings.json", '{"env":')
        $output = dot-setup-claude 6>&1 | ForEach-Object { "$_" }
        $output[-1] | Should -BeExactly $script:mergeFailed
    }

    It "leaves settings.json unchanged when the repo's settings aren't valid JSON" {
        [IO.File]::WriteAllText("$copy\claude\settings.json", '{"env":')
        Set-ExistingSetting '{"model":"mine"}'
        dot-setup-claude 6>$null
        [IO.File]::ReadAllText("$HOME\.claude\settings.json") | Should -BeExactly '{"model":"mine"}'
    }

    It 'replaces the value of an env key the repo sets and keeps the other env keys' {
        Set-ExistingSetting '{"env":{"MINE":"mine","ONE":"old"}}'
        dot-setup-claude 6>$null
        Get-MergedSetting env | Should -BeExactly '{"MINE":"mine","ONE":"1","TWO":"2"}'
    }

    It 'keeps hooks for other events' {
        Set-ExistingSetting '{"hooks":{"UserPromptSubmit":[{"hooks":[{"type":"command","command":"mine"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"UserPromptSubmit":[{"hooks":[{"type":"command","command":"mine"}]}],"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}'
    }

    It 'keeps other entries for the same event' {
        Set-ExistingSetting '{"hooks":{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"mine"}]},{"matcher":"Write","hooks":[{"type":"prompt","prompt":"mine"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"mine"}]},{"matcher":"Write","hooks":[{"type":"prompt","prompt":"mine"}]},{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}'
    }

    It 'replaces an entry that runs the same command, so a changed matcher takes effect' {
        Set-ExistingSetting '{"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"repo-hook"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}'
    }

    It "keeps a hook whose command differs from the repo's only in letter case" {
        Set-ExistingSetting '{"hooks":{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"Repo-Hook"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"Repo-Hook"}]},{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}'
    }

    It 'keeps another command that shares an entry with the replaced command' {
        Set-ExistingSetting '{"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"repo-hook"},{"type":"command","command":"mine"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"mine"}]},{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}'
    }

    It 'keeps the same command registered for another event' {
        Set-ExistingSetting '{"hooks":{"PostToolUse":[{"hooks":[{"type":"command","command":"repo-hook"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PostToolUse":[{"hooks":[{"type":"command","command":"repo-hook"}]}],"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}'
    }

    It "merges every event, entry and command in the repo's hooks" {
        [IO.File]::WriteAllText("$copy\claude\settings.json", '{"hooks":{"PreToolUse":[{"matcher":"A","hooks":[{"type":"command","command":"one"},{"type":"command","command":"two"}]},{"matcher":"B","hooks":[{"type":"command","command":"three"}]}],"Stop":[{"hooks":[{"type":"command","command":"four"}]}]}}')
        Set-ExistingSetting '{"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"two"}]},{"matcher":"Old","hooks":[{"type":"command","command":"three"}]}],"Stop":[{"hooks":[{"type":"command","command":"mine"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PreToolUse":[{"matcher":"A","hooks":[{"type":"command","command":"one"},{"type":"command","command":"two"}]},{"matcher":"B","hooks":[{"type":"command","command":"three"}]}],"Stop":[{"hooks":[{"type":"command","command":"mine"}]},{"hooks":[{"type":"command","command":"four"}]}]}'
    }

    It 'keeps a hook that has no command when the repo adds one too' {
        [IO.File]::WriteAllText("$copy\claude\settings.json", '{"hooks":{"PreToolUse":[{"hooks":[{"type":"prompt","prompt":"repo"}]}]}}')
        Set-ExistingSetting '{"hooks":{"PreToolUse":[{"hooks":[{"type":"prompt","prompt":"mine"}]}]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting hooks | Should -BeExactly '{"PreToolUse":[{"hooks":[{"type":"prompt","prompt":"mine"}]},{"hooks":[{"type":"prompt","prompt":"repo"}]}]}'
    }

    It "adds the repo's permission rules after the existing ones" {
        Set-ExistingSetting '{"permissions":{"allow":["mine"],"deny":["mine"]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting permissions | Should -BeExactly '{"allow":["mine","Read","Grep"],"deny":["mine","Write"]}'
    }

    It 'does not repeat a permission rule that is already there' {
        Set-ExistingSetting '{"permissions":{"allow":["Grep","mine"],"deny":["Write"]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting permissions | Should -BeExactly '{"allow":["Grep","mine","Read"],"deny":["Write"]}'
    }

    It 'adds a permission rule that differs from an existing one only in letter case' {
        Set-ExistingSetting '{"permissions":{"allow":["read","Grep"],"deny":["Write"]}}'
        dot-setup-claude 6>$null
        Get-MergedSetting permissions | Should -BeExactly '{"allow":["read","Grep","Read"],"deny":["Write"]}'
    }

    It 'fills in a permission list that is empty or null' {
        Set-ExistingSetting '{"permissions":{"allow":[],"deny":null}}'
        dot-setup-claude 6>$null
        Get-MergedSetting permissions | Should -BeExactly '{"allow":["Read","Grep"],"deny":["Write"]}'
    }

    It "keeps the existing settings when the repo's settings are an empty object" {
        [IO.File]::WriteAllText("$copy\claude\settings.json", '{}')
        Set-ExistingSetting '{"model":"mine"}'
        dot-setup-claude 6>$null
        Get-MergedSetting | Should -BeExactly '{"model":"mine","env":{},"hooks":{},"permissions":{}}'
    }

    It 'keeps every other setting, including deeply nested ones, empty lists and single-item lists' {
        Set-ExistingSetting '{"model":"mine","permissions":{"ask":[],"additionalDirectories":["mine"],"allow":["Read","Grep"],"deny":["Write"]},"deep":{"a":{"b":{"c":{"d":{"e":[["f"]]}}}}},"on":true,"none":null,"env":{"ONE":"1","TWO":"2"},"hooks":{}}'
        dot-setup-claude 6>$null
        Get-MergedSetting | Should -BeExactly '{"model":"mine","permissions":{"ask":[],"additionalDirectories":["mine"],"allow":["Read","Grep"],"deny":["Write"]},"deep":{"a":{"b":{"c":{"d":{"e":[["f"]]}}}}},"on":true,"none":null,"env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}}'
    }

    It 'keeps settings nested 90 levels deep' {
        $nested = '{"a":' * 89 + '1' + '}' * 89
        Set-ExistingSetting "{`"a`":$nested}"
        dot-setup-claude 6>$null
        Get-MergedSetting a | Should -BeExactly $nested
    }

    It 'leaves settings.json the same when run again' {
        Set-ExistingSetting '{"model":"mine","hooks":{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"mine"}]}]}}'
        dot-setup-claude 6>$null
        $first = [IO.File]::ReadAllText("$HOME\.claude\settings.json")
        dot-setup-claude 6>$null
        [IO.File]::ReadAllText("$HOME\.claude\settings.json") | Should -BeExactly $first
    }

    It 'keeps characters outside ASCII in settings.json' {
        $name = "caf$([char]0xE9)"
        Set-ExistingSetting "{`"model`":`"$name`"}"
        dot-setup-claude 6>$null
        ([IO.File]::ReadAllText("$HOME\.claude\settings.json") | ConvertFrom-Json).model | Should -BeExactly $name
    }

    It 'writes settings.json without a byte order mark' {
        dot-setup-claude 6>$null
        [IO.File]::ReadAllBytes("$HOME\.claude\settings.json")[0] | Should -Be ([byte][char]'{')
    }

    It 'does not set up CodeGraph when merging fails' {
        Set-ExistingSetting '{"model":'
        dot-setup-claude 6>$null
        Should -Invoke codegraph -Times 0 -Exactly
    }

    It 'prints that CodeGraph is not installed when it is missing' {
        Mock Get-Command { } -ParameterFilter { $Name -eq 'codegraph' }
        $output = dot-setup-claude 6>&1 | ForEach-Object { "$_" }
        $output[-1] | Should -BeExactly 'CodeGraph is not installed, so it was not set up in Claude Code. Install it, then run dot-setup-claude again.'
    }

    It 'does not run codegraph when it is missing' {
        Mock Get-Command { } -ParameterFilter { $Name -eq 'codegraph' }
        dot-setup-claude 6>$null
        Should -Invoke codegraph -Times 0 -Exactly
    }

    It 'still merges the settings when CodeGraph is missing' {
        Mock Get-Command { } -ParameterFilter { $Name -eq 'codegraph' }
        dot-setup-claude 6>$null
        Get-MergedSetting permissions | Should -BeExactly '{"allow":["Read","Grep"],"deny":["Write"]}'
    }

    It 'turns off CodeGraph telemetry before setting it up' {
        $log = [System.Collections.Generic.List[string]]::new()
        Mock codegraph { $log.Add("codegraph $args") }
        dot-setup-claude 6>$null
        ($log -join '|') | Should -BeExactly 'codegraph telemetry off|codegraph install --target claude --location global --yes'
    }

    It 'still sets up CodeGraph when turning off its telemetry fails' {
        Mock codegraph { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'telemetry' }
        dot-setup-claude 6>$null
        Should -Invoke codegraph -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'install --target claude --location global --yes' }
    }

    It 'sets up CodeGraph in Claude Code with codegraph install --target claude --location global --yes' {
        dot-setup-claude 6>$null
        Should -Invoke codegraph -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'install --target claude --location global --yes' }
    }

    It 'sets up CodeGraph after merging the settings' {
        Mock codegraph { $script:settingsExisted = Test-Path "$HOME\.claude\settings.json" }
        dot-setup-claude 6>$null
        $script:settingsExisted | Should -BeTrue
    }

    It 'prints the step messages in order' {
        $output = dot-setup-claude 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Copying Claude Code agents...', '-> Copying Claude Code skills...', '-> Copying Claude Code hooks...', '-> Copying Claude Code scripts...', '-> Copying Claude Code review_history...', '-> Merging Claude Code settings...', '-> Turning off CodeGraph telemetry...', '-> Setting up CodeGraph in Claude Code...' -join "`n")
    }
}

Describe 'dot-setup-computer' -Skip:($env:GITHUB_ACTIONS -ne 'true') {
    BeforeAll {
        $script:apps = @(
            'GitHub.cli'
            'PostgreSQL.PostgreSQL.18'
            'Zoom.Zoom.EXE'
        )
        $script:hook = '. "$HOME\dotfiles\profile.ps1"'
        $script:shell = New-Object -ComObject WScript.Shell
        $terminalJson = @'
{
    "defaultProfile": "{61c54bbd-c2c6-5271-96e7-009a87ff44bf}",
    "theme": "dark"
}
'@
        $script:expectedTerminalJson = @'
{
    "defaultProfile": "{574e775e-4f2a-5b96-ac1e-a2962a402336}",
    "theme": "dark"
}
'@

        function New-TerminalSetting {
            New-Item -ItemType Directory (Split-Path $script:terminalSettings) | Out-Null
            [IO.File]::WriteAllText($script:terminalSettings, $terminalJson)
        }

        function Get-MachineAndUserPath {
            [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
        }
    }

    BeforeEach {
        $script:savedUserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        $script:savedPath = $env:Path
        $script:savedLocalAppData = $env:LOCALAPPDATA
        $script:savedProgramFiles = $env:ProgramFiles

        $root = (New-Item -ItemType Directory (Join-Path $TestDrive ([guid]::NewGuid()))).FullName
        $env:LOCALAPPDATA = "$root\Local"
        $env:ProgramFiles = "$root\Program Files"
        $script:drawio = "$root\Local\Programs\draw.io"
        $script:postgres = "$root\Program Files\PostgreSQL\18\bin"
        $script:terminalSettings = "$root\Local\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json"
        $pwshProfile = [Environment]::GetFolderPath('MyDocuments') + '\PowerShell\profile.ps1'
        $fakeProfile = "$root\Documents\PowerShell\profile.ps1"

        $log = [System.Collections.Generic.List[string]]::new()
        Mock winget { $log.Add("winget $args"); $global:LASTEXITCODE = 0 }
        Mock Invoke-RestMethod { "# installer from $Uri" }
        Mock Invoke-Expression { }
        Mock rustup { $log.Add("rustup $args"); $global:LASTEXITCODE = 0 }
        Mock uv { $log.Add("uv $args"); $global:LASTEXITCODE = 0 }
        Mock npm { $log.Add("npm $args"); $global:LASTEXITCODE = 0 }
        Mock powershell { $log.Add("powershell $args"); $global:LASTEXITCODE = 0 }
        Mock pwsh { $log.Add("pwsh $args"); $global:LASTEXITCODE = 0 }
        Mock New-Item { Microsoft.PowerShell.Management\New-Item @PesterBoundParameters }
        Mock New-Item { Microsoft.PowerShell.Management\New-Item -ItemType Directory -Force (Split-Path $fakeProfile) } -ParameterFilter { "$Path" -eq (Split-Path $pwshProfile) }
        Mock Test-Path { Microsoft.PowerShell.Management\Test-Path @PesterBoundParameters }
        Mock Test-Path { Microsoft.PowerShell.Management\Test-Path $fakeProfile } -ParameterFilter { "$Path" -eq $pwshProfile }
        Mock Select-String { $PesterBoundParameters.Path = $fakeProfile; Microsoft.PowerShell.Utility\Select-String @PesterBoundParameters }
        Mock Add-Content { Microsoft.PowerShell.Management\Add-Content $fakeProfile $Value }
        Mock git { $log.Add("git $args"); $global:LASTEXITCODE = 0 }

        $fakeShortcut = "$root\shortcut.lnk"
        $fakeShell = [pscustomobject]@{ RealShell = $script:shell; FakeShortcut = $fakeShortcut; Path = $null }
        $fakeShell | Add-Member ScriptMethod CreateShortcut { $this.Path = $args[0]; $this.RealShell.CreateShortcut($this.FakeShortcut) }
        Mock New-Object { $fakeShell } -ParameterFilter { $ComObject -eq 'WScript.Shell' }

        $copy = Copy-Profile
        Set-Content "$copy\apps\winget.txt" $script:apps
        . "$copy\profile.ps1"
        Mock dot-setup-claude { $log.Add('dot-setup-claude') }
        Mock dot-setup-vscode { $log.Add('dot-setup-vscode') }
    }

    AfterEach {
        [Environment]::SetEnvironmentVariable('Path', $script:savedUserPath, 'User')
        $env:Path = $script:savedPath
        $env:LOCALAPPDATA = $script:savedLocalAppData
        $env:ProgramFiles = $script:savedProgramFiles
    }

    It 'installs every app in apps\winget.txt with winget install --id <id> --exact --accept-package-agreements --accept-source-agreements, in order' {
        dot-setup-computer 6>$null
        ($log | Select-Object -First $script:apps.Count) -join '|' | Should -Be (($script:apps | ForEach-Object { "winget install --id $_ --exact --accept-package-agreements --accept-source-agreements" }) -join '|')
    }

    It 'installs the only app when apps\winget.txt has one line' {
        Set-Content "$copy\apps\winget.txt" 'GitHub.cli'
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements'
    }

    It 'runs no winget install for apps when apps\winget.txt is empty' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", '')
        dot-setup-computer 6>$null
        @($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements').Count | Should -Be 0
    }

    It "installs the last app when apps\winget.txt doesn't end with a newline" {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", "GitHub.cli`nGit.Git")
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements|winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements'
    }

    It 'installs the clean app names when apps\winget.txt has Windows line endings' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", "GitHub.cli`r`nGit.Git`r`n")
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements|winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements'
    }

    It "installs the clean last app when apps\winget.txt has Windows line endings and doesn't end with a newline" {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", "GitHub.cli`r`nGit.Git")
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements|winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements'
    }

    It "shows the shell's normal file not found error when apps\winget.txt is missing" {
        Remove-Item "$copy\apps\winget.txt"
        dot-setup-computer 6>$null 2>&1 | Where-Object { $_.FullyQualifiedErrorId -like 'PathNotFound,*' } | ForEach-Object TargetObject | Should -BeExactly "$copy\apps\winget.txt"
    }

    It 'carries on with the rest of setup when apps\winget.txt is missing' {
        Remove-Item "$copy\apps\winget.txt"
        dot-setup-computer 6>$null 2>$null
        $log | Should -Contain 'git config --global init.defaultBranch main'
    }

    It 'trims spaces and tabs before and after each app in apps\winget.txt' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", " `tGitHub.cli`t `n  Git.Git  `n")
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements|winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements'
    }

    It 'installs just the two apps when a blank line separates them in apps\winget.txt' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", "GitHub.cli`n`nGit.Git`n")
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements|winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements'
    }

    It 'installs just the two apps when a line of only spaces and tabs separates them in apps\winget.txt' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", "GitHub.cli`n `t `nGit.Git`n")
        dot-setup-computer 6>$null
        ($log -like 'winget install --id * --exact --accept-package-agreements --accept-source-agreements') -join '|' | Should -BeExactly 'winget install --id GitHub.cli --exact --accept-package-agreements --accept-source-agreements|winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements'
    }

    It 'prints no Installing message for blank and whitespace-only lines in apps\winget.txt' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", "GitHub.cli`n`n `t `nGit.Git`n")
        $output = dot-setup-computer 6>&1 | ForEach-Object { "$_" }
        @($output -match '^-> Installing \s*\.\.\.$').Count | Should -Be 0
    }

    It 'prints the trimmed app name in the Installing message' {
        [IO.File]::WriteAllText("$copy\apps\winget.txt", " `tGitHub.cli`t `n")
        $output = dot-setup-computer 6>&1 | ForEach-Object { "$_" }
        $output[0] | Should -BeExactly '-> Installing GitHub.cli...'
    }

    It 'keeps installing the remaining apps when one fails' {
        Mock winget { $log.Add("winget $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[2] -eq 'GitHub.cli' }
        dot-setup-computer 6>$null
        ($log | Select-Object -First $script:apps.Count) -join '|' | Should -Be (($script:apps | ForEach-Object { "winget install --id $_ --exact --accept-package-agreements --accept-source-agreements" }) -join '|')
    }

    It 'installs the MSVC C++ build tools with the VCTools workload' {
        dot-setup-computer 6>$null
        Should -Invoke winget -Times 1 -Exactly -ParameterFilter { ($args -join '|') -ceq 'install|--id|Microsoft.VisualStudio.BuildTools|--exact|--accept-package-agreements|--accept-source-agreements|--override|--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended' }
    }

    It 'runs the <Name> installer from <Url>' -ForEach @(
        @{ Name = 'Claude Code'; Url = 'https://claude.ai/install.ps1' }
        @{ Name = 'uv'; Url = 'https://astral.sh/uv/install.ps1' }
        @{ Name = 'CodeGraph'; Url = 'https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.ps1' }
    ) {
        dot-setup-computer 6>$null
        Should -Invoke Invoke-Expression -Times 1 -Exactly -ParameterFilter { $Command -ceq "# installer from $Url" }
    }

    It "adds the <Name> folder to the user PATH when it isn't there" -ForEach @(
        @{ Name = 'draw.io'; Folder = 'Local\Programs\draw.io' }
        @{ Name = 'PostgreSQL 18 bin'; Folder = 'Program Files\PostgreSQL\18\bin' }
    ) {
        dot-setup-computer 6>$null
        [Environment]::GetEnvironmentVariable('Path', 'User') -split ';' | Should -Contain "$root\$Folder"
    }

    It 'does not add the <Name> folder again when it is already on the user PATH' -ForEach @(
        @{ Name = 'draw.io'; Folder = 'Local\Programs\draw.io' }
        @{ Name = 'PostgreSQL 18 bin'; Folder = 'Program Files\PostgreSQL\18\bin' }
    ) {
        [Environment]::SetEnvironmentVariable('Path', "$script:savedUserPath;$root\$Folder", 'User')
        dot-setup-computer 6>$null
        @(([Environment]::GetEnvironmentVariable('Path', 'User') -split ';') -eq "$root\$Folder").Count | Should -Be 1
    }

    It 'keeps the existing user PATH entries when adding a folder' {
        dot-setup-computer 6>$null
        [Environment]::GetEnvironmentVariable('Path', 'User') | Should -BeExactly "$script:savedUserPath;$script:drawio;$script:postgres"
    }

    It 'reloads $env:Path from the machine and user PATH' {
        $env:Path = 'C:\sentinel'
        dot-setup-computer 6>$null
        $env:Path | Should -BeExactly (Get-MachineAndUserPath)
    }

    It 'reloads PATH before running <Command>' -ForEach @(
        @{ Command = 'rustup' }
        @{ Command = 'uv' }
        @{ Command = 'npm' }
    ) {
        $seen = [System.Collections.Generic.List[string]]::new()
        Mock $Command { $seen.Add($env:Path) }
        $env:Path = 'C:\sentinel'
        dot-setup-computer 6>$null
        $seen[0] | Should -BeExactly (Get-MachineAndUserPath)
    }

    It 'runs rustup default stable' {
        dot-setup-computer 6>$null
        Should -Invoke rustup -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'default stable' }
    }

    It 'runs uv python install --default' {
        dot-setup-computer 6>$null
        Should -Invoke uv -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'python install --default' }
    }

    It 'runs npm install -g bats' {
        dot-setup-computer 6>$null
        Should -Invoke npm -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'install -g bats' }
    }

    It 'installs the NuGet package provider in PowerShell 5.1' {
        dot-setup-computer 6>$null
        Should -Invoke powershell -Times 1 -Exactly -ParameterFilter { "$args" -ceq '-NoProfile -Command Install-PackageProvider -Name NuGet -Scope CurrentUser -Force' }
    }

    It 'installs the NuGet provider before installing any module' {
        dot-setup-computer 6>$null
        ($log -match '^(powershell|pwsh) ')[0] | Should -BeExactly 'powershell -NoProfile -Command Install-PackageProvider -Name NuGet -Scope CurrentUser -Force'
    }

    It 'installs <Module> in PowerShell <Version>' -ForEach @(
        @{ Module = 'Pester'; Version = '5.1'; Shell = 'powershell' }
        @{ Module = 'Pester'; Version = '7'; Shell = 'pwsh' }
        @{ Module = 'PSScriptAnalyzer'; Version = '5.1'; Shell = 'powershell' }
        @{ Module = 'PSScriptAnalyzer'; Version = '7'; Shell = 'pwsh' }
    ) {
        dot-setup-computer 6>$null
        Should -Invoke $Shell -Times 1 -Exactly -ParameterFilter { "$args" -ceq "-NoProfile -Command Install-Module $Module -Scope CurrentUser -Force -SkipPublisherCheck" }
    }

    It "writes the dotfiles line to PowerShell 7's current user, all hosts profile" {
        dot-setup-computer 6>$null
        Should -Invoke Add-Content -Times 1 -Exactly -ParameterFilter { "$Path" -ceq $pwshProfile }
    }

    It "creates the PowerShell 7 profile folder when it doesn't exist" {
        dot-setup-computer 6>$null
        Split-Path $fakeProfile | Should -Exist
    }

    It "creates the PowerShell 7 profile with the dotfiles line when it doesn't exist" {
        dot-setup-computer 6>$null
        Get-Content $fakeProfile | Should -BeExactly $script:hook
    }

    It "adds the dotfiles line to an existing PowerShell 7 profile that doesn't have it" {
        New-Item -ItemType Directory (Split-Path $fakeProfile) | Out-Null
        Set-Content $fakeProfile 'Write-Output existing'
        dot-setup-computer 6>$null
        (Get-Content $fakeProfile)[-1] | Should -BeExactly $script:hook
    }

    It 'keeps the existing content of the PowerShell 7 profile when adding the line' {
        New-Item -ItemType Directory (Split-Path $fakeProfile) | Out-Null
        Set-Content $fakeProfile 'Write-Output existing'
        dot-setup-computer 6>$null
        (Get-Content $fakeProfile)[0] | Should -BeExactly 'Write-Output existing'
    }

    It 'does not add the dotfiles line twice' {
        New-Item -ItemType Directory (Split-Path $fakeProfile) | Out-Null
        Set-Content $fakeProfile 'Write-Output existing', $script:hook
        dot-setup-computer 6>$null
        @((Get-Content $fakeProfile) -eq $script:hook).Count | Should -Be 1
    }

    It "sets Windows Terminal's defaultProfile to PowerShell 7 when its settings file exists" {
        New-TerminalSetting
        dot-setup-computer 6>$null
        ([IO.File]::ReadAllText($script:terminalSettings) | ConvertFrom-Json).defaultProfile | Should -Be '{574e775e-4f2a-5b96-ac1e-a2962a402336}'
    }

    It 'leaves the rest of the Windows Terminal settings unchanged' {
        New-TerminalSetting
        dot-setup-computer 6>$null
        [IO.File]::ReadAllText($script:terminalSettings) | Should -BeExactly $script:expectedTerminalJson
    }

    It "prints the yellow Windows Terminal settings not found message when its settings file doesn't exist" {
        $output = dot-setup-computer 6>&1
        $output | Where-Object { $_.MessageData.ForegroundColor -eq 'Yellow' } | ForEach-Object { "$_" } | Should -BeExactly '-> Windows Terminal settings not found: open Windows Terminal once, then run dot-setup-computer again to make PowerShell 7 the default.'
    }

    It "does not create a Windows Terminal settings file when it doesn't exist" {
        dot-setup-computer 6>$null
        $script:terminalSettings | Should -Not -Exist
    }

    It 'creates the Windows Terminal shortcut in the Start menu' {
        dot-setup-computer 6>$null
        $fakeShell.Path | Should -BeExactly ([Environment]::GetFolderPath('Programs') + '\Windows Terminal.lnk')
    }

    It 'makes the shortcut open Windows Terminal' {
        dot-setup-computer 6>$null
        $script:shell.CreateShortcut($fakeShortcut).TargetPath | Should -BeLike "*\$(Split-Path $root -Leaf)\Local\Microsoft\WindowsApps\wt.exe"
    }

    It 'gives the shortcut the key Ctrl+Alt+T' {
        dot-setup-computer 6>$null
        $script:shell.CreateShortcut($fakeShortcut).Hotkey | Should -BeExactly 'Alt+Ctrl+T'
    }

    It 'runs dot-setup-claude just before dot-setup-vscode' {
        dot-setup-computer 6>$null
        ($log | Select-Object -Last 3 | Select-Object -First 2) -join '|' | Should -BeExactly 'dot-setup-claude|dot-setup-vscode'
    }

    It 'carries on with the rest of setup when dot-setup-claude fails' {
        Mock dot-setup-claude { Write-Error 'failed' }
        dot-setup-computer 6>$null 2>$null
        ($log | Select-Object -Last 2) -join '|' | Should -BeExactly 'dot-setup-vscode|git config --global init.defaultBranch main'
    }

    It 'runs dot-setup-vscode just before the git default branch step' {
        dot-setup-computer 6>$null
        ($log | Select-Object -Last 2) -join '|' | Should -BeExactly 'dot-setup-vscode|git config --global init.defaultBranch main'
    }

    It 'makes main the default branch name with git config --global init.defaultBranch main' {
        dot-setup-computer 6>$null
        $log | Should -Contain 'git config --global init.defaultBranch main'
    }

    It 'runs every step in order' {
        Mock Invoke-Expression { $log.Add($Command) }
        dot-setup-computer 6>$null
        $log -join "`n" | Should -BeExactly (@(
                $script:apps | ForEach-Object { "winget install --id $_ --exact --accept-package-agreements --accept-source-agreements" }
                'winget install --id Microsoft.VisualStudio.BuildTools --exact --accept-package-agreements --accept-source-agreements --override --quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended'
                '# installer from https://claude.ai/install.ps1'
                '# installer from https://astral.sh/uv/install.ps1'
                '# installer from https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.ps1'
                'rustup default stable'
                'uv python install --default'
                'npm install -g bats'
                'powershell -NoProfile -Command Install-PackageProvider -Name NuGet -Scope CurrentUser -Force'
                foreach ($module in 'Pester', 'PSScriptAnalyzer') {
                    "powershell -NoProfile -Command Install-Module $module -Scope CurrentUser -Force -SkipPublisherCheck"
                    "pwsh -NoProfile -Command Install-Module $module -Scope CurrentUser -Force -SkipPublisherCheck"
                }
                'dot-setup-claude'
                'dot-setup-vscode'
                'git config --global init.defaultBranch main'
            ) -join "`n")
    }

    It 'prints the step messages in order' {
        New-TerminalSetting
        $output = dot-setup-computer 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly (@(
                $script:apps | ForEach-Object { "-> Installing $_..." }
                '-> Installing MSVC C++ build tools (needed by Rust, large download)...'
                '-> Installing Claude Code CLI...'
                '-> Installing uv...'
                '-> Installing CodeGraph...'
                "-> Adding $script:drawio to PATH..."
                "-> Adding $script:postgres to PATH..."
                '-> Reloading PATH so the new commands are found...'
                '-> Installing the stable Rust toolchain...'
                '-> Installing Python with uv...'
                '-> Installing bats (bash test runner)...'
                '-> Installing the NuGet package provider for PowerShell 5.1 (needed by Install-Module)...'
                '-> Installing PowerShell module Pester for PowerShell 5.1 and 7...'
                '-> Installing PowerShell module PSScriptAnalyzer for PowerShell 5.1 and 7...'
                '-> Loading this profile in PowerShell 7...'
                '-> Making PowerShell 7 the default in Windows Terminal...'
                '-> Making Ctrl+Alt+T open Windows Terminal...'
                '-> Making main the default branch name for new git repos...'
            ) -join "`n")
    }
}

Describe 'dot-setup-vscode' {
    BeforeAll {
        $script:extensions = @(
            'anthropic.claude-code'
            'ms-python.python'
            'github.vscode-github-actions'
        )
    }

    BeforeEach {
        $script:savedAppData = $env:APPDATA
        $env:APPDATA = Join-Path $TestDrive ([guid]::NewGuid())
        $script:vscodeSettings = "$env:APPDATA\Code\User\settings.json"

        $log = [System.Collections.Generic.List[string]]::new()
        Mock code { $log.Add("code $args"); $global:LASTEXITCODE = 0 }

        $copy = Copy-Profile
        Set-Content "$copy\vscode\extensions.txt" $script:extensions
        . "$copy\profile.ps1"
    }

    AfterEach {
        $env:APPDATA = $script:savedAppData
    }

    It 'installs every VS Code extension in vscode\extensions.txt with code --install-extension <id>, in order' {
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly (($script:extensions | ForEach-Object { "code --install-extension $_" }) -join '|')
    }

    It 'installs the only VS Code extension when vscode\extensions.txt has one line' {
        Set-Content "$copy\vscode\extensions.txt" 'ms-python.python'
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python'
    }

    It 'runs no code --install-extension when vscode\extensions.txt is empty' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", '')
        dot-setup-vscode 6>$null
        @($log -like 'code *').Count | Should -Be 0
    }

    It "installs the last VS Code extension when vscode\extensions.txt doesn't end with a newline" {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", "ms-python.python`ngolang.go")
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python|code --install-extension golang.go'
    }

    It 'installs the clean VS Code extension names when vscode\extensions.txt has Windows line endings' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", "ms-python.python`r`ngolang.go`r`n")
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python|code --install-extension golang.go'
    }

    It "installs the clean last VS Code extension when vscode\extensions.txt has Windows line endings and doesn't end with a newline" {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", "ms-python.python`r`ngolang.go")
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python|code --install-extension golang.go'
    }

    It "shows the shell's normal file not found error when vscode\extensions.txt is missing" {
        Remove-Item "$copy\vscode\extensions.txt"
        dot-setup-vscode 6>$null 2>&1 | Where-Object { $_.FullyQualifiedErrorId -like 'PathNotFound,*' } | ForEach-Object TargetObject | Should -BeExactly "$copy\vscode\extensions.txt"
    }

    It 'still copies the VS Code settings when vscode\extensions.txt is missing' {
        Remove-Item "$copy\vscode\extensions.txt"
        dot-setup-vscode 6>$null 2>$null
        (Get-FileHash $script:vscodeSettings).Hash | Should -Be (Get-FileHash "$repo\vscode\settings.json").Hash
    }

    It 'trims spaces and tabs before and after each VS Code extension in vscode\extensions.txt' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", " `tms-python.python`t `n  golang.go  `n")
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python|code --install-extension golang.go'
    }

    It 'installs just the two VS Code extensions when a blank line separates them in vscode\extensions.txt' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", "ms-python.python`n`ngolang.go`n")
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python|code --install-extension golang.go'
    }

    It 'installs just the two VS Code extensions when a line of only spaces and tabs separates them in vscode\extensions.txt' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", "ms-python.python`n `t `ngolang.go`n")
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly 'code --install-extension ms-python.python|code --install-extension golang.go'
    }

    It 'prints no Installing message for blank and whitespace-only lines in vscode\extensions.txt' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", "ms-python.python`n`n `t `ngolang.go`n")
        $output = dot-setup-vscode 6>&1 | ForEach-Object { "$_" }
        @($output -match '^-> Installing VS Code extension \s*\.\.\.$').Count | Should -Be 0
    }

    It 'prints the trimmed VS Code extension name in the Installing message' {
        [IO.File]::WriteAllText("$copy\vscode\extensions.txt", " `tms-python.python`t `n")
        $output = dot-setup-vscode 6>&1 | ForEach-Object { "$_" }
        ($output -like '-> Installing VS Code extension *') -join '|' | Should -BeExactly '-> Installing VS Code extension ms-python.python...'
    }

    It 'keeps installing the remaining extensions when one fails' {
        Mock code { $log.Add("code $args"); $global:LASTEXITCODE = 1 } -ParameterFilter { $args[1] -eq 'anthropic.claude-code' }
        dot-setup-vscode 6>$null
        ($log -like 'code *') -join '|' | Should -BeExactly (($script:extensions | ForEach-Object { "code --install-extension $_" }) -join '|')
    }

    It "creates the VS Code user settings folder when it doesn't exist" {
        dot-setup-vscode 6>$null
        Split-Path $script:vscodeSettings | Should -Exist
    }

    It 'copies vscode\settings.json into the VS Code user settings folder' {
        Set-Content "$copy\vscode\settings.json" '{"marker": true}'
        dot-setup-vscode 6>$null
        Get-Content $script:vscodeSettings | Should -BeExactly '{"marker": true}'
    }

    It 'copies the VS Code settings to %APPDATA%\Code\User\settings.json' {
        dot-setup-vscode 6>$null
        (Get-FileHash $script:vscodeSettings).Hash | Should -Be (Get-FileHash "$repo\vscode\settings.json").Hash
    }

    It 'replaces an existing VS Code settings.json' {
        New-Item -ItemType Directory (Split-Path $script:vscodeSettings) | Out-Null
        Set-Content $script:vscodeSettings 'old'
        dot-setup-vscode 6>$null
        (Get-FileHash $script:vscodeSettings).Hash | Should -Be (Get-FileHash "$repo\vscode\settings.json").Hash
    }

    It 'prints the step messages in order' {
        $output = dot-setup-vscode 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly (@(
                $script:extensions | ForEach-Object { "-> Installing VS Code extension $_..." }
                '-> Copying VS Code settings...'
            ) -join "`n")
    }
}

Describe 'dot-upgrade-apps' {
    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        Mock winget { $log.Add("winget $args"); $global:LASTEXITCODE = 0 }
        Mock npm { $log.Add("npm $args"); $global:LASTEXITCODE = 0 }
        Mock powershell { $log.Add("powershell $args"); $global:LASTEXITCODE = 0 }
        Mock pwsh { $log.Add("pwsh $args"); $global:LASTEXITCODE = 0 }
        Mock claude { $log.Add("claude $args"); $global:LASTEXITCODE = 0 }
        Mock uv { $log.Add("uv $args"); $global:LASTEXITCODE = 0 }
        Mock codegraph { $log.Add("codegraph $args"); $global:LASTEXITCODE = 0 }
        Mock rustup { $log.Add("rustup $args"); $global:LASTEXITCODE = 0 }
        Mock code { $log.Add("code $args"); $global:LASTEXITCODE = 0 }
    }

    It 'runs winget upgrade --all --accept-package-agreements --accept-source-agreements first' {
        dot-upgrade-apps 6>$null
        $log[0] | Should -BeExactly 'winget upgrade --all --accept-package-agreements --accept-source-agreements'
    }

    It 'runs npm update -g' {
        dot-upgrade-apps 6>$null
        Should -Invoke npm -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'update -g' }
    }

    It 'updates Pester and PSScriptAnalyzer in PowerShell 5.1' {
        dot-upgrade-apps 6>$null
        Should -Invoke powershell -Times 1 -Exactly -ParameterFilter { "$args" -ceq '-NoProfile -Command Update-Module Pester, PSScriptAnalyzer' }
    }

    It 'updates Pester and PSScriptAnalyzer in PowerShell 7' {
        dot-upgrade-apps 6>$null
        Should -Invoke pwsh -Times 1 -Exactly -ParameterFilter { "$args" -ceq '-NoProfile -Command Update-Module Pester, PSScriptAnalyzer' }
    }

    It 'runs claude update' {
        dot-upgrade-apps 6>$null
        Should -Invoke claude -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'update' }
    }

    It 'runs uv self update' {
        dot-upgrade-apps 6>$null
        Should -Invoke uv -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'self update' }
    }

    It 'runs codegraph upgrade' {
        dot-upgrade-apps 6>$null
        Should -Invoke codegraph -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'upgrade' }
    }

    It 'runs rustup update' {
        dot-upgrade-apps 6>$null
        Should -Invoke rustup -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'update' }
    }

    It 'runs uv python upgrade' {
        dot-upgrade-apps 6>$null
        Should -Invoke uv -Times 1 -Exactly -ParameterFilter { "$args" -ceq 'python upgrade' }
    }

    It 'runs code --update-extensions' {
        dot-upgrade-apps 6>$null
        Should -Invoke code -Times 1 -Exactly -ParameterFilter { "$args" -ceq '--update-extensions' }
    }

    It 'runs the steps in order, after the package manager upgrade' {
        dot-upgrade-apps 6>$null
        ($log -notmatch '^(npm|powershell|pwsh) ' -join '|') | Should -BeExactly 'winget upgrade --all --accept-package-agreements --accept-source-agreements|claude update|uv self update|codegraph upgrade|rustup update|uv python upgrade|code --update-extensions'
    }

    It 'keeps going when a step fails' {
        Mock winget { $log.Add("winget $args"); $global:LASTEXITCODE = 1 }
        Mock npm { $log.Add("npm $args"); $global:LASTEXITCODE = 1 }
        Mock powershell { $log.Add("powershell $args"); $global:LASTEXITCODE = 1 }
        Mock pwsh { $log.Add("pwsh $args"); $global:LASTEXITCODE = 1 }
        Mock claude { $log.Add("claude $args"); $global:LASTEXITCODE = 1 }
        Mock uv { $log.Add("uv $args"); $global:LASTEXITCODE = 1 }
        Mock codegraph { $log.Add("codegraph $args"); $global:LASTEXITCODE = 1 }
        Mock rustup { $log.Add("rustup $args"); $global:LASTEXITCODE = 1 }
        Mock code { $log.Add("code $args"); $global:LASTEXITCODE = 1 }
        dot-upgrade-apps 6>$null
        ($log -join '|') | Should -BeExactly 'winget upgrade --all --accept-package-agreements --accept-source-agreements|npm update -g|powershell -NoProfile -Command Update-Module Pester, PSScriptAnalyzer|pwsh -NoProfile -Command Update-Module Pester, PSScriptAnalyzer|claude update|uv self update|codegraph upgrade|rustup update|uv python upgrade|code --update-extensions'
    }

    It 'prints the step messages in order' {
        $output = dot-upgrade-apps 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Upgrading all winget apps...', '-> Upgrading global npm packages...', '-> Upgrading PowerShell modules for PowerShell 5.1 and 7...', '-> Upgrading Claude Code...', '-> Upgrading uv...', '-> Upgrading CodeGraph...', '-> Upgrading Rust...', '-> Upgrading Python installed by uv...', '-> Upgrading VS Code extensions...' -join "`n")
    }
}

Describe 'dot-venv' {
    BeforeAll {
        function New-FakeVenv {
            New-Item -ItemType Directory .venv\Scripts -Force | Out-Null
            Set-Content .venv\Scripts\Activate.ps1 "`$log.Add('sourced .venv\Scripts\Activate.ps1'); `$env:VIRTUAL_ENV = '$((Get-Location).Path)\.venv'"
        }
    }

    BeforeEach {
        $log = [System.Collections.Generic.List[string]]::new()
        $work = (New-Item -ItemType Directory -Force (Join-Path (Join-Path $TestDrive ([guid]::NewGuid())) 'work')).FullName
        Push-Location $work
        $script:savedVirtualEnv = $env:VIRTUAL_ENV
        $env:VIRTUAL_ENV = $null
        Mock python { $log.Add("python $args"); New-FakeVenv; $global:LASTEXITCODE = 0 }
        Mock .venv\Scripts\python.exe { $log.Add(".venv\Scripts\python.exe $args"); $global:LASTEXITCODE = 0 }
    }

    AfterEach {
        $env:VIRTUAL_ENV = $script:savedVirtualEnv
        Pop-Location
    }

    It 'creates .venv in the current folder' {
        Mock python { $log.Add("$((Get-Location).Path): python $args"); New-FakeVenv; $global:LASTEXITCODE = 0 }
        dot-venv 6>$null
        $log[0] | Should -BeExactly "$work`: python -m venv .venv"
    }

    It 'creates .venv with python -m venv .venv' {
        dot-venv 6>$null
        Should -Invoke python -Times 1 -Exactly -ParameterFilter { "$args" -ceq '-m venv .venv' }
    }

    It 'prints Failed to create virtual environment. when creating it fails' {
        Mock python { New-FakeVenv; $global:LASTEXITCODE = 1 }
        $output = dot-venv 6>&1 | ForEach-Object { "$_" }
        $output[1] | Should -BeExactly 'Failed to create virtual environment.'
    }

    It 'does not upgrade pip when creating it fails' {
        Mock python { New-FakeVenv; $global:LASTEXITCODE = 1 }
        dot-venv 6>$null
        Should -Invoke .venv\Scripts\python.exe -Times 0 -Exactly -ParameterFilter { "$args" -eq '-m pip install --upgrade pip --quiet' }
    }

    It 'does not install packages when creating it fails' {
        Mock python { New-FakeVenv; $global:LASTEXITCODE = 1 }
        Set-Content requirements.txt ''
        dot-venv 6>$null
        Should -Invoke .venv\Scripts\python.exe -Times 0 -Exactly -ParameterFilter { "$args" -eq '-m pip install -r requirements.txt' }
    }

    It 'does not activate when creating it fails' {
        Mock python { New-FakeVenv; $global:LASTEXITCODE = 1 }
        dot-venv 6>$null
        $env:VIRTUAL_ENV | Should -BeNullOrEmpty
    }

    It 'uses .venv\Scripts\python.exe' {
        Set-Content requirements.txt ''
        dot-venv 6>$null
        Should -Invoke .venv\Scripts\python.exe -Times 2 -Exactly -ParameterFilter { $args[0] -ceq '-m' -and $args[1] -ceq 'pip' }
    }

    It 'upgrades pip quietly with the .venv Python' {
        dot-venv 6>$null
        Should -Invoke .venv\Scripts\python.exe -Times 1 -Exactly -ParameterFilter { "$args" -ceq '-m pip install --upgrade pip --quiet' }
    }

    It 'installs requirements.txt with the .venv Python when it exists' {
        Set-Content requirements.txt ''
        dot-venv 6>$null
        Should -Invoke .venv\Scripts\python.exe -Times 1 -Exactly -ParameterFilter { "$args" -ceq '-m pip install -r requirements.txt' }
    }

    It "prints No requirements.txt found. Skipping package installation. when it doesn't exist" {
        $output = dot-venv 6>&1 | ForEach-Object { "$_" }
        $output[2] | Should -BeExactly '-> No requirements.txt found. Skipping package installation.'
    }

    It "does not install packages when requirements.txt doesn't exist" {
        dot-venv 6>$null
        Should -Invoke .venv\Scripts\python.exe -Times 0 -Exactly -ParameterFilter { "$args" -eq '-m pip install -r requirements.txt' }
    }

    It 'activates .venv in the calling shell, so it stays active after the function returns' {
        dot-venv 6>$null
        $env:VIRTUAL_ENV | Should -Be "$work\.venv"
    }

    It 'activates with .venv\Scripts\Activate.ps1' {
        dot-venv 6>$null
        $log[-1] | Should -BeExactly 'sourced .venv\Scripts\Activate.ps1'
    }

    It 'prints the step messages in order' {
        Set-Content requirements.txt ''
        $output = dot-venv 6>&1 | ForEach-Object { "$_" }
        ($output -join "`n") | Should -BeExactly ('-> Creating virtual environment (.venv)...', '-> Upgrading pip...', '-> Installing dependencies from requirements.txt...', '-> Activating virtual environment...' -join "`n")
    }
}
