$ErrorActionPreference='Stop'
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$source=Join-Path $PSScriptRoot '启动器.cs'
$icon=Join-Path $PSScriptRoot '工作台.ico'
$program=Join-Path (Split-Path -Parent $PSScriptRoot) '启动清洗工作台.exe'
Add-Type -AssemblyName System.Drawing
$sizes=@(16,24,32,48,64,128,256)
$icons = foreach($s in $sizes) {
    $bitmap=[System.Drawing.Bitmap]::new($s,$s)
    $g=[System.Drawing.Graphics]::FromImage($bitmap)
    $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.ScaleTransform($s/40.0,$s/40.0)
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $path.AddArc(1,1,18,18,180,90)
    $path.AddArc(21,1,18,18,270,90)
    $path.AddArc(21,21,18,18,0,90)
    $path.AddArc(1,21,18,18,90,90)
    $path.CloseFigure()
    $fill=[System.Drawing.Drawing2D.LinearGradientBrush]::new([System.Drawing.Point]::new(0,0),[System.Drawing.Point]::new(40,40),[System.Drawing.Color]::FromArgb(21,184,158),[System.Drawing.Color]::FromArgb(7,123,124))
    $g.FillPath($fill,$path)
    $pen=[System.Drawing.Pen]::new([System.Drawing.Color]::White,[single]3)
    $pen.StartCap=$pen.EndCap=[System.Drawing.Drawing2D.LineCap]::Round
    $lines=@(3,8,12,6,3)
    for($i=0;$i -lt 5;$i++) {
        $x=8+6*$i
        $g.DrawLine($pen,$x,(20-$lines[$i]),$x,(20+$lines[$i]))
    }
    $stream=[IO.MemoryStream]::new()
    $bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
    [pscustomobject]@{size=$s; bytes=$stream.ToArray()}
    $stream.Dispose();$pen.Dispose();$path.Dispose();$fill.Dispose();$g.Dispose();$bitmap.Dispose()
}
$w=[IO.BinaryWriter]::new([IO.File]::Create($icon))
try {
    $w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$icons.Count)
    $pos=6+16*$icons.Count
    foreach($entry in $icons) {
        $w.Write([byte]($entry.size % 256));$w.Write([byte]($entry.size % 256))
        $w.Write([uint16]0);$w.Write([uint16]1);$w.Write([uint16]32)
        $w.Write([uint32]$entry.bytes.Length);$w.Write([uint32]$pos)
        $pos+=$entry.bytes.Length
    }
    foreach($entry in $icons) { $w.Write([byte[]]$entry.bytes) }
} finally { $w.Dispose() }
& $compiler /nologo /target:winexe /platform:anycpu /optimize+ /codepage:65001 /reference:System.Windows.Forms.dll "/win32icon:$icon" "/out:$program" $source
if ($LASTEXITCODE -ne 0) { throw '启动器编译失败' }
Get-Item -LiteralPath $program | Select-Object FullName,Length
