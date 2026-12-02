"""Bounded host FileControl READ transport. Never sends a file write or delete.

FileControl has no range-read command. Limits here bound the whole response;
they cannot undo the device's initial read or make partition switching risk-free.
"""
import math
import re
import struct
import time

HEADER = struct.Struct("<IHHBBBB")
MAX_PACKET = 0x100000
CHUNK = 0x8000
BOOT_UNIT = 128 * 1024
MAX_BOOT_BYTES = 255 * BOOT_UNIT


class AcquisitionError(RuntimeError):
    pass


def boot_capacity(size):
    if not BOOT_UNIT <= size <= MAX_BOOT_BYTES or size % BOOT_UNIT:
        raise AcquisitionError("B0 announced capacity is not a valid BOOT_SIZE_MULT capacity")


def read_file(device, path, sink, *, max_bytes, seconds=120, size_check=None,
              clock=time.monotonic, on_size=None):
    """One request, no retries. Failure leaves the sequence unusable for more reads.

    Response headers announce remaining bytes, not a separate file-size probe.
    The initial header may arrive after the camera has already read its first block.
    Caller must stop this service session after any error and retain host fragments.
    """
    if path not in ("/version.txt", "/dev/nflashaB0", "/dev/nflashaB1"):
        raise ValueError("Path outside boot acquisition allowlist")
    return _read_file(device, path, sink, max_bytes=max_bytes, seconds=seconds,
                      size_check=size_check, clock=clock, on_size=on_size)


def read_runtime_file(device, path, sink, *, expected_bytes):
    """Read one owned diagnostic file, after caller verifies current tmpfs mount.

    This does not permit arbitrary paths or pseudo-files. A failure requires
    ending the service session, just as with the boot acquisition transport.
    """
    if not re.fullmatch(r'/tmp_network/(?:zvcolor_[0-9a-f]{16}/hello\.elf|zvdmm_[0-9a-f]{16}/reader\.elf|zvheader_[0-9a-f]{16}/read\.elf)', path):
        raise ValueError('Path outside diagnostic-file allowlist')
    if type(expected_bytes) is not int or not 0 < expected_bytes <= 8192:
        raise ValueError('Invalid diagnostic length')
    def check(size):
        if size != expected_bytes:
            raise AcquisitionError('Diagnostic file size differs from upload')
    return _read_file(device, path, sink, max_bytes=expected_bytes, seconds=20,
                      size_check=check)


def _read_file(device, path, sink, *, max_bytes, seconds=120, size_check=None,
               clock=time.monotonic, on_size=None):
    if type(max_bytes) is not int or not 0 < max_bytes <= MAX_BOOT_BYTES:
        raise ValueError("Invalid response limit")
    if not math.isfinite(seconds) or not 0 < seconds <= 600:
        raise ValueError("Invalid transfer deadline")
    name = path.encode("ascii")
    name += b"\0" * (4 - len(name) % 4)
    request = struct.pack("<HH", 2, len(name)) + name
    sequence = device._sequence
    if not 0 <= sequence <= 0xffff:
        raise AcquisitionError("Invalid service sequence")
    deadline = clock() + seconds
    driver = device.driver
    # Header is identical to PMCA's READ request, with no offset/length fields.
    driver.write(HEADER.pack(len(request), 0xff01, sequence, 0, 0, 0, 0) + request)

    def receive(n, *, delimiter=False):
        remaining = deadline - clock()
        if remaining <= 0:
            raise AcquisitionError("Transfer deadline exceeded")
        block = driver.read(n, timeout=max(1, min(5000, int(remaining * 1000))))
        if not isinstance(block, bytes) or len(block) > n:
            raise AcquisitionError("Invalid USB read length")
        if not block and not delimiter:
            raise AcquisitionError("Empty read before response completion")
        return block

    def exact(n):
        result = bytearray()
        while len(result) < n:
            result.extend(receive(n - len(result)))
        return bytes(result)

    def output(data):
        if data and sink.write(data) != len(data):
            raise AcquisitionError("Short host file write")

    minimum = 0 if driver.getId()[1] == 0x0336 else 0x200
    count = 0
    total = None
    while True:
        initial = exact(max(HEADER.size, minimum))
        size, pfunc, received_sequence, version, micon, offset, response = HEADER.unpack_from(initial)
        if received_sequence != sequence:
            raise AcquisitionError("Wrong service sequence")
        if total is None:
            if size > max_bytes:
                raise AcquisitionError("Announced response exceeds acquisition limit")
            if size_check is not None:
                size_check(size)
            total = size
            if on_size is not None:
                on_size(total)
        elif size != total - count:
            raise AcquisitionError("Inconsistent remaining response length")
        payload_size = min(size, MAX_PACKET)
        inline_capacity = max(minimum - HEADER.size, 0)
        inline = min(inline_capacity, payload_size)
        output(initial[HEADER.size:HEADER.size + inline])
        count += inline
        done = inline_capacity
        chunk_length = CHUNK - minimum
        while done < payload_size:
            length = min(payload_size - done, chunk_length)
            received = 0
            while received < length:
                block = receive(length - received)
                output(block)
                received += len(block)
                count += len(block)
            done += length
            if not length & (0x200 - 1):
                # PMCA framing consumes a USB delimiter here. A zero-length
                # USB packet is valid for the delimiter, but not for body data.
                receive(0x200, delimiter=True)
            chunk_length = CHUNK
        if size <= MAX_PACKET:
            break
    if count != total:
        raise AcquisitionError("Response byte count mismatch")
    if response != 1:
        raise AcquisitionError(f"FileControl READ failed: {response}")
    device._sequence += 1
    return count
