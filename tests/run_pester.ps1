# CI loads the same downloaded module in both Windows shells.
param([string]$ModuleRoot)
$ErrorActionPreference = 'Stop'
if ($ModuleRoot) {
    Import-Module (Join-Path $ModuleRoot 'Pester/5.7.1/Pester.psd1') -Force
} else {
    Import-Module Pester -MinimumVersion 5.0
}
$result = Invoke-Pester -Path (Join-Path $PSScriptRoot 'test_powershell.ps1') -PassThru
if ($result.Result -ne 'Passed' -or $result.PassedCount -eq 0 -or
    $result.FailedCount -or $result.FailedContainersCount -or $result.FailedBlocksCount) {
    throw 'Pester did not complete successfully.'
}
