param([string]$Step, [string]$Out = "", [int]$X = 0, [int]$Y = 0)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class SW { [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r); [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y); [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint dx,uint dy,uint d,UIntPtr e); [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h); [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c); [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x,int y,int w,int hh, uint f); public struct RECT { public int L,T,R,B; } }
"@
Add-Type -AssemblyName System.Drawing
$p = Get-Process | Where-Object { $_.ProcessName -match '^pythonw?$' -and $_.MainWindowTitle -match 'VietHoa' } | Select-Object -First 1; $h = $p.MainWindowHandle
function Get-Rect { $r = New-Object SW+RECT; [SW]::GetWindowRect($h, [ref]$r) | Out-Null; $r }
function Do-Click($x, $y, $n=1) { [SW]::SetCursorPos($x, $y) | Out-Null; Start-Sleep -Milliseconds 250; 1..$n | ForEach-Object { [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 60 }; Start-Sleep -Milliseconds 900 }
function Do-Drag($x,$y,$dx,$dy) { [SW]::SetCursorPos($x,$y) | Out-Null; Start-Sleep -Milliseconds 300; [SW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200; 1..8 | ForEach-Object { [SW]::SetCursorPos($x+[int]($dx*$_/8), $y+[int]($dy*$_/8)) | Out-Null; Start-Sleep -Milliseconds 60 }; [SW]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 600 }
if ([SW]::IsIconic($h)) { [SW]::ShowWindow($h, 9) | Out-Null; Start-Sleep -Milliseconds 800 }
[SW]::SetWindowPos($h, [IntPtr](-1), 0,0,0,0, 0x43) | Out-Null; Start-Sleep -Milliseconds 500
$r = Get-Rect
switch ($Step) {
  'max'      { Do-Click ($r.R - 76) ($r.T + 26) }
  'dbl'      { Do-Click ($r.L + 500) ($r.T + 26) 2 }
  'dragmove' { Do-Drag ($r.L + 600) ($r.T + 26) 60 40 }
  'resize'   { Do-Drag ($r.R - 2) ($r.B - 2) -80 -60 }
  'resizeL'  { Do-Drag ($r.L + 1) ($r.T + 300) 50 0 }
  'rel'      { Do-Click ($r.L + $X) ($r.T + $Y) }
  'close'    { Do-Click ($r.R - 30) ($r.T + 26) }
  'min'      { Do-Click ($r.R - 122) ($r.T + 26) }
}
$r2 = Get-Rect
"$Step : $($r.L),$($r.T) $($r.R-$r.L)x$($r.B-$r.T)  ->  $($r2.L),$($r2.T) $($r2.R-$r2.L)x$($r2.B-$r2.T) zoomed=$([SW]::IsZoomed($h)) iconic=$([SW]::IsIconic($h))"
if ($Out -and -not [SW]::IsIconic($h)) { $bmp = New-Object System.Drawing.Bitmap ($r2.R-$r2.L), ($r2.B-$r2.T); $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($r2.L, $r2.T, 0, 0, $bmp.Size); $bmp.Save($Out); $g.Dispose(); $bmp.Dispose() }
