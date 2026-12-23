#!/bin/bash
set -eu
export XDG_CURRENT_DESKTOP=XFCE
export NO_AT_BRIDGE=1
openbox &
sleep 1
xfce4-panel --disable-wm-check &
sleep 4
xfconf-query -c xfce4-panel -p /panels/panel-2/position -s 'p=6;x=720;y=20' || true
xfconf-query -c xfce4-panel -p /panels/panel-1/position -s 'p=10;x=720;y=885'
sleep 2
export SALATI_TEST_XFCE=1
/usr/bin/python3 smoke_desktop.py
