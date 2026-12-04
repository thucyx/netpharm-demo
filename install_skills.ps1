param([Parameter(Mandatory=$true)][string]$Workspace)
$ErrorActionPreference = 'Stop'
$taskWorkspace = (Resolve-Path -LiteralPath $Workspace).Path
$taskSkillRoot = Join-Path $taskWorkspace '.agents\skills'
New-Item -ItemType Directory -Path $taskSkillRoot -Force | Out-Null
foreach ($taskSkillName in (Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot '.agents\skills') -Directory | ForEach-Object Name)) {
    $taskSource = Join-Path $PSScriptRoot ".agents\skills\$taskSkillName"
    $taskTarget = Join-Path $taskSkillRoot $taskSkillName
    if (Test-Path -LiteralPath $taskTarget) {
        $taskExisting = Get-Item -LiteralPath $taskTarget
        if ($taskTarget -eq $taskSource -or ($taskExisting.LinkType -eq 'Junction' -and $taskExisting.Target -contains $taskSource)) {
            Write-Output "Already connected: $taskTarget"
            continue
        }
        throw "Skill destination already exists; preserving it: $taskTarget"
    }
    New-Item -ItemType Junction -Path $taskTarget -Target $taskSource | Out-Null
    Write-Output "Connected: $taskTarget -> $taskSource"
}
Write-Output 'Skills are available to this workspace on the next turn. If the selector is stale, restart the agent (Codex / Claude Code).'
