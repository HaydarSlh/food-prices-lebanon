# Export the report (.docx) and the slides (.pptx) to PDF with Word and PowerPoint.
# Run from the project root, after editing them:   powershell -File tools/export_pdf.ps1
# (Same as File > Save As > PDF in Word and PowerPoint; in Word, first update the contents page:
# right-click it, Update Field.)
# The slides use the fonts Newsreader, Courier Prime and Caveat (Google Fonts), saved inside the .pptx.
# If PowerPoint still replaces them, install them: with other fonts the text does not fit its boxes.

$root = (Get-Location).Path
$report = Join-Path $root "docs\report\report.docx"
$slides = Join-Path $root "docs\slides\food-prices-lebanon.pptx"

if (Test-Path $report) {
    $word = New-Object -ComObject Word.Application
    $doc = $word.Documents.Open($report)
    $doc.TablesOfContents.Item(1).Update()                           # section titles and page numbers
    $doc.Save()                                                      # keep them in the .docx too
    $doc.ExportAsFixedFormat(($report -replace "\.docx$", ".pdf"), 17)  # 17 = PDF
    "report: $($doc.ComputeStatistics(2)) pages"                      # 2 = pages
    $doc.Close($false)
    $word.Quit()
}

if (Test-Path $slides) {
    $powerpoint = New-Object -ComObject PowerPoint.Application
    $deck = $powerpoint.Presentations.Open($slides, $true, $false, $false)   # read-only, no window
    $deck.SaveAs(($slides -replace "\.pptx$", ".pdf"), 32)                   # 32 = PDF
    "slides: $($deck.Slides.Count) slides"
    $deck.Close()
    $powerpoint.Quit()
}
