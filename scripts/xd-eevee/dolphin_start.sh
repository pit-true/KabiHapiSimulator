#!/bin/sh
# Launch Felk/dolphin with the XD research remote (portable install under %LOCALAPPDATA%\dolphin-scripting).
taskkill //IM Dolphin.exe //F >/dev/null 2>&1; sleep 2
cp "$(dirname "$0")/dolphin_remote.py" "$LOCALAPPDATA/XD-Eevee/dolphin_remote.py"
rm -f "$LOCALAPPDATA/XD-Eevee/dolphin/"*
cd "$LOCALAPPDATA/dolphin-scripting" && ./Dolphin.exe -C Dolphin.Core.SIDevice0=6 -C Dolphin.Interface.ConfirmStop=False -C Dolphin.Core.EmulationSpeed=0 \
  --script "$(cygpath -w "$LOCALAPPDATA/XD-Eevee/dolphin_remote.py")" \
  -e "$(cygpath -w "/c/Users/korok/Desktop/SDカード退避_20261202_000737/datel_87c2a4e6.iso")" >/dev/null 2>&1 &
