#!/usr/bin/env python3
"""Reads and checks an `LDEC v1` Decor Lights track (docs/design/decor-lights.md).

The App decodes the same bytes in `DecorLightsTrack.swift`; a track this module
refuses the App refuses too. Standard library only, Python 3.9.
"""
import math
import struct

MAGIC = b'LDEC'
VERSION = 1
HEADER_FMT = '<4sHHIIIHHI3f3fI'
BULB_FMT = '<4fIHH'
KEY_FMT = '<IBBBB'
HEADER_BYTES = struct.calcsize(HEADER_FMT)
BULB_BYTES = struct.calcsize(BULB_FMT)
KEY_BYTES = struct.calcsize(KEY_FMT)
BULB_FLAG_YARD = 0x0001
MAX_BULBS = 20000
MAX_BYTES = 4 * 1024 * 1024
# A bulb with its glow, as a half-size in metres.
MIN_HALF_SIZE = 0.004
MAX_HALF_SIZE = 0.08
# No bulb stands farther than this from the Room's origin.
MAX_COORDINATE = 200.0
# The header's bounds enclose every bulb, to within float32 rounding.
BOUNDS_SLACK = 1e-3


class TrackError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise TrackError(message)


def room_key(room_id):
    """What a track carries to name its Room: FNV-1a 32 of the Room ID."""
    value = 0x811C9DC5
    for byte in room_id.encode('utf-8'):
        value = ((value ^ byte) * 0x01000193) & 0xFFFFFFFF
    return value


def inspect(data, room_id=None):
    """Checks every byte of a track and returns what it holds.

    With `room_id`, the track must have been drawn on that Room.
    """
    require(isinstance(data, (bytes, bytearray)), 'track must be bytes')
    require(HEADER_BYTES <= len(data) <= MAX_BYTES,
            'track is {} bytes; expected {} to {}'.format(len(data), HEADER_BYTES, MAX_BYTES))
    fields = struct.unpack_from(HEADER_FMT, data, 0)
    require(fields[0] == MAGIC, 'track is not LDEC')
    require(fields[1] == VERSION, 'track is LDEC v{}; only v{} is read'.format(fields[1], VERSION))
    bulb_count, key_count, loop_ticks, ticks_per_second, key = (
        fields[3], fields[4], fields[5], fields[6], fields[8])
    require(1 <= bulb_count <= MAX_BULBS, 'track has {} bulbs; expected 1 to {}'.format(bulb_count, MAX_BULBS))
    require(loop_ticks > 0 and ticks_per_second > 0, 'track has no loop length')
    expected = HEADER_BYTES + bulb_count * BULB_BYTES + key_count * KEY_BYTES
    require(len(data) == expected, 'track is {} bytes; its header says {}'.format(len(data), expected))
    if room_id is not None:
        require(key == room_key(room_id), 'track was not drawn on Room ' + room_id)
    low, high = fields[9:12], fields[12:15]
    require(all(math.isfinite(v) for v in low + high), 'track bounds are not finite')
    yard = 0
    sizes = set()
    key_base = HEADER_BYTES + bulb_count * BULB_BYTES
    for index in range(bulb_count):
        x, y, z, size, offset, count, flags = struct.unpack_from(
            BULB_FMT, data, HEADER_BYTES + index * BULB_BYTES)
        require(all(math.isfinite(v) and abs(v) <= MAX_COORDINATE for v in (x, y, z)),
                'bulb {} is not within {} m of the Room'.format(index, MAX_COORDINATE))
        require(all(low[axis] - BOUNDS_SLACK <= value <= high[axis] + BOUNDS_SLACK
                    for axis, value in enumerate((x, y, z))),
                'bulb {} lies outside the bounds the header gives'.format(index))
        require(math.isfinite(size) and MIN_HALF_SIZE <= size <= MAX_HALF_SIZE,
                'bulb {} half-size {} is outside {} to {} m'.format(index, size, MIN_HALF_SIZE, MAX_HALF_SIZE))
        require(count >= 1 and offset + count <= key_count, 'bulb {} keys are out of bounds'.format(index))
        previous = -1
        for k in range(count):
            tick = struct.unpack_from('<I', data, key_base + (offset + k) * KEY_BYTES)[0]
            require(previous <= tick <= loop_ticks, 'bulb {} keys are not in order within the loop'.format(index))
            previous = tick
        yard += 1 if flags & BULB_FLAG_YARD else 0
        sizes.add(round(size, 4))
    return {
        'bulbCount': bulb_count,
        'yardBulbCount': yard,
        'lightKeyCount': key_count,
        'loopSeconds': loop_ticks / ticks_per_second,
        'roomKey': key,
        'halfSizes': sorted(sizes),
        'byteCount': len(data),
    }
