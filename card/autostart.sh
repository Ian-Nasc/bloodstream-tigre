#!/bin/sh
# Runs before Kodi, at every start. The file is gone once it has done its work.
[ -f /storage/.config/bloodstream/first.py ] && python3 /storage/.config/bloodstream/first.py &
