param([string]$clicks = "", [string]$shot = "D:\viethoagame\work\act_game.png", [int]$wait = 3, [string]$proc = "deadspace2", [string]$keys = "", [string]$rclicks = "")
# $rclicks: like $clicks but the pointer is driven with RELATIVE mouse moves (the game captures the mouse and ignores SetCursorPos):
#           it is first pushed into the top-left corner, then walked to x,y in small steps, then clicked.
# $keys: ";"-separated virtual-key codes in hex (e.g. "0D;0D;28") pressed with scan codes after the clicks.
# Focus the game window, verify it is really in front, click each "x,y" (";"-separated), then screenshot.
Add-Type @"
using System; using System.Runtime.InteropServices;
public class AG {
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint dx,uint dy,uint d,UIntPtr e);
 [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e); }
"@
$p = Get-Process -Name $proc -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { "game not running"; exit 1 }
[AG]::keybd_event(0x12,0,0,[UIntPtr]::Zero); [AG]::keybd_event(0x12,0,2,[UIntPtr]::Zero)
[AG]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 1200
$fg = [AG]::GetForegroundWindow(); $fpid = 0; [AG]::GetWindowThreadProcessId($fg, [ref]$fpid) | Out-Null
if ($fpid -ne $p.Id) { "ABORT: game not in front (foreground pid $fpid)"; $clicks = "" } else { "game in front" }
foreach ($c in ($clicks -split ';' | Where-Object { $_ })) {
  $xy = $c -split ','; [AG]::SetCursorPos([int]$xy[0],[int]$xy[1]) | Out-Null; Start-Sleep -Milliseconds 400
  [AG]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [AG]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
  Start-Sleep -Seconds $wait
}
Add-Type @"
using System; using System.Runtime.InteropServices;
public class AK { [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint c, uint t); }
"@
function Move-Rel([int]$dx, [int]$dy) {
  $n = [Math]::Max([Math]::Abs($dx), [Math]::Abs($dy)) / 3; if ($n -lt 1) { return }
  $sx = $dx / $n; $sy = $dy / $n; $ax = 0.0; $ay = 0.0
  for ($i = 0; $i -lt $n; $i++) { $ax += $sx; $ay += $sy; $ix = [int][Math]::Truncate($ax); $iy = [int][Math]::Truncate($ay); $ax -= $ix; $ay -= $iy
    [AG]::mouse_event(1, [BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$ix), 0), [BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$iy), 0), 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 6 }
}
if ($fpid -eq $p.Id) {
  foreach ($c in ($rclicks -split ';' | Where-Object { $_ })) {
    $xy = $c -split ','; Move-Rel -1300 -1000; Start-Sleep -Milliseconds 300; Move-Rel ([int]$xy[0]) ([int]$xy[1]); Start-Sleep -Milliseconds 500
    [AG]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [AG]::mouse_event(4,0,0,0,[UIntPtr]::Zero); Start-Sleep -Seconds $wait
  }
}
if ($fpid -eq $p.Id) {
  foreach ($k in ($keys -split ';' | Where-Object { $_ })) {
    $vk = [Convert]::ToUInt32($k, 16); $sc = [byte][AK]::MapVirtualKey($vk, 0)
    [AG]::keybd_event([byte]$vk, $sc, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 90; [AG]::keybd_event([byte]$vk, $sc, 2, [UIntPtr]::Zero)
    Start-Sleep -Seconds $wait
  }
}
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; $bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height
$g=[System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); $bmp.Save($shot,[System.Drawing.Imaging.ImageFormat]::Png)
"saved $shot ($($b.Width)x$($b.Height))"
