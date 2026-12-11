param(
    [Parameter(Mandatory)][int]$GameId,
    [Parameter(Mandatory)][int]$OwnerId,
    [Parameter(Mandatory)][string]$Work,
    [ValidateRange(0,86400)][int]$DurationSeconds = 0
)
$ErrorActionPreference = 'Stop'
$collector = Join-Path $PSScriptRoot 'PresentMon-2.6.1-x64.exe'
$session = 'Comparativo-' + [guid]::NewGuid().ToString('N')
$recording = $null
try {
    $owner = Get-Process -Id $OwnerId
    $game = Get-Process -Id $GameId
    $csv = Join-Path $Work 'frames.csv'
    $options = @('--process_id', "$GameId", '--session_name', $session,
        '--terminate_on_proc_exit', '--no_console_stats', '--v1_metrics',
        '--output_file', ('"' + $csv + '"'))
    if ($DurationSeconds -gt 0) {
        $options += @('--timed', "$DurationSeconds", '--terminate_after_timed')
    }
    $recording = Start-Process -FilePath $collector -ArgumentList $options -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $Work 'presentmon.log') `
        -RedirectStandardError (Join-Path $Work 'presentmon-errors.log')
    [IO.File]::WriteAllText((Join-Path $Work 'ready'), 'ok')
    while (!$recording.WaitForExit(100)) {
        if ($owner.HasExited -or (Test-Path -LiteralPath (Join-Path $Work 'stop'))) {
            # Close the ETW session so PresentMon drains and flushes its CSV.
            $deadline = [datetime]::UtcNow.AddSeconds(12)
            do {
                $stopper = Start-Process -FilePath $collector -ArgumentList @('--session_name', $session,
                    '--terminate_existing_session') -WindowStyle Hidden -PassThru
                $null = $stopper.WaitForExit(1500)
                if ($recording.WaitForExit(400)) { break }
            } while ([datetime]::UtcNow -lt $deadline)
            if (!$recording.HasExited) { throw 'O PresentMon demorou para encerrar. Consulte os logs da captura.' }
            break
        }
    }
    if ($recording.ExitCode -ne 0 -and !(Test-Path -LiteralPath $csv)) {
        throw "PresentMon retornou $($recording.ExitCode). Consulte presentmon-errors.log na pasta da captura."
    }
    [IO.File]::WriteAllText((Join-Path $Work 'done'), 'ok')
} catch {
    [IO.File]::WriteAllText((Join-Path $Work 'failure'), $_.Exception.Message)
    exit 1
} finally {
    if ($null -ne $recording -and !$recording.HasExited) { $recording.Kill() }
}
