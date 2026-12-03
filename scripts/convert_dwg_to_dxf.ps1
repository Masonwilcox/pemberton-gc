# Uses AutoCAD COM automation to save DWG as DXF
# Tries multiple AcSaveAsType format codes until one works
$dwgPath = "C:\Users\Mason\OneDrive\Desktop\GC\GOLF_COURSE_IRR_WEB.dwg"
$dxfBase = "C:\Users\Mason\OneDrive\Desktop\GC\GOLF_COURSE_IRR_WEB"

Write-Host "Starting AutoCAD COM automation..."

try {
    try {
        $acad = [System.Runtime.InteropServices.Marshal]::GetActiveObject("AutoCAD.Application")
        Write-Host "Attached to running AutoCAD"
    } catch {
        $acad = New-Object -ComObject "AutoCAD.Application"
        Write-Host "Launched new AutoCAD"
    }
    $acad.Visible = $false

    Write-Host "Opening DWG..."
    $doc = $acad.Documents.Open($dwgPath, $false)
    Write-Host "Opened: $($doc.Name)"

    # Try format codes for DXF: ac2013_DXF=7, ac2010_DXF=6, ac2007_DXF=5, ac2004_DXF=4, acR14_DXF=3, acR12_DXF=1
    $saved = $false
    foreach ($fmt in @(7, 6, 5, 4, 3, 2, 1)) {
        try {
            $dxfPath = "$dxfBase.dxf"
            Write-Host "Trying format code $fmt -> $dxfPath"
            $doc.SaveAs($dxfPath, $fmt)
            Write-Host "SUCCESS with format code $fmt"
            $saved = $true
            break
        } catch {
            Write-Host "  Format $fmt failed: $_"
        }
    }

    if (-not $saved) {
        # Fallback: use SendCommand to run DXFOUT interactively
        Write-Host "Trying DXFOUT via SendCommand..."
        $doc.SendCommand("DXFOUT `"$dxfBase`" 16 `n")
        Start-Sleep -Seconds 5
        if (Test-Path "$dxfBase.dxf") {
            Write-Host "DXFOUT SUCCESS"
            $saved = $true
        }
    }

    $doc.Close($false)
    $acad.Quit()

    if ($saved) {
        Write-Host "DXF created at: $dxfBase.dxf"
        $size = (Get-Item "$dxfBase.dxf").Length
        Write-Host "File size: $size bytes"
    } else {
        Write-Host "All methods failed."
        exit 1
    }

} catch {
    Write-Host "FATAL ERROR: $_"
    exit 1
}
