"""Bounded, streaming validation for the Package-v2 LFM1 field."""
import math
import struct

MINIMUM_APP = (2, 0, 1)


def validate_motion(value, is_room, require):
    def scalar(x, low, high):
        return type(x) in (float, int) and low <= x <= high

    def vector(xs, length, low, high):
        return isinstance(xs, list) and len(xs) == length and all(scalar(x, low, high) for x in xs)

    require(isinstance(value, dict) and set(value) <= {"path", "speed", "spanMeters", "underwater"}
            and isinstance(value.get("path"), str) and value["path"].endswith(".lfm")
            and scalar(value.get("speed"), 0, 4), "invalid flexibleMotion definition")
    if "spanMeters" in value:
        require(not is_room and vector(value["spanMeters"], 2, 6, 40), "invalid flexibleMotion.spanMeters")
    if "underwater" in value:
        water = value["underwater"]
        require(isinstance(water, dict)
                and set(water) == {"surfaceMeters", "extinction", "sunDirection", "caustics", "shafts", "roomInfluence"}
                and scalar(water["surfaceMeters"], 1, 100) and vector(water["extinction"], 3, 0, 4)
                and vector(water["sunDirection"], 3, -1.01, 1.01) and water["sunDirection"][1] > 0
                and 0.99 <= math.hypot(*water["sunDirection"]) <= 1.01
                and scalar(water["caustics"], 0, 3) and scalar(water["shafts"], 0, 3)
                and scalar(water["roomInfluence"], 0, 0 if is_room else 1), "invalid flexibleMotion.underwater")


def validate_field(stream, size, perimeter, require):
    require(16 <= size <= 256 * 1024 * 1024, "invalid flexibleMotion size")

    def block(length):
        data = stream.read(length)
        require(len(data) == length, "truncated flexibleMotion payload")
        return data

    magic, count, reserved, padding = struct.unpack("<4sIII", block(16))
    require(magic == b"LFM1" and 1 <= count <= 96 and reserved == padding == 0, "invalid LFM1 header")
    budget = 0
    for _ in range(count):
        n, m, placement, flags = struct.unpack("<4I", block(16))
        require(n >= 3 and m >= 3 and m % 3 == 0 and placement <= (13 if perimeter else 1)
                and flags == 0, "invalid flexibleMotion mesh")
        budget += n * 96 + m * 4 + (n * 48 + m * 4) * (8 if placement in (2, 4, 6, 8) else 1)
        require(budget <= 768 * 1024 * 1024, "flexibleMotion exceeds mesh budget")
        for start in range(0, n, 8192):
            for v in struct.iter_unpack("<24f", block(min(n - start, 8192) * 96)):
                if (not all(map(math.isfinite, v)) or max(map(abs, v)) > 4096 or
                        max(map(abs, v[4:8])) > 12 or v[7] not in range(12) or
                        max(map(abs, v[12:16])) > 512 or max(map(abs, v[22:])) > 512 or
                        (v[3] and v[0] == v[2] == 0)):
                    require(False, "invalid flexibleMotion vertex")
        for start in range(0, m, 16384):
            length = min(m - start, 16384)
            require(max(struct.unpack("<%dI" % length, block(length * 4))) < n,
                    "flexibleMotion triangle index out of bounds")
    require(not stream.read(1), "trailing flexibleMotion bytes")
