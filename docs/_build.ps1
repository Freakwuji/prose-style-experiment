$ErrorActionPreference = 'Stop'
$dir = 'D:\My World\Study\Program Practise\papers\ai-slop-style\docs'
$all = Get-Content (Join-Path $dir '_verified_raw.json') -Raw -Encoding UTF8 | ConvertFrom-Json

# workshop / non-peer-reviewed fixes per evidence_grade definition (C = workshop, tech report, shared task description)
$gradeFix = @{
    'doi:10.3115/v1/w14-0908'        = 'C'
    'doi:10.3115/v1/w15-0709'        = 'C'
    'doi:10.18653/v1/2021.gem-1.16'  = 'C'
}
# restore full registry title for the truncated record
$titleFix = @{
    'doi:10.1075/ts.24043.yao' = 'Missing the human touch? A computational stylometric analysis of GPT-4 translations of online Chinese literature'
}

$final = foreach ($r in $all) {
    $g = $r.evidence_grade
    if ($gradeFix.ContainsKey($r.id)) { $g = $gradeFix[$r.id] }
    $t = $r.title
    if ($titleFix.ContainsKey($r.id)) { $t = $titleFix[$r.id] }
    [pscustomobject][ordered]@{
        id               = $r.id
        title            = $t
        year             = $r.year
        venue            = $r.venue
        authors          = @($r.authors)
        direction        = $r.direction
        verified         = $true
        url              = $r.url
        claim_usable_for = $r.claim_usable_for
        evidence_grade   = $g
    }
}

$sorted = $final | Sort-Object direction, @{Expression = 'year'; Descending = $true}
$sorted | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $dir 'literature.json') -Encoding UTF8

Write-Output ('total: ' + $sorted.Count)
$sorted | Group-Object direction | Sort-Object Name | ForEach-Object { Write-Output ('dir ' + $_.Name + ': ' + $_.Count) }
$sorted | Group-Object evidence_grade | Sort-Object Name | ForEach-Object { Write-Output ('grade ' + $_.Name + ': ' + $_.Count) }
$ids = $sorted | ForEach-Object { $_.id }
Write-Output ('distinct ids: ' + ($ids | Sort-Object -Unique).Count)
