$ErrorActionPreference = 'Stop'
$env:GOODREADS_EXPORT_DATA_DIR = {{DATA_DIR}}
$LogDir = {{LOG_DIR}}
$LogFile = Join-Path $LogDir "goodreads-export-$(Get-Date -Format 'yyyy-MM-dd').log"
[System.IO.Directory]::CreateDirectory($LogDir) | Out-Null

Get-ChildItem -LiteralPath $LogDir -Filter 'goodreads-export-*.log' |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } |
    Remove-Item -Force -ErrorAction SilentlyContinue

$Result = 1
try {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===== goodreads-export sync" |
        Out-File -LiteralPath $LogFile -Append -Encoding utf8
    $Executable = Get-Item -LiteralPath {{EXECUTABLE}}
    $ErrorActionPreference = 'Continue'
    $LASTEXITCODE = 1
    & $Executable.FullName sync --scheduled 2>&1 |
        Out-File -LiteralPath $LogFile -Append -Encoding utf8
    $Result = $LASTEXITCODE
} catch {
    $_ | Out-File -LiteralPath $LogFile -Append -Encoding utf8
} finally {
    "===== RESULT: exit $Result" | Out-File -LiteralPath $LogFile -Append -Encoding utf8
}
exit $Result
