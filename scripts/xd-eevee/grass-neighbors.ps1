param([string]$Center='08C47FB5',[int]$Span=25,[int]$Mode=1,[int]$Remaining=4,[int]$Sid=58209)
$exe = Join-Path $env:LOCALAPPDATA 'XD-Eevee\DusclopsBlinkReader.exe'
$assembly = [Reflection.Assembly]::LoadFrom($exe)
[Runtime.CompilerServices.RuntimeHelpers]::RunModuleConstructor($assembly.ManifestModule.ModuleHandle)
$gt = $assembly.GetType('XDReader.Forms.AfterBlinkGenerator', $true)
$ctor = $gt.GetConstructors()[0]
$et = @($ctor.GetParameters() | % { $_.ParameterType })
$gen = @($gt.GetMethods() | ? { $_.Name -eq 'Generate' -and $_.GetParameters().Length -eq 3 })[0]
$ht = $gen.GetParameters()[1].ParameterType
$g = $ctor.Invoke(@([Enum]::ToObject($et[0], $Mode), [Enum]::ToObject($et[1], $Remaining)))
$m=[Convert]::ToUInt64('343FD',16); $a=[Convert]::ToUInt64('269EC3',16); $im=[Convert]::ToUInt64('B9B33155',16); $ia=[Convert]::ToUInt64('A170F641',16); $mask=[Convert]::ToUInt64('FFFFFFFF',16)
$s=[uint32][Convert]::ToUInt32($Center,16)
for($i=0;$i -lt $Span;$i++){ $s=[uint32]((([uint64]$s*$im)+$ia) -band $mask) }
for($o=-$Span;$o -le $Span;$o++){
  $h=[Activator]::CreateInstance($ht,@([byte]0,[byte]0))
  $r=$gen.Invoke($g,@([uint32]$s,$h,[uint32]$Sid))
  $p=$r.Item2[1]
  "{0,4} {1:X8} pid={2:X8} nat={3} ivs={4}" -f $o,$s,$p.PID,($p.PID % 25),(($p.IVs) -join '/')
  $s=[uint32]((([uint64]$s*$m)+$a) -band $mask)
}
