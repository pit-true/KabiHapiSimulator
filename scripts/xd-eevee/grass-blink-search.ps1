param(
    [Parameter(Mandatory)][ValidateRange(0,65535)][int]$Sid,
    [ValidateRange(1,2000)][int]$Back = 150,
    [ValidateRange(0,5)][int]$Remaining = 4
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $env:LOCALAPPDATA 'XD-Eevee\DusclopsBlinkReader.exe'
$expected = 'AB9A11961C6F7EA181D5A202426F1EBB28AC047D662F0F47B8C63E758DFE9B7E'
if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne $expected) {
    throw 'Unexpected DusclopsBlinkReader binary; check its origin and version.'
}
$assembly = [Reflection.Assembly]::LoadFrom($exe)
[Runtime.CompilerServices.RuntimeHelpers]::RunModuleConstructor($assembly.ManifestModule.ModuleHandle)
$generatorType = $assembly.GetType('XDReader.Forms.AfterBlinkGenerator', $true)
$constructor = $generatorType.GetConstructors()[0]
$enumTypes = @($constructor.GetParameters() | ForEach-Object { $_.ParameterType })
$generate = @($generatorType.GetMethods() | Where-Object {
    $_.Name -eq 'Generate' -and $_.GetParameters().Length -eq 3
})[0]
$historyType = $generate.GetParameters()[1].ParameterType
$targetPid = [Convert]::ToUInt32('A264F1B1', 16)
$ivSeed = [Convert]::ToUInt32('13EAC955', 16)
$mask = [Convert]::ToUInt64('FFFFFFFF', 16)
$inverse = [Convert]::ToUInt64('B9B33155', 16)
$increment = [Convert]::ToUInt64('A170F641', 16)
$candidates = @()
$seed = $ivSeed
for ($offset = 0; $offset -le $Back; $offset++) {
    foreach ($mode in 0..2) {
        $generator = $constructor.Invoke(@([Enum]::ToObject($enumTypes[0], $mode),
                                            [Enum]::ToObject($enumTypes[1], $Remaining)))
        foreach ($first in 0..11) {
            foreach ($second in 0..11) {
                $history = [Activator]::CreateInstance($historyType, @([byte]$first, [byte]$second))
                $result = $generate.Invoke($generator, @([uint32]$seed, $history, [uint32]$Sid))
                if ($result.Item2[1].PID -eq $targetPid) {
                    $candidates += [pscustomobject]@{
                        seed = ('{0:X8}' -f $seed); offset = -$offset
                        previous_angles = @($first, $second); mode = $mode
                        remaining = $Remaining; angles_after = @($result.Item3, $result.Item4, $result.Item5)
                        moltres_pid = ('{0:X8}' -f $result.Item2[1].PID)
                        moltres_ivs = @($result.Item2[1].IVs)
                    }
                }
            }
        }
    }
    $seed = [uint32]((([uint64]$seed * $inverse) + $increment) -band $mask)
}
ConvertTo-Json -Depth 5 -InputObject @($candidates)
