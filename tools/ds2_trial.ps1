param([string]$Font = "", [string]$Lh2 = "", [int]$Observe = 45, [string]$Shot = "D:\viethoagame\work\trial.png", [string]$Clicks = "", [string]$Keys = "", [string]$RClicks = "", [int]$Repeat = 1, [string]$Plan = "")
# One safe trial: apply patches (journalled) -> launch -> observe -> kill -> ALWAYS restore + verify MD5.
$py = 'D:\viethoagame\.venv\Scripts\python.exe'; $dat = 'D:\Steam\steamapps\common\Dead Space 2\DS2DAT0.DAT'
$orig = '55809FF163BFE9334BEC26BECBC85857'; Set-Location D:\viethoagame
Remove-Item work\ds2_journal_618.json, work\ds2_journal_1796.json -ErrorAction SilentlyContinue
Start-Sleep 8        # let Steam finish tearing down the previous run
try {
  if ($Font) { & $py -X utf8 -W ignore -I tools\ds2_apply2.py 618 $Font work\ds2_journal_618.json }
  if ($Lh2)  { & $py -X utf8 -W ignore -I tools\ds2_apply2.py 1796 $Lh2 work\ds2_journal_1796.json }
  Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','D:\viethoagame\tools\ds2_watchdog.ps1','-MaxSeconds',($Observe+110) -WindowStyle Hidden
  Start-Sleep 2; Start-Process 'steam://rungameid/47780'
  $t0 = Get-Date; $seen = $false; $alive = $true; $lastup = $null
  while (((Get-Date) - $t0).TotalSeconds -lt ($Observe + 40)) {
    $p = Get-Process deadspace2 -ErrorAction SilentlyContinue
    if ($p) { $lastup = Get-Date; if (-not $seen) { $seen = $true; $tseen = Get-Date } elseif (((Get-Date) - $tseen).TotalSeconds -ge $Observe) { break } }
    elseif ($seen -and ((Get-Date) - $lastup).TotalSeconds -ge 10) { $alive = $false; break }   # a launcher->game hand-over gap is shorter than this
    Start-Sleep -Milliseconds 500
  }
  if ($seen -and $alive) {
    "RESULT: game alive after $Observe s"
    if ($Plan) {
      # Plan: "|"-separated steps:  wN = sleep N s | rX,Y = relative-mouse click | kHH = key (hex vk) | s = screenshot only
      $i = 0
      foreach ($st in ($Plan -split '\|')) {
        if ($st -match '^w(\d+)$') { Start-Sleep ([int]$Matches[1]); continue }
        $i++; $a = @('-NoProfile','-File','tools\act_game.ps1','-wait','3','-shot',($Shot -replace '\.png$', "_$i.png"))
        if ($st -match '^r(.+)$') { $a += @('-rclicks',$Matches[1]) } elseif ($st -match '^k(.+)$') { $a += @('-keys',$Matches[1]) }
        powershell @a
      }
    } else {
    1..$Repeat | ForEach-Object {
      $a = @('-NoProfile','-File','tools\act_game.ps1','-wait','4','-shot',($Shot -replace '\.png$', "_$_.png"))
      if ($Clicks) { $a += @('-clicks',$Clicks) }; if ($Keys) { $a += @('-keys',$Keys) }; if ($RClicks) { $a += @('-rclicks',$RClicks) }
      powershell @a
    } }
  } elseif ($seen) {
    "RESULT: game CRASHED/EXITED after $([int]((Get-Date)-$tseen).TotalSeconds) s"
    Start-Sleep 4
    Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$t0} -ErrorAction SilentlyContinue | Where-Object { $_.Id -eq 1000 -and $_.Message -match 'deadspace2' } | ForEach-Object { "  WER: " + (($_.Message -split "`n" | Select-String 'Exception code|Fault offset') -join ' | ') }
  } else { "RESULT: game never started" }
} finally {
  Get-Process deadspace2 -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep 2
  foreach ($j in 'work\ds2_journal_1796.json','work\ds2_journal_618.json') { if (Test-Path $j) { & $py -X utf8 -W ignore -I -c "import sys; sys.path.insert(0,'tools'); import ds2lib; ds2lib.restore_from_journal(sys.argv[1])" $j } }
  $h = (Get-FileHash $dat -Algorithm MD5).Hash
  "DAT restored: $($h -eq $orig) ($h)"
}
