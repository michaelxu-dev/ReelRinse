#!/bin/zsh
set -eu
target="gui/$(id -u)"
agents="$HOME/Library/LaunchAgents"
action="$*"
for component in api tunnel; do
  label="com.whaleproduction.reelrinse.$component"
  service="$target/$label"
  [[ -f "$agents/$label.plist" ]] || { echo "Missing $label"; exit 1; }
  case "$action" in
    status)
      if launchctl print "$service" >/dev/null 2>&1; then
        echo "Loaded $component"
      else
        echo "Stopped $component"
      fi ;;
    stop)
      launchctl disable "$service"
      if launchctl print "$service" >/dev/null 2>&1; then launchctl bootout "$service"; fi ;;
    start)
      launchctl enable "$service"
      if ! launchctl print "$service" >/dev/null 2>&1; then launchctl bootstrap "$target" "$agents/$label.plist"; fi ;;
    *) echo "Usage: $0 status|stop|start"; exit 1 ;;
  esac
done
