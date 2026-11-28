Add-Type @"
using System; using System.Runtime.InteropServices;
public class SW { [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r); [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y); [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint dx,uint dy,uint d,UIntPtr e); [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h); [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); public struct RECT { public int L,T,R,B; } }
"@
$p = Get-Process | Where-Object { $_.ProcessName -match '^pythonw?$' -and $_.MainWindowTitle -match 'VietHoa' } | Select-Object -First 1; $h = $p.MainWindowHandle
function Get-Rect { $r = New-Object SW+RECT; [SW]::GetWindowRect($h, [ref]$r) | Out-Null; $r }
function Click($x, $y) { [SW]::SetCursorPos($x, $y) | Out-Null; Start-Sleep -Milliseconds 250; [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 900 }
[SW]::SetForegroundWindow($h) | Out-Null; Start-Sleep 1
$r = Get-Rect; "start: $($r.L),$($r.T),$($r.R),$($r.B)"
Click ($r.R - 76) ($r.T + 26);  $r = Get-Rect; "after max click: $($r.L),$($r.T),$($r.R),$($r.B) zoomed=$([SW]::IsZoomed($h))"
$r = Get-Rect; Click ($r.R - 76) ($r.T + 26); $r = Get-Rect; "after 2nd click: $($r.L),$($r.T),$($r.R),$($r.B) zoomed=$([SW]::IsZoomed($h))"
# double click the title area
$r = Get-Rect; $x = $r.L + 500; $y = $r.T + 26; [SW]::SetCursorPos($x,$y) | Out-Null; Start-Sleep -Milliseconds 200; foreach ($i in 1..2) { [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 90 }; Start-Sleep 1
$r = Get-Rect; "after dblclick: $($r.L),$($r.T),$($r.R),$($r.B) zoomed=$([SW]::IsZoomed($h))"
if ([SW]::IsZoomed($h)) { $x = $r.L + 500; [SW]::SetCursorPos($x,$y) | Out-Null; foreach ($i in 1..2) { [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 90 }; Start-Sleep 1; $r = Get-Rect; "restored by dblclick: $($r.L),$($r.T),$($r.R),$($r.B)" }
# drag title bar to move by (+60,+40)
$r = Get-Rect; $x = $r.L + 600; $y = $r.T + 26; [SW]::SetCursorPos($x,$y) | Out-Null; Start-Sleep -Milliseconds 300; [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200
foreach ($i in 1..6) { [SW]::SetCursorPos($x + 10*$i, $y + 7*$i) | Out-Null; Start-Sleep -Milliseconds 50 }; [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 500
$r2 = Get-Rect; "after drag move: $($r2.L),$($r2.T) (was $($r.L),$($r.T))"
# resize bottom-right corner by (+80,+60)
$r = Get-Rect; $x = $r.R - 2; $y = $r.B - 2; [SW]::SetCursorPos($x,$y) | Out-Null; Start-Sleep -Milliseconds 300; [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200
foreach ($i in 1..8) { [SW]::SetCursorPos($x + 10*$i, $y + 7*$i) | Out-Null; Start-Sleep -Milliseconds 50 }; [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 500
$r2 = Get-Rect; "after resize: size $($r2.R-$r2.L)x$($r2.B-$r2.T) (was $($r.R-$r.L)x$($r.B-$r.T))"
# minimize
$r = Get-Rect; Click ($r.R - 122) ($r.T + 26); "minimized=$([SW]::IsIconic($h))"; [SW]::ShowWindow($h, 9) | Out-Null; Start-Sleep 1; "restored=$(-not [SW]::IsIconic($h))"

