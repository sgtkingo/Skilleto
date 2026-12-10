# Skilleto PoC installer for Windows PowerShell 5.1 and PowerShell 7.
#
#   irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/POC/install.ps1 | iex
#
# Copies the skill into the project in the current directory. It needs no npm,
# makes no global changes and never overwrites.
#
#   $env:SKILLETO_HOST  claude (default), codex or both
#   $env:SKILLETO_REF   branch, tag or commit to install (default: main)

# A script block keeps variables and error settings out of the caller's session,
# and errors are thrown instead of `exit`, which would close a shell run via iex.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'

    $repo = 'sgtkingo/Skilleto'
    $ref = if ($env:SKILLETO_REF) { $env:SKILLETO_REF } else { 'main' }
    $agent = if ($env:SKILLETO_HOST) { $env:SKILLETO_HOST } else { 'claude' }

    $targets = switch ($agent) {
        'claude' { @('.claude\skills\skilleto') }
        'codex' { @('.agents\skills\skilleto') }
        'both' { @('.claude\skills\skilleto', '.agents\skills\skilleto') }
        default { throw 'skilleto: SKILLETO_HOST must be claude, codex or both' }
    }

    # Check every target before changing anything.
    $project = (Get-Location).Path
    foreach ($target in $targets) {
        if (Test-Path -LiteralPath $target) {
            throw "skilleto: $(Join-Path $project $target) already exists; inspect it before installing."
        }
    }

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('skilleto-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        # Windows PowerShell 5.1 may not offer TLS 1.2 by default.
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $archive = Join-Path $tmp 'skilleto.zip'
        Invoke-WebRequest -UseBasicParsing -Uri "https://codeload.github.com/$repo/zip/$ref" -OutFile $archive
        Expand-Archive -LiteralPath $archive -DestinationPath $tmp

        $source = Get-ChildItem -LiteralPath $tmp -Directory |
            ForEach-Object { Join-Path $_.FullName 'POC\skills\skilleto' } |
            Where-Object { Test-Path -LiteralPath (Join-Path $_ 'SKILL.md') } |
            Select-Object -First 1
        if (-not $source) {
            throw "skilleto: the archive for '$ref' does not contain POC/skills/skilleto"
        }

        foreach ($target in $targets) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -Recurse -LiteralPath $source -Destination $target
            Write-Host "skilleto: installed into $(Join-Path $project $target)"
        }
        Write-Host 'skilleto: start a new agent session, then say: Use Skilleto.'
    }
    finally {
        Remove-Item -Recurse -Force -LiteralPath $tmp -ErrorAction SilentlyContinue
    }
}
