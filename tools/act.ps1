param([string]$clicks = "", [string]$shot = "D:\viethoagame\work\act.png", [int]$wait = 2)
# Focus the game, verify it is really in front, click each "x,y" in $clicks (";"-separated), then screenshot.
Add-Type @"
using System; using System.Runtime.InteropServices;
public class A {
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int c);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint dx,uint dy,uint d,UIntPtr e);
 [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e); }
"@
$p = Get-Process | Where-Object { $_.Name -eq 'Leaf it Alone' } | Select-Object -First 1
if (-not $p) { "game not running"; exit 1 }
[A]::ShowWindow($p.MainWindowHandle, 9) | Out-Null
# Alt key trick lets SetForegroundWindow succeed from a background process
[A]::keybd_event(0x12,0,0,[UIntPtr]::Zero); [A]::keybd_event(0x12,0,2,[UIntPtr]::Zero)
[A]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 1200
$fg = [A]::GetForegroundWindow(); $fpid = 0; [A]::GetWindowThreadProcessId($fg, [ref]$fpid) | Out-Null
if ($fpid -ne $p.Id) { "ABORT: game not in front (foreground pid $fpid)"; $clicks = "" } else { "game in front" }
foreach ($c in ($clicks -split ';' | Where-Object { $_ })) {
  $xy = $c -split ','; [A]::SetCursorPos([int]$xy[0],[int]$xy[1]) | Out-Null; Start-Sleep -Milliseconds 400
  [A]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [A]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
  Start-Sleep -Seconds $wait
}
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; $bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height
$g=[System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); $bmp.Save($shot,[System.Drawing.Imaging.ImageFormat]::Png)
"saved $shot"
