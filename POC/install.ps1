# The installer moved to the repository root in Skilleto 0.4.0:
#
#   irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1 | iex
#
# This stub runs it, with the same SKILLETO_* variables, and will be removed
# in a later version.
& {
    $url = 'https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1'
    Write-Host "skilleto: the installer moved to $url"
    Invoke-Expression (Invoke-RestMethod -UseBasicParsing -Uri $url)
}
