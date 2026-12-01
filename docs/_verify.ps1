$ErrorActionPreference = 'Stop'
$dir = 'D:\My World\Study\Program Practise\papers\ai-slop-style\docs'
$cands = Get-Content (Join-Path $dir '_candidates.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$out = New-Object System.Collections.ArrayList
$log = New-Object System.Collections.ArrayList

foreach ($c in $cands) {
    $raw = $c.raw.Trim()
    $ok = $false
    $rec = $null
    $reason = ''

    if ($raw -like 'arxiv:*') {
        $aid = $raw.Substring(6)
        try {
            $resp = Invoke-WebRequest -Uri ("https://export.arxiv.org/api/query?id_list=" + $aid) -TimeoutSec 40 -UseBasicParsing
            $x = [xml]$resp.Content
            $entry = $x.feed.entry
            if ($null -eq $entry) { $reason = 'no entry in arxiv feed' }
            else {
                $rawText = $resp.Content
                if ($rawText -notmatch [regex]::Escape($aid)) { $reason = 'aid not echoed' }
                else {
                    $title = ($entry.title -replace '\s+', ' ').Trim()
                    $pub = $entry.published
                    $year = 0
                    if ($pub -match '^(\d{4})') { $year = [int]$matches[1] }
                    $auths = @()
                    if ($entry.author) {
                        foreach ($a in $entry.author) { if ($a.name) { $auths += ($a.name -replace '\s+', ' ').Trim() } }
                    }
                    if ($title -and $year -gt 1990) {
                        $ok = $true
                        $rec = [ordered]@{
                            id             = 'arxiv:' + $aid
                            title          = $title
                            year           = $year
                            venue          = 'arXiv'
                            authors        = $auths
                            direction      = $c.direction
                            verified       = $true
                            url            = 'https://arxiv.org/abs/' + $aid
                            claim_usable_for = $c.claim_usable_for
                            evidence_grade = 'B'
                        }
                    } else { $reason = 'missing title/year' }
                }
            }
        } catch { $reason = 'arxiv error: ' + $_.Exception.Message }
        Start-Sleep -Milliseconds 3100
    } else {
        $doi = $raw
        try {
            $u = 'https://api.crossref.org/works/' + [uri]::EscapeDataString($doi) + '?mailto=lit.survey@example.org'
            $resp = Invoke-WebRequest -Uri $u -TimeoutSec 40 -UseBasicParsing
            $code = [int]$resp.StatusCode
            if ($code -ne 200) { $reason = 'http ' + $code }
            else {
                $j = $resp.Content | ConvertFrom-Json
                $m = $j.message
                $title = ''
                if ($m.title -and $m.title.Count -gt 0) { $title = ($m.title[0] -replace '\s+', ' ').Trim() }
                $year = 0
                if ($m.issued.'date-parts' -and $m.issued.'date-parts'[0][0]) { $year = [int]$m.issued.'date-parts'[0][0] }
                $venue = ''
                if ($m.'container-title' -and $m.'container-title'.Count -gt 0) { $venue = ($m.'container-title'[0] -replace '\s+', ' ').Trim() }
                $auths = @()
                if ($m.author) {
                    foreach ($a in $m.author) {
                        $fam = $a.family; $giv = $a.given
                        if ($fam -and $giv) { $auths += ($fam + ' ' + $giv) }
                        elseif ($fam) { $auths += $fam }
                        elseif ($a.name) { $auths += $a.name }
                    }
                }
                $typ = [string]$m.type
                $grade = 'C'
                if ($typ -eq 'journal-article' -or $typ -eq 'proceedings-article' -or $typ -eq 'book-chapter' -or $typ -eq 'book') { $grade = 'A' }
                elseif ($typ -eq 'posted-content' -or $typ -eq 'preprint') { $grade = 'B' }
                if ($title -and $year -gt 1950) {
                    $ok = $true
                    $rec = [ordered]@{
                        id             = 'doi:' + $doi.ToLower()
                        title          = $title
                        year           = $year
                        venue          = $venue
                        authors        = $auths
                        direction      = $c.direction
                        verified       = $true
                        url            = 'https://doi.org/' + $doi.ToLower()
                        claim_usable_for = $c.claim_usable_for
                        evidence_grade = $grade
                    }
                } else { $reason = 'missing title/year (type=' + $typ + ')' }
            }
        } catch {
            $reason = 'crossref error: ' + $_.Exception.Message
        }
        Start-Sleep -Milliseconds 400
    }

    if ($ok) { [void]$out.Add([pscustomobject]$rec); [void]$log.Add(('OK   ' + $raw)) }
    else { [void]$log.Add(('FAIL ' + $raw + ' :: ' + $reason)) }
}

$out | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $dir '_verified_raw.json') -Encoding UTF8
$log | Set-Content (Join-Path $dir '_verify_log.txt') -Encoding UTF8
$log | ForEach-Object { Write-Output $_ }
Write-Output ('--- verified: ' + $out.Count + ' / ' + $cands.Count)
