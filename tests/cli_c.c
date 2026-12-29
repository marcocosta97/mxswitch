#include <stdio.h>
#include <stdlib.h>
#include "fake_iokit.h"

static IOReturn replay(IOHIDDeviceRef dev, IOHIDReportType type, CFIndex rid,
                       const uint8_t *f, CFIndex length) {
    (void)type; (void)rid; (void)length;
    fake_hid_t *d = (fake_hid_t *)dev;
    unsigned slot = f[1], fn = f[3] >> 4;
    if (f[2] == 10 && fn == 1) {
        FILE *log = fopen("writes", "a");
        if (!log) exit(99);
        fprintf(log, "%u:%u\n", slot, f[4]);
        fclose(log);
        return strchr(getenv("MX_FAIL"), '0' + slot) ? kIOReturnError : kIOReturnSuccess;
    }
    char key[64];
    snprintf(key, sizeof(key), "MX_%u_%u_%u_%u_%u", slot, f[2], fn, f[4], f[5]);
    const char *data = getenv(key);
    if (!data) return kIOReturnUnsupported;
    memcpy(d->pending, f, 4);
    for (int i = 0; i < 16; i++)
        if (sscanf(data + i * 2, "%2hhx", &d->pending[4+i]) != 1) exit(99);
    d->pending_len = 20;
    fake_pending = d;
    return kIOReturnSuccess;
}

static IOReturn record_open(IOHIDDeviceRef dev, IOOptionBits options) {
    FILE *marker = fopen("opened", "w");
    if (!marker) exit(99);
    fclose(marker);
    return fake_open(dev, options);
}

#undef IOHIDDeviceOpen
#define IOHIDDeviceOpen record_open
#undef IOHIDDeviceSetReport
#define IOHIDDeviceSetReport replay
#define main mx_main
#include "../macos/mxswitch.c"
#undef main

int main(int argc, char **argv) {
    fake_hid_t receiver;
    fake_devices = CFSetCreateMutable(NULL, 0, NULL);
    fake_init(&receiver, "Receiver");
    int rc = mx_main(argc, argv);
    CFRelease(receiver.properties);
    CFRelease(fake_devices);
    return rc;
}
