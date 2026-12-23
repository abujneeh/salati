#!/bin/bash
set -eu
export XDG_CONFIG_HOME=$HOME/.config
export XDG_CURRENT_DESKTOP=XFCE
dir="$XDG_CONFIG_HOME/xfce4/xfconf/xfce-perchannel-xml"
mkdir -p "$dir"
cat > "$dir/xfce4-panel.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
  <property name="configver" type="int" value="2"/>
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <property name="panel-1" type="empty">
      <property name="position" type="string" value="p=10;x=720;y=884"/>
      <property name="size" type="uint" value="42"/>
      <property name="length" type="uint" value="100"/>
      <property name="plugin-ids" type="array"><value type="int" value="1"/><value type="int" value="2"/><value type="int" value="3"/><value type="int" value="4"/></property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="tasklist"><property name="show-labels" type="bool" value="true"/></property>
    <property name="plugin-2" type="string" value="separator"><property name="expand" type="bool" value="true"/></property>
    <property name="plugin-3" type="string" value="systray"/>
    <property name="plugin-4" type="string" value="clock"/>
  </property>
</channel>
EOF
openbox &
sleep 1
xfce4-panel --disable-wm-check &
sleep 3
export SALATI_TEST_XFCE=1
/usr/bin/python3 smoke_desktop.py
