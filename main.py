import os

# Translate tables over the bytewise difference of neighbouring letters:
# a zero difference means "same letter as before", anything else is a
# run start.  START maps a difference to 1 at run starts and 0 elsewhere;
# SAME maps it to 1 where the letter repeats the previous one.
START = b"\x00" + b"\x01" * 255
SAME = b"\x01" + b"\x00" * 255


def encode(data, check_long=True):
    """Run-length encode lowercase letters, e.g. b'aaabbc' -> b'a3b2c1'.

    The whole line is treated as one big integer whose bytes are the
    letters.  XOR with itself shifted by one byte marks every run
    start; AND-ing shifted copies of the "same as previous" mask
    finds, for each k, the starts of runs at least k long, and adding
    those 0/1 masks into a digit integer counts each run in parallel,
    one byte per position, all inside C loops.  Masking the letters
    down to run starts and deleting the zero bytes then leaves
    letter/count pairs.  Counts of 10..99 ride in a single byte above
    the letter range and are expanded by replace() at the end; runs
    of 100 or more (rare) are cut out and written directly, with the
    stretches between them encoded by recursion.
    """
    n = len(data)
    if n == 0:
        return b""
    if data[0] == data[-1] and data == data[:1] * n:
        return data[:1] + str(n).encode()
    whole = int.from_bytes(data, "big")
    diff = (whole ^ (whole >> 8)).to_bytes(n, "big")
    if b"\x00" not in diff:
        # Every run has length 1: just interleave the count.
        out = bytearray(2 * n)
        out[::2] = data
        out[1::2] = b"1" * n
        return bytes(out)
    starts = diff.translate(START)
    same = int.from_bytes(diff.translate(SAME), "big")
    starts_int = int.from_bytes(starts, "big")
    at_least = starts_int
    digit = starts_int * 49  # b'1' at each run start, 0 elsewhere
    shifted = same
    longest = 1
    for k in range(2, 100):
        shifted <<= 8
        at_least &= shifted
        if not at_least:
            break
        if k == 10 and check_long:
            # Any run of 100+?  AND together blocks of consecutive
            # "same" flags covering the 99 repeats after a start:
            # 99 = 64 + 32 + 2 + 1, at offsets 1, 65, 97, 99.
            s2 = same & (same << 8)
            s4 = s2 & (s2 << 16)
            s8 = s4 & (s4 << 32)
            s16 = s8 & (s8 << 64)
            s32 = s16 & (s16 << 128)
            s64 = s32 & (s32 << 256)
            cover = (s64 << 8) & (s32 << 520) & (s2 << 776) & (same << 792)
            long_starts = (starts_int & cover).to_bytes(n, "big")
            pos = long_starts.find(b"\x01")
            if pos != -1:
                pieces = []
                prev = 0
                while pos != -1:
                    end = starts.find(b"\x01", pos + 1)
                    if end == -1:
                        end = n
                    if pos > prev:
                        pieces.append(encode(data[prev:pos], False))
                    pieces.append(data[pos:pos + 1] + str(end - pos).encode())
                    prev = end
                    pos = long_starts.find(b"\x01", end)
                if prev < n:
                    pieces.append(encode(data[prev:], False))
                return b"".join(pieces)
        # At k == 10 jump the count byte from b'9' (57) to 166, so a
        # count of 10..99 sits in one byte (156 + count) that no
        # letter can collide with; smaller counts stay ASCII digits.
        digit += at_least * 109 if k == 10 else at_least
        longest = k
    out = bytearray(2 * n)
    out[::2] = (whole & (starts_int * 255)).to_bytes(n, "big")
    out[1::2] = digit.to_bytes(n, "big")
    # Deleting the zero bytes in place on the bytearray avoids first
    # copying it into a bytes object of the same size.
    result = out.translate(None, b"\x00")
    if longest >= 10:
        expansions = [(bytes([value]), str(value - 156).encode())
                      for value in range(166, 157 + longest)]
        for packed, spelled in expansions:
            result = result.replace(packed, spelled)
    return result


name = os.listdir("/input")[0]
with open("/input/" + name, "rb") as handle:
    line = handle.read()
if line.endswith(b"\n"):
    line = line[:-1]
    if line.endswith(b"\r"):
        line = line[:-1]
stem = name[:-3] if name.endswith(".in") else name
with open("/output/" + stem + ".out", "wb") as handle:
    handle.write(encode(line))
