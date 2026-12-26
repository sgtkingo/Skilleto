# Skilleto installer and updater for Windows PowerShell 5.1 and PowerShell 7.
#
#   irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1 | iex
#
# Installs the skill for the current user, so that every project can use it,
# or with SKILLETO_SCOPE=project into the current directory only. No npm.
# Updates only on request and never replaces a locally changed skill without
# SKILLETO_FORCE=1, which keeps a backup.
#
#   $env:SKILLETO_HOST    claude (default), codex or both
#   $env:SKILLETO_SCOPE   Skilleto itself only: global (default) or project
#   $env:SKILLETO_UPDATE  1 updates an existing install; check only reports
#   $env:SKILLETO_FORCE   1 replaces a changed or untracked install after a backup
#   $env:SKILLETO_REF     branch, tag or commit to install (default: main); 0.4.0 or later
#   $env:SKILLETO_SOURCE  local checkout or skill directory, instead of downloading
#   $env:SKILLETO_SECURITY  none (default), skillspector or guard (installs and enables Guard on POSIX)
#   .\install.ps1 -WithSkillSpector

# A script block keeps variables and error settings out of the caller's session,
# and errors are thrown instead of `exit`, which would close a shell run via iex.
& {
    [CmdletBinding()]
    param([switch]$WithGuard, [switch]$WithSkillSpector)

    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'

    $repo = 'sgtkingo/Skilleto'
    $ref = if ($env:SKILLETO_REF) { $env:SKILLETO_REF } else { 'main' }
    $manifest = '.skilleto-sha256'

    $scope = if ($env:SKILLETO_SCOPE) { $env:SKILLETO_SCOPE } else { 'global' }
    $base = switch ($scope) {
        'project' { (Get-Location).Path }
        'global' { $HOME }
        default { throw 'skilleto: SKILLETO_SCOPE must be project or global' }
    }
    $roots = switch ($(if ($env:SKILLETO_HOST) { $env:SKILLETO_HOST } else { 'claude' })) {
        'claude' { @('.claude') }
        'codex' { @('.agents') }
        'both' { @('.claude', '.agents') }
        default { throw 'skilleto: SKILLETO_HOST must be claude, codex or both' }
    }
    $mode = switch ("$env:SKILLETO_UPDATE") {
        '' { 'install' }
        '0' { 'install' }
        '1' { 'update' }
        'check' { 'check' }
        default { throw 'skilleto: SKILLETO_UPDATE must be 1 or check' }
    }
    $force = $env:SKILLETO_FORCE -eq '1'
    $security = if ($env:SKILLETO_SECURITY) { $env:SKILLETO_SECURITY.ToLowerInvariant() } else { 'none' }
    if (($WithGuard -and $WithSkillSpector) -or (($WithGuard -or $WithSkillSpector) -and $security -ne 'none')) {
        throw 'skilleto: select one security option'
    }
    if ($WithGuard) { $security = 'guard' }
    if ($WithSkillSpector) { $security = 'skillspector' }
    if ($security -notin 'none', 'guard', 'skillspector') {
        throw 'skilleto: SKILLETO_SECURITY must be none, guard or skillspector'
    }
    if ($security -ne 'none') {
        if ($scope -eq 'project') { throw 'skilleto: security tools are user-wide; use global scope for setup' }
        $nativeWindows = [Environment]::OSVersion.Platform -eq 'Win32NT'
        if ($nativeWindows -and $security -eq 'guard') {
            throw 'skilleto: Guard 0.1.3 needs Linux, macOS or WSL. For native Windows use -WithSkillSpector.'
        }
        $pythonName = if ($nativeWindows) { 'python' } else { 'python3.12' }
        $pythonPath = (Get-Command -Name $pythonName -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    }

    function Get-Target($root) { Join-Path (Join-Path (Join-Path $base $root) 'skills') 'skilleto' }

    # "<sha256>  <relative path>" for every file of a skill directory, ordinally sorted.
    function Get-Listing($dir) {
        $full = (Resolve-Path -LiteralPath $dir).ProviderPath.TrimEnd('\', '/')
        [string[]]$lines = @(Get-ChildItem -LiteralPath $full -Recurse -File -Force |
            Where-Object { $_.Name -ne $manifest } |
            ForEach-Object {
                $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLowerInvariant()
                $hash + '  ' + $_.FullName.Substring($full.Length + 1).Replace('\', '/')
            })
        [Array]::Sort($lines, [StringComparer]::Ordinal)
        return , $lines
    }
    function Read-Manifest($dir) {
        [string[]]$lines = @(Get-Content -LiteralPath (Join-Path $dir $manifest) | Where-Object { $_ })
        [Array]::Sort($lines, [StringComparer]::Ordinal)
        return , $lines
    }
    function Test-Same($a, $b) { ($a -join "`n") -ceq ($b -join "`n") }
    function Get-SkillVersion($dir) {
        $file = Join-Path $dir 'SKILL.md'
        if (-not (Test-Path -LiteralPath $file)) { return $null }
        $match = Select-String -LiteralPath $file -Pattern '^  version: *"?([^"]*?)"? *$' | Select-Object -First 1
        if ($match) { $match.Matches[0].Groups[1].Value } else { $null }
    }
    # Files that differ between two listings, one line per file.
    function Get-Changes($old, $new) {
        $before = @{}
        foreach ($line in $old) { $before[$line.Substring(66)] = $line.Substring(0, 64) }
        foreach ($line in $new) {
            $path = $line.Substring(66)
            if (-not $before.ContainsKey($path)) { "    added    $path" }
            elseif ($before[$path] -ne $line.Substring(0, 64)) { "    changed  $path" }
            $before.Remove($path)
        }
        foreach ($path in $before.Keys) { "    removed  $path" }
    }
    function Get-SortedChanges($old, $new) { Get-Changes $old $new | Sort-Object { $_.Substring(13) } }
    function Write-Manifest($dir, $lines) {
        [IO.File]::WriteAllText((Join-Path $dir $manifest), (($lines -join "`n") + "`n"))
    }

    if ($scope -eq 'global') { Write-Host 'skilleto: Using global scope for Skilleto (all your projects).' }
    else { Write-Host "skilleto: Using project scope for Skilleto ($base only)." }
    Write-Host 'skilleto: Skills it installs stay in the active project only.'

    # 1. Check every target before downloading or changing anything.
    $current = @{}
    $untracked = @()
    foreach ($root in $roots) {
        $target = Get-Target $root
        if (-not (Test-Path -LiteralPath $target)) { continue }
        if ((Get-Item -LiteralPath $target -Force).LinkType) {
            throw "skilleto: $target is a link; update it with the tool that created it."
        }
        if ($mode -eq 'install') {
            throw "skilleto: $target already exists. To update it, run again with `$env:SKILLETO_UPDATE='1'."
        }
        $current[$root] = Get-Listing $target
        if (-not (Test-Path -LiteralPath (Join-Path $target $manifest))) {
            # Decided after the download: a copy identical to the new version is safe.
            $untracked += , $root
            continue
        }
        $recorded = Read-Manifest $target
        if (Test-Same $recorded $current[$root]) { continue }
        $reason = "it was changed after installation:`n" + ((Get-SortedChanges $recorded $current[$root]) -join "`n")
        if ($force) {
            Write-Host "skilleto: ${target}: $reason"
            Write-Host 'skilleto: SKILLETO_FORCE=1 is set: it will be replaced after a backup.'
        }
        elseif ($mode -eq 'check') { Write-Host "skilleto: ${target}: $reason" }
        else {
            throw "skilleto: $target is not updated because $reason`nTo replace it anyway, after a backup, run again with `$env:SKILLETO_FORCE='1'."
        }
    }

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('skilleto-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        # 2. Get the new version.
        if ($env:SKILLETO_SOURCE) {
            $source = @(
                (Join-Path (Join-Path $env:SKILLETO_SOURCE 'skills') 'skilleto'),
                $env:SKILLETO_SOURCE
            ) | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'SKILL.md') } | Select-Object -First 1
            if (-not $source) { throw "skilleto: no skill found in $env:SKILLETO_SOURCE" }
            $origin = $env:SKILLETO_SOURCE
        }
        else {
            # Windows PowerShell 5.1 may not offer TLS 1.2 by default.
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            $archive = Join-Path $tmp 'skilleto.zip'
            try { Invoke-WebRequest -UseBasicParsing -Uri "https://codeload.github.com/$repo/zip/$ref" -OutFile $archive }
            catch { throw "skilleto: cannot download '$ref' from github.com/$repo" }
            Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $tmp 'archive')
            $source = Get-ChildItem -LiteralPath (Join-Path $tmp 'archive') -Directory |
                ForEach-Object { Join-Path $_.FullName 'skills\skilleto' } |
                Where-Object { Test-Path -LiteralPath (Join-Path $_ 'SKILL.md') } |
                Select-Object -First 1
            if (-not $source) {
                throw ("skilleto: the archive for '$ref' does not contain skills/skilleto.`n" +
                    "Versions before 0.4.0 keep it in POC/; install them with the installer from that version:`n" +
                    "  `$env:SKILLETO_REF='$ref'; irm https://raw.githubusercontent.com/$repo/$ref/POC/install.ps1 | iex")
            }
            $origin = "github.com/$repo at $ref"
        }
        $newListing = Get-Listing $source
        if (-not ($newListing | Where-Object { $_.EndsWith('  SKILL.md') })) {
            throw "skilleto: cannot list the skill's files in $source"
        }
        $new = Get-SkillVersion $source
        if (-not $new) { $new = 'unknown' }

        foreach ($root in $untracked) {
            if (Test-Same $current[$root] $newListing) { continue }
            $target = Get-Target $root
            $reason = 'it has no install manifest and differs from the new version, so local changes cannot be ruled out'
            if ($force) {
                Write-Host "skilleto: ${target}: $reason"
                Write-Host 'skilleto: SKILLETO_FORCE=1 is set: it will be replaced after a backup.'
            }
            elseif ($mode -eq 'check') { Write-Host "skilleto: ${target}: $reason" }
            else {
                throw "skilleto: $target is not updated because $reason.`nTo replace it anyway, after a backup, run again with `$env:SKILLETO_FORCE='1'."
            }
        }

        function Install-To($target) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -Recurse -LiteralPath $source -Destination $target
            Write-Manifest $target $newListing
        }

        if ($security -ne 'none') {
            $helper = Join-Path $tmp 'install_security.py'
            Copy-Item -LiteralPath (Join-Path $source '../../tools/install_security.py') -Destination $helper
            if ((Get-FileHash -LiteralPath $helper -Algorithm SHA256).Hash -ne 'c67c99d1fb2562fbfd9dd9245e80005b59924a21ae42e4f058b60dca2aa24303') {
                throw 'skilleto: security setup checksum mismatch; use the installer from the matching revision'
            }
            $setupArgs = @('-I', $helper, $security)
            if ($mode -eq 'check') { $setupArgs += '--check' }
            & $pythonPath @setupArgs
            if ($LASTEXITCODE -ne 0) { throw 'skilleto: security setup failed' }
        }

        # 3. Install or update each target.
        $changed = $false
        foreach ($root in $roots) {
            $target = Get-Target $root
            if (-not (Test-Path -LiteralPath $target)) {
                if ($mode -eq 'check') { Write-Host "skilleto: ${target}: not installed; version $new is available." }
                else {
                    Install-To $target
                    Write-Host "skilleto: installed version $new into $target"
                    $changed = $true
                }
                continue
            }
            $old = Get-SkillVersion $target
            if (-not $old) { $old = 'unknown' }
            if (Test-Same $current[$root] $newListing) {
                if (-not (Test-Path -LiteralPath (Join-Path $target $manifest)) -and $mode -ne 'check') {
                    Write-Manifest $target $newListing
                    Write-Host "skilleto: $target is up to date (version $old); its checksums are now recorded."
                }
                else { Write-Host "skilleto: $target is up to date (version $old)." }
                continue
            }
            Write-Host "skilleto: ${target}: version $old -> $new from $origin"
            Get-SortedChanges $current[$root] $newListing | ForEach-Object { Write-Host $_ }
            if ($mode -eq 'check') { continue }
            $backups = Join-Path (Join-Path $base $root) 'skilleto-backups'
            $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
            $backup = Join-Path $backups $stamp
            $suffix = 1
            while (Test-Path -LiteralPath (Join-Path $backup 'skilleto')) {
                $suffix++
                $backup = Join-Path $backups "$stamp-$suffix"
            }
            New-Item -ItemType Directory -Force -Path $backup | Out-Null
            Move-Item -LiteralPath $target -Destination (Join-Path $backup 'skilleto')
            try { Install-To $target }
            catch {
                if (Test-Path -LiteralPath $target) { Remove-Item -Recurse -Force -LiteralPath $target }
                Move-Item -LiteralPath (Join-Path $backup 'skilleto') -Destination $target
                throw "skilleto: update of $target failed; the previous version was restored."
            }
            Write-Host "skilleto: updated $target; the previous version is in $(Join-Path $backup 'skilleto')"
            $changed = $true
        }

        # Two copies of the same skill can shadow each other.
        $other = if ($base -eq $HOME) { (Get-Location).Path } else { $HOME }
        if ($other -ne $base) {
            foreach ($root in $roots) {
                $copy = Join-Path (Join-Path (Join-Path $other $root) 'skills') 'skilleto'
                if (Test-Path -LiteralPath $copy) { Write-Host "skilleto: note: $copy also exists; the agent may use either copy." }
            }
        }
        if ($changed) { Write-Host 'skilleto: start a new agent session, then say: Use Skilleto.' }
    }
    finally {
        Remove-Item -Recurse -Force -LiteralPath $tmp -ErrorAction SilentlyContinue
    }
} @args
