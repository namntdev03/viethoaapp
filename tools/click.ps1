param([int]$x, [int]$y, [string]$shot = "", [int]$wait = 2)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class M { [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint dx,uint dy,uint d,UIntPtr e); }
"@
[M]::SetCursorPos($x,$y); Start-Sleep -Milliseconds 300
[M]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [M]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
Start-Sleep -Seconds $wait
if ($shot) {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  $b=[System.Windows.Forms.SystemInformation]::VirtualScreen; $bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height
  $g=[System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); $bmp.Save($shot,[System.Drawing.Imaging.ImageFormat]::Png)
}
