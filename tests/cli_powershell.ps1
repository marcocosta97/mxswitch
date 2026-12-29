# Load the real functions without the native HID type or the entry point.
$ErrorActionPreference = 'Stop'
$env:MXSWITCH_TEST = '1'
$sourcePath = Join-Path $PSScriptRoot '../windows/mxswitch.ps1'
. $sourcePath
$source = Get-Content -LiteralPath $sourcePath -Raw
$guard = 'if (-not $env:MXSWITCH_TEST) {'
$start = $source.LastIndexOf($guard)
if ($start -le $source.IndexOf($guard)) { throw 'Unexpected CLI guard' }
# Keep the script parameter binder and the complete guarded CLI body.
$paramBlock = [scriptblock]::Create($source).Ast.ParamBlock.Extent.Text
$body = $source.Substring($start + $guard.Length)
$cli = [scriptblock]::Create($paramBlock + "`n" + $body.Substring(0, $body.LastIndexOf('}')))

function Get-MxInterfaces {
    [pscustomobject]@{Path='synthetic'; Product='Receiver'; UsagePage=65280
                      Usage=1; Pid=1; InLen=20; OutLen=20}
}
function Start-Sleep { param($Milliseconds) }
function Open-MxDevice {
    [IO.File]::WriteAllText($env:MX_OPEN, '')
    $dev = [pscustomobject]@{Reply=$null; Switched=@{}}
    $dev | Add-Member ScriptMethod Close {}
    $dev | Add-Member ScriptMethod Read { param($Timeout) return ,$this.Reply }
    $dev | Add-Member ScriptMethod Write {
        param($frame)
        $slot = [int]$frame[1]
        $fn = $frame[3] -shr 4
        if ($frame[2] -eq 10 -and $fn -eq 1) {
            [IO.File]::AppendAllText($env:MX_LOG, "$slot`:$($frame[4])`n")
            if ($env:MX_FAIL.Contains("$slot")) { return $false }
            $this.Switched[$slot] = $frame[4]
            return $true
        }
        $key = 'MX_{0}_{1}_{2}_{3}_{4}' -f $slot,$frame[2],$fn,$frame[4],$frame[5]
        $hex = [Environment]::GetEnvironmentVariable($key)
        if (!$hex) { return $false }
        $this.Reply = [byte[]]$frame.Clone()
        for ($i = 0; $i -lt 16; $i++) {
            $this.Reply[4+$i] = [Convert]::ToByte($hex.Substring(2*$i,2),16)
        }
        if ($frame[2] -eq 10 -and $this.Switched.ContainsKey($slot)) {
            $this.Reply[5] = $this.Switched[$slot]
        }
        return $true
    }
    return $dev
}

$options = @{NoCache=$true; Config=$env:MX_CONFIG}
(ConvertFrom-Json $env:MX_OPTIONS).PSObject.Properties | ForEach-Object {
    $options[$_.Name] = $_.Value
}
& $cli @options
exit $LASTEXITCODE
