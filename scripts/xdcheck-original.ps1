#requires -Version 5.1
[CmdletBinding()]
param(
    [string]$Exe = "$env:USERPROFILE\Downloads\xdcheck_v201\xdcheck_v201\xdcheck.exe",
    [string]$Species = 'サンダー',
    [string]$IVs = '30,30,30,31,31,31',
    [string]$Nature = 'ひかえめ',
    [ValidateRange(0,5)][int]$Seen = 0,
    [ValidateRange(0,65535)][int]$TID,
    [ValidateRange(0,65535)][int]$SID
)

$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitProcess -or $PSVersionTable.PSEdition -eq 'Core') {
    $hostDir = if ([Environment]::Is64BitOperatingSystem) { 'SysWOW64' } else { 'System32' }
    $arguments = foreach ($key in $PSBoundParameters.Keys) {
        "-$key"
        $PSBoundParameters[$key]
    }
    & "$env:windir\$hostDir\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -STA -File $PSCommandPath @arguments
    exit $LASTEXITCODE
}

if ($IVs -notmatch '^(?:[0-9]|[12][0-9]|3[01])(?:,(?:[0-9]|[12][0-9]|3[01])){5}$') {
    throw 'IVs must be six integers (H,A,B,C,D,S), each 0..31.'
}
if ($PSBoundParameters.ContainsKey('TID') -ne $PSBoundParameters.ContainsKey('SID')) {
    throw 'Supply both TID and SID, or omit both.'
}
if ((Get-FileHash -LiteralPath $Exe).Hash -ne '12C4AD28CCDE87DB64A48EAF541811D7CD0B270E6108148CDA0895C3C235ADCD') {
    throw 'The reflection bindings require xdcheck v2.0.1 (see xdcheck.md).'
}
Add-Type -AssemblyName System.Windows.Forms
$assembly = [Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath $Exe).Path)
$formType = $assembly.GetType('0.4', $true)
$form = [Activator]::CreateInstance($formType)
function Control([string]$name) {
    $form.Controls.Find($name, $true)[0]
}
function PrivateField($instance, $name) {
    $instance.GetType().GetField($name, 'Public,NonPublic,Instance').GetValue($instance)
}

try {
    # Load initializes the skip tables, species presets and WinForms task scheduler.
    $form.Opacity = 0
    $form.ShowInTaskbar = $false
    $form.Show()
    $presets = PrivateField $form '132'
    if (!$presets.ContainsKey($Species)) { throw "Unknown XD shadow species: $Species" }
    $team = $presets[$Species]
    if ($Seen -gt $team.Length) { throw 'Seen exceeds the number of preceding slots.' }
    (Control 'XDDarkPokemonRadioButton').Checked = $true
    (Control 'IVsRadioButton').Checked = $true
    (Control 'StatsDisplayCheckBox').Checked = $true
    (Control 'PokemonComboBox').Text = $Species
    $formType.GetMethod('5',[Reflection.BindingFlags]'NonPublic,Instance').Invoke($form,@())
    (Control 'LvNumericUpDown').Value = (PrivateField $form '133')[$Species]
    (Control 'TogepiCheckBox').Checked = $Species -eq 'トゲピー'
    (Control 'CreateOrderNumericUpDown').Value = $team.Length + 1
    $panels = PrivateField $form '121'
    for ($i = 0; $i -lt $team.Length; $i++) {
        $kind = PrivateField $team[$i] '2'
        if ($i -lt $Seen) {
            if ($kind -ne 'ダークポケモン初') { throw 'Seen prefix must contain only shadow slots.' }
            $kind = 'ダークポケモン'
        }
        $boxes = $panels[$i].Controls
        $boxes[1].Text = $kind
        if ($kind -notlike 'ダークポケモン*') {
            $boxes[2].Text = PrivateField $team[$i] '1'
            $formType.GetMethod('6',[Reflection.BindingFlags]'NonPublic,Instance').Invoke($form,@($i))
            $boxes[3].Text = PrivateField $team[$i] '0'
        }
    }
    $values = $IVs.Split(',')
    $stats = 'H','A','B','C','D','S'
    for ($i = 0; $i -lt 6; $i++) {
        foreach ($bound in 'High','Low') {
            (Control "IVs$($stats[$i])${bound}NumericUpDown").Value = [int]$values[$i]
        }
    }
    $natureBox = Control 'NatureComboBox'
    if (!$natureBox.Items.Contains($Nature)) { throw "Unknown nature: $Nature" }
    $natureBox.Text = $Nature
    (Control 'ShiftedCheckBox').Checked = $true
    if ($PSBoundParameters.ContainsKey('TID')) {
        (Control 'TIDTextBox').Text = $TID.ToString()
        (Control 'SIDTextBox').Text = $SID.ToString()
    }
    $button = Control 'CalcButton'
    $form.ActiveControl = $button
    $button.PerformClick()
    if ($button.Enabled) { throw 'The original search did not start.' }
    while (!$button.Enabled) {
        [Windows.Forms.Application]::DoEvents()
        Start-Sleep -Milliseconds 10
    }
    $grid = Control 'ResultDataGridView'
    $rows = foreach ($row in $grid.Rows) {
        if ($row.IsNewRow) { continue }
        $record = [ordered]@{}
        foreach ($column in $grid.Columns) {
            $key = $column.HeaderText
            if ($record.Contains($key)) { $key = "実数値$key" }
            $record[$key] = $row.Cells[$column.Index].Value
        }
        [pscustomobject]$record
    }
    ConvertTo-Json -Depth 3 -InputObject @($rows | Where-Object { $null -ne $_ })
} finally {
    $form.Dispose()
}


