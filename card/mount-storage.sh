# LibreELEC's init reads this in place of mounting /storage, at every start. It must never stop the start.
mount_part "$disk" "/storage" "rw,noatime"

# The first start of a new card only makes /storage as large as the card, and refuses to when anything is in it.
if [ ! -e /storage/.please_resize_me ] && [ -f /flash/bloodstream/addon.tgz ]; then
  if [ "$(cat /storage/.config/bloodstream/version 2>/dev/null)" != "$(cat /flash/bloodstream/version)" ]; then
    progress "Installing Bloodstream"
    mkdir -p /storage/.kodi/addons /storage/.config/bloodstream/new
    # What works stays until the new one is all there.
    if tar -xzf /flash/bloodstream/addon.tgz -C /storage/.config/bloodstream/new; then
      for one in script.bloodstream repository.bloodstream-tigre; do
        rm -rf /storage/.kodi/addons/$one
        mv /storage/.config/bloodstream/new/$one /storage/.kodi/addons/$one
      done
      [ -f /storage/.config/bloodstream/version ] || cp /flash/bloodstream/first.py /storage/.config/bloodstream/first.py
      [ -f /storage/.config/autostart.sh ] || cp /flash/bloodstream/autostart.sh /storage/.config/autostart.sh
      cp /flash/bloodstream/version /storage/.config/bloodstream/version
      sync
    fi
    rm -rf /storage/.config/bloodstream/new
  fi
fi
