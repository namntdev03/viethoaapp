param([int]$MaxSeconds = 80, [int]$WaitForStart = 180)
# Kills deadspace2 MaxSeconds after it first appears (so a hung/black-screen game can never force a reboot).
$log = 'D:\viethoagame\work\ds2_watchdog.log'
"[$(Get-Date -Format s)] watchdog started (max $MaxSeconds s)" | Out-File $log -Encoding utf8
$deadline = (Get-Date).AddSeconds($WaitForStart)
$first = $null
while ((Get-Date) -lt $deadline) {
    $p = Get-Process -Name deadspace2 -ErrorAction SilentlyContinue
    if ($p -and -not $first) { $first = Get-Date; "[$(Get-Date -Format s)] game seen" | Out-File $log -Append -Encoding utf8 }
    if ($first -and ((Get-Date) - $first).TotalSeconds -ge $MaxSeconds) {
        Get-Process -Name deadspace2 -ErrorAction SilentlyContinue | Stop-Process -Force
        "[$(Get-Date -Format s)] killed game after $MaxSeconds s" | Out-File $log -Append -Encoding utf8
        exit 0
    }
    Start-Sleep -Milliseconds 500
}
"[$(Get-Date -Format s)] game never appeared, exiting" | Out-File $log -Append -Encoding utf8
