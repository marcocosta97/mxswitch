"""Run the production CLI with a synthetic HID transport."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import mxswitch as mx


class Receiver:
    def __init__(self, info):
        Path("opened").touch()

    def write(self, frame):
        _, slot, feature, header, p, q = frame[:6]
        fn = header >> 4
        if (feature, fn) == (10, 1):
            with open("writes", "a") as log:
                print(f"{slot}:{p}", file=log)
            if str(slot) in os.getenv("MX_FAIL", ""):
                raise OSError("synthetic failure")
            return
        data = os.getenv(f"MX_{slot}_{feature}_{fn}_{p}_{q}")
        if not data:
            raise OSError("unsupported")
        self.reply = frame[:4] + bytes.fromhex(data)

    def read(self, timeout_ms):
        return self.reply

    def close(self):
        pass


mx.enumerate_interfaces = lambda: [dict(path="synthetic", usage_page=65280,
                                        usage=1, product_string="Receiver", out_len=20)]
mx.interface_identity = lambda info: info["path"]
mx.Device = Receiver
sys.exit(mx.main())
