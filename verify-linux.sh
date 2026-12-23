#!/bin/bash
set -eu
export XDG_CURRENT_DESKTOP=XFCE
export NO_AT_BRIDGE=1
openbox &
sleep 1
xfce4-panel --disable-wm-check &
# The first session migrates the distribution layout into xfconf asynchronously.
for attempt in {1..45}; do
    if xfconf-query -c xfce4-panel -p /panels/panel-1/position >/dev/null 2>&1 && xfconf-query -c xfce4-panel -p /panels/panel-2/position >/dev/null 2>&1; then break; fi
    sleep 1
done
sleep 1
export SALATI_TEST_XFCE=1
/usr/bin/python3 smoke_desktop.py
