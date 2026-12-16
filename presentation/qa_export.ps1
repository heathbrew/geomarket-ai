$d = "C:\Users\ayush\Desktop\Laptop Drive 2\Projects\God's_eye\geomarket-ai-repo\presentation"
$p = New-Object -ComObject PowerPoint.Application
try {
  $pres = $p.Presentations.Open("$d\GeoMarket-AI_Infinite_Canvas_Presentation.pptx", $true, $false, $false)
  "slides: " + $pres.Slides.Count
  $out = @()
  foreach ($s in $pres.Slides) {
    $s.Export("$d\qa\s{0:D2}.png" -f $s.SlideIndex, "PNG", 1280, 720)
    $out += ("{0}: effect={1} anim={2} shapes={3}" -f $s.SlideIndex, $s.SlideShowTransition.EntryEffect, $s.TimeLine.MainSequence.Count, $s.Shapes.Count)
  }
  $out[0..5]; $out[-3..-1]
  $pres.Close()
} finally { $p.Quit() }
