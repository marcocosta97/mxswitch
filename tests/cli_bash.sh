#!/usr/bin/env bash
source "$(dirname "$0")/../linux/mxswitch.sh" || exit 99
logitech_hidraws() { echo opened; }
hidraw_name() { echo Receiver; }
hidraw_identity() { echo synthetic; }
hidpp_call() {
    local key="MX_${3}_${4}_${5}_$(( ${6:-0} ))_$(( ${7:-0} ))"
    [ -n "${!key:-}" ] || return 1
    printf '11%02x%02x%02x%s' "$3" "$4" "$(( ($5 << 4) | SW_ID ))" "${!key}"
}
hidpp_send() {
    [ "$4:$5" = 10:1 ] || exit 99
    echo "$3:$6" >> writes
    [[ ${MX_FAIL:-} != *"$3"* ]]
}
main "$@"
