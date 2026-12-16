param($f)
$p = New-Object -ComObject PowerPoint.Application
try { $pres = $p.Presentations.Open($f, $true, $false, $false); "OPEN OK slides=" + $pres.Slides.Count; $pres.Close() } catch { "FAIL " + $_.Exception.Message } finally { $p.Quit() }
