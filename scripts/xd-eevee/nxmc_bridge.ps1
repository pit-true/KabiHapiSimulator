# Elevated UI bridge for NX Macro Controller (requireAdministrator).
# Only touches windows owned by NXMC / Poke-Controller. Requests arrive as files
# in %LOCALAPPDATA%\XD-Eevee\bridge (req-*.json -> res-*.json).
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class W {
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern IntPtr ChildWindowFromPointEx(IntPtr h, POINT p, uint f);
  [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  public static IntPtr Deepest(IntPtr top, int sx, int sy, out int cx, out int cy) {
    IntPtr cur = top;
    while (true) {
      POINT p; p.X = sx; p.Y = sy; ScreenToClient(cur, ref p);
      IntPtr ch = ChildWindowFromPointEx(cur, p, 1 | 4); // skip invisible, transparent
      if (ch == IntPtr.Zero || ch == cur) { cx = p.X; cy = p.Y; return cur; }
      cur = ch;
    }
  }
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, System.Text.StringBuilder l);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
}
"@
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'XD-Eevee\bridge'
New-Item -ItemType Directory -Force $dir | Out-Null
$AE = [System.Windows.Automation.AutomationElement]
$TS = [System.Windows.Automation.TreeScope]

function Get-Roots {
  foreach ($p in Get-Process | Where-Object { $_.ProcessName -match '^(NX Macro Controller|Poke-Controller)$' -and $_.MainWindowHandle -ne [IntPtr]::Zero }) {
    try { $AE::FromHandle($p.MainWindowHandle) } catch {}
  }
}

function Get-Text($e) {
  try { return $e.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value } catch {}
  try { return $e.GetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(200000) } catch {}
  return $null
}

function Describe($e, $win, $withText) {
  $c = $e.Current; $r = $c.BoundingRectangle
  $o = [ordered]@{ win = $win; type = $c.ControlType.ProgrammaticName -replace 'ControlType\.', ''; name = $c.Name;
    aid = $c.AutomationId; cls = $c.ClassName; enabled = $c.IsEnabled;
    rect = if ($r.IsEmpty) { $null } else { @([int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height) } }
  if ($withText) { $t = Get-Text $e; if ($t) { $o.text = if ($t.Length -gt 4000) { $t.Substring($t.Length - 4000) } else { $t } } }
  $o
}

function Find($q) {
  foreach ($root in Get-Roots) {
    if ($q.win -and $root.Current.Name -notlike "*$($q.win)*") { continue }
    foreach ($e in @($root) + @($root.FindAll($TS::Descendants, [System.Windows.Automation.Condition]::TrueCondition))) {
      $c = $e.Current
      if ($q.aid -and $c.AutomationId -ne $q.aid) { continue }
      if ($q.name -and $c.Name -ne $q.name) { continue }
      if ($q.type -and ($c.ControlType.ProgrammaticName -replace 'ControlType\.', '') -ne $q.type) { continue }
      return $e
    }
  }
  throw "not found: $($q | ConvertTo-Json -Compress)"
}

function Click-Physical($e) {
  $r = $e.Current.BoundingRectangle
  $x = [int]($r.X + $r.Width / 2); $y = [int]($r.Y + $r.Height / 2)
  $p = New-Object W+POINT; [W]::GetCursorPos([ref]$p) | Out-Null
  [W]::SetCursorPos($x, $y) | Out-Null; Start-Sleep -Milliseconds 60
  [W]::mouse_event(2, 0, 0, 0, [IntPtr]::Zero); Start-Sleep -Milliseconds 50; [W]::mouse_event(4, 0, 0, 0, [IntPtr]::Zero)
  Start-Sleep -Milliseconds 60; [W]::SetCursorPos($p.X, $p.Y) | Out-Null
}

function Handle($q) {
  switch ($q.cmd) {
    'tree' {
      $out = @()
      foreach ($root in Get-Roots) {
        $wn = $root.Current.Name
        $out += Describe $root $wn $false
        foreach ($e in $root.FindAll($TS::Descendants, [System.Windows.Automation.Condition]::TrueCondition)) { $out += Describe $e $wn ([bool]$q.text) }
      }
      return $out
    }
    'get' { $e = Find $q; return Describe $e $null $true }
    'click' {
      $e = Find $q
      if (-not $q.physical) {
        try { $e.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke(); return 'invoked' } catch {}
        try { $e.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select(); return 'selected' } catch {}
        try { $e.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern).Toggle(); return 'toggled' } catch {}
      }
      Click-Physical $e; return 'clicked'
    }
    'select' {
      # ComboBox/List: pick item by its displayed name.
      $e = Find $q
      try { $e.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand(); Start-Sleep -Milliseconds 300 } catch {}
      $cond = New-Object System.Windows.Automation.PropertyCondition($AE::NameProperty, [string]$q.item)
      $it = $e.FindFirst($TS::Descendants, $cond)
      if (-not $it) { throw "item not found: $($q.item)" }
      try { $it.GetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern).ScrollIntoView() } catch {}
      $it.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
      try { $e.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Collapse() } catch {}
      return (Get-Text $e)
    }
    'settext' { $e = Find $q; $e.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue([string]$q.value); return 'ok' }
    'shot' {
      $root = Get-Roots | Where-Object { -not $q.win -or $_.Current.Name -like "*$($q.win)*" } | Select-Object -First 1
      if (-not $root) { throw 'no window' }
      $h = [IntPtr]$root.Current.NativeWindowHandle
      $r = New-Object W+RECT; [W]::GetWindowRect($h, [ref]$r) | Out-Null
      $bmp = New-Object System.Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
      $g = [System.Drawing.Graphics]::FromImage($bmp); $dc = $g.GetHdc()
      [W]::PrintWindow($h, $dc, 2) | Out-Null; $g.ReleaseHdc($dc); $g.Dispose()
      $p = Join-Path $dir 'shot.png'; $bmp.Save($p, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
      return $p
    }
    'clickxy' {
      # x,y = pixel in the 'shot' image (window-relative). Raise NXMC without activating it so
      # WinForms' WindowFromPoint check passes, click with the real mouse, then restore z-order + cursor.
      $root = Get-Roots | Where-Object { -not $q.win -or $_.Current.Name -like "*$($q.win)*" } | Select-Object -First 1
      $h = [IntPtr]$root.Current.NativeWindowHandle
      $r = New-Object W+RECT; [W]::GetWindowRect($h, [ref]$r) | Out-Null
      $sx = $r.L + [int]$q.x; $sy = $r.T + [int]$q.y
      $fg = [W]::GetForegroundWindow()
      $p = New-Object W+POINT; [W]::GetCursorPos([ref]$p) | Out-Null
      [W]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x13) | Out-Null; Start-Sleep -Milliseconds 80
      [W]::SetCursorPos($sx, $sy) | Out-Null; Start-Sleep -Milliseconds 60
      [W]::mouse_event(2, 0, 0, 0, [IntPtr]::Zero); Start-Sleep -Milliseconds 60; [W]::mouse_event(4, 0, 0, 0, [IntPtr]::Zero)
      Start-Sleep -Milliseconds 100; [W]::SetCursorPos($p.X, $p.Y) | Out-Null
      [W]::SetWindowPos($h, [IntPtr](-2), 0, 0, 0, 0, 0x13) | Out-Null
      if ($fg -ne $h -and $fg -ne [IntPtr]::Zero) { [W]::SetWindowPos($h, $fg, 0, 0, 0, 0, 0x13) | Out-Null; [W]::SetForegroundWindow($fg) | Out-Null }
      return "clicked $sx,$sy"
    }
    'cbitems' {
      $e = Find $q; $h = [IntPtr]$e.Current.NativeWindowHandle
      $n = [int][W]::SendMessage($h, 0x146, [IntPtr]::Zero, [IntPtr]::Zero)
      $items = @(); for ($i = 0; $i -lt $n; $i++) {
        $len = [int][W]::SendMessage($h, 0x149, [IntPtr]$i, [IntPtr]::Zero)
        $sb = New-Object System.Text.StringBuilder ($len + 2); [W]::SendMessage($h, 0x148, [IntPtr]$i, $sb) | Out-Null; $items += $sb.ToString() }
      return @{ hwnd = [int64]$h; count = $n; current = [int][W]::SendMessage($h, 0x147, [IntPtr]::Zero, [IntPtr]::Zero); items = $items }
    }
    'cbselect' {
      $e = Find $q; $h = [IntPtr]$e.Current.NativeWindowHandle
      $n = [int][W]::SendMessage($h, 0x146, [IntPtr]::Zero, [IntPtr]::Zero); $idx = -1
      for ($i = 0; $i -lt $n; $i++) {
        $len = [int][W]::SendMessage($h, 0x149, [IntPtr]$i, [IntPtr]::Zero)
        $sb = New-Object System.Text.StringBuilder ($len + 2); [W]::SendMessage($h, 0x148, [IntPtr]$i, $sb) | Out-Null
        if ($sb.ToString() -eq [string]$q.item) { $idx = $i } }
      if ($idx -lt 0) { throw "item not found: $($q.item)" }
      [W]::SendMessage($h, 0x14E, [IntPtr]$idx, [IntPtr]::Zero) | Out-Null
      $id = [W]::GetDlgCtrlID($h); $wp = [IntPtr](($id -band 0xffff) -bor (1 -shl 16))
      [W]::SendMessage([W]::GetParent($h), 0x111, $wp, $h) | Out-Null
      return $idx
    }
    'close' {
      $nx = @(Get-Process 'NX Macro Controller' -ErrorAction SilentlyContinue)
      foreach ($x in $nx) { $x.CloseMainWindow() | Out-Null }
      foreach ($x in $nx) { if (-not $x.WaitForExit(8000)) { $x.Kill() } }
      Get-Process 'Poke-Controller' -ErrorAction SilentlyContinue | Stop-Process -Force
      return 'closed'
    }
    'launch' {
      $exe = 'C:\NX Macro Controller\NX Macro Controller.exe'
      Start-Process $exe -WorkingDirectory (Split-Path $exe); return 'launched'
    }
    'restart' {
      # Restart NX Macro Controller (elevated) to clear stuck run state.
      $exe = 'C:\NX Macro Controller\NX Macro Controller.exe'
      $nx = @(Get-Process 'NX Macro Controller' -ErrorAction SilentlyContinue)
      foreach ($x in $nx) { $x.CloseMainWindow() | Out-Null }
      foreach ($x in $nx) { if (-not $x.WaitForExit(8000)) { $x.Kill() } }
      Get-Process 'Poke-Controller' -ErrorAction SilentlyContinue | Stop-Process -Force
      Start-Process $exe -WorkingDirectory (Split-Path $exe)
      return 'restarted'
    }
    'ping' { return 'pong' }
    'quit' { $script:quit = $true; return 'bye' }
    default { throw "unknown cmd $($q.cmd)" }
  }
}

Set-Content (Join-Path $dir 'bridge.pid') $PID
$quit = $false
while (-not $quit) {
  foreach ($f in Get-ChildItem $dir -Filter 'req-*.json' -ErrorAction SilentlyContinue) {
    $res = Join-Path $dir ($f.Name -replace '^req-', 'res-')
    try {
      $q = Get-Content $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
      $out = @{ ok = $true; result = (Handle $q) }
    } catch { $out = @{ ok = $false; error = "$_" } }
    Remove-Item $f.FullName -Force
    $tmp = "$res.tmp"; $out | ConvertTo-Json -Depth 6 | Set-Content $tmp -Encoding UTF8; Move-Item $tmp $res -Force
  }
  Start-Sleep -Milliseconds 400
}
Remove-Item (Join-Path $dir 'bridge.pid') -ErrorAction SilentlyContinue
