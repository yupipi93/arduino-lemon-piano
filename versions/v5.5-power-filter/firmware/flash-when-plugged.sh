#!/usr/bin/env bash
# Flash the V5.5 game firmware the next time the piano is plugged into this
# machine, record its boot log, and tell Sergio. ONE SHOT: it acts only while
# the pending flag exists, and removes it after a verified flash.
#
#   arm:     ./flash-when-plugged.sh --arm "why"      (writes the flag)
#   cron:    * * * * * <this script>                  (does nothing without it)
#   status:  ./flash-when-plugged.sh --status
#
# Why (Sergio, 2026-12-09): "requerir de mí el menor número de interacciones".
# Plugging the USB cable in is the whole of his part. Nothing here needs his
# hands on the fruit: boot calibration wants the lemons UNtouched, and the
# message says so. Recording a touch session is a different thing and keeps
# its own consent step (probe/run-when-ready.sh).
#
# Only a CH340 (1a86:7523, the Nano's USB chip) is ever flashed: other serial
# devices on this machine (an ESP32, say) are never touched.
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/.local/state/lemon-piano"
FLAG="$STATE/flash-pending"
FAILS="$STATE/flash-failures"
PIO="${PIO:-$HOME/.local/venvs/pio/bin/pio}"
PY="${PY:-$HOME/.local/venvs/pio/bin/python}"
NOTIFY="${NOTIFY:-$HOME/code/quantumpc-management-agent/.claude/skills/notify/scripts/notify.sh}"
MAX_FAILS=3
mkdir -p "$STATE"

case "${1:-}" in
  --arm)
    printf '%s\n' "${2:-flash requested}" >"$FLAG"; rm -f "$FAILS"
    echo "armed: the next CH340 Nano plugged in gets the V5.5 game firmware"; exit 0 ;;
  --status)
    if [ -f "$FLAG" ]; then echo "armed: $(cat "$FLAG")"; else echo "idle (not armed)"; fi
    exit 0 ;;
esac

[ -f "$FLAG" ] || exit 0
exec 9>"$STATE/flash.lock"
flock -n 9 || exit 0

PORT=""
for p in /dev/ttyUSB*; do
  [ -e "$p" ] || continue
  props=$(udevadm info -q property -n "$p" 2>/dev/null)
  if grep -q '^ID_VENDOR_ID=1a86$' <<<"$props" && grep -q '^ID_MODEL_ID=7523$' <<<"$props"; then
    PORT="$p"; break
  fi
done
[ -n "$PORT" ] || exit 0

ts=$(date +%Y%m%d-%H%M%S)
echo "$ts: CH340 on $PORT, flashing V5.5 game firmware"
sleep 3   # let the board finish enumerating after the plug-in

ok=0
for env in nanoatmega328 nanoatmega328new; do
  if "$PIO" run -d "$HERE" -e "$env" -t upload --upload-port "$PORT"; then ok=1; break; fi
done

if [ "$ok" != 1 ]; then
  n=$(( $(cat "$FAILS" 2>/dev/null || echo 0) + 1 )); echo "$n" >"$FAILS"
  echo "$ts: upload failed ($n/$MAX_FAILS)"
  if [ "$n" -ge "$MAX_FAILS" ]; then
    rm -f "$FLAG"
    "$NOTIFY" --source AGENT warn "🍋 Lemon piano: flash failed" \
      "I tried to program the piano $n times and it failed. I stopped trying. Nothing is broken; the old program is still on it. Tell me in the chat and I will look at the log."
  fi
  exit 1
fi

LOG="$HOME/lemon-piano-boot-$ts.txt"
"$PY" "$HERE/probe/capture.py" 15 "$LOG" "$PORT" >/dev/null 2>&1
keys=$(grep -c ' cap=' "$LOG" 2>/dev/null || echo 0)
margin=$(grep -o 'auto margin=[0-9]*' "$LOG" | tail -1)
rm -f "$FLAG" "$FAILS"
echo "$ts: flashed; boot log $LOG ($keys keys reported, $margin)"

if [ "$keys" -ge 7 ]; then
  "$NOTIFY" --source AGENT info "🍋 Lemon piano: new program is on it" \
    "Done. The piano has the new program, and it calibrated all 7 lemons ($margin). Now unplug it, use the battery, and play outside with no clip. If a lemon does not play, press + a few times."
else
  "$NOTIFY" --source AGENT warn "🍋 Lemon piano: programmed, boot log unclear" \
    "The new program is on the piano, but I could not read its start-up report ($keys of 7 keys). It may still be fine. Try it on the battery. I will check the log."
fi
