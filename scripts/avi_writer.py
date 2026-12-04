import io
import struct


def write_mjpeg_avi(output_path: str, jpeg_frames: list[bytes], width: int, height: int, fps: int):
    num_frames = len(jpeg_frames)
    usec_per_frame = int(1_000_000 / fps)
    max_frame_size = max(len(f) for f in jpeg_frames)

    movi_buf = io.BytesIO()
    movi_buf.write(b"movi")
    idx_entries = []
    offset = 4
    for frame in jpeg_frames:
        size = len(frame)
        movi_buf.write(b"00dc")
        movi_buf.write(struct.pack("<I", size))
        movi_buf.write(frame)
        pad = size & 1
        if pad:
            movi_buf.write(b"\x00")
        idx_entries.append((b"00dc", 0x10, offset, size))
        offset += 8 + size + pad
    movi_data = movi_buf.getvalue()

    idx_buf = io.BytesIO()
    for cid, flags, off, sz in idx_entries:
        idx_buf.write(cid)
        idx_buf.write(struct.pack("<III", flags, off, sz))
    idx_data = idx_buf.getvalue()

    avih = struct.pack(
        "<14I", usec_per_frame, max_frame_size * fps, 0, 0x10,
        num_frames, 0, 1, max_frame_size, width, height, 0, 0, 0, 0,
    )
    strh = (
        b"vidsMJPG"
        + struct.pack("<IHHIIIIIIII", 0, 0, 0, 0, 1, fps, 0, num_frames, max_frame_size, 0, 0)
        + struct.pack("<hhhh", 0, 0, width, height)
    )
    strf = struct.pack("<IiiHH4sIiiII", 40, width, height, 1, 24, b"MJPG", width * height * 3, 0, 0, 0, 0)

    def make_chunk(tag: bytes, payload: bytes) -> bytes:
        pad = b"\x00" if (len(payload) & 1) else b""
        return tag + struct.pack("<I", len(payload)) + payload + pad

    def make_list(lt: bytes, payload: bytes) -> bytes:
        body = lt + payload
        pad = b"\x00" if (len(body) & 1) else b""
        return b"LIST" + struct.pack("<I", len(body)) + body + pad

    strl = make_list(b"strl", make_chunk(b"strh", strh) + make_chunk(b"strf", strf))
    hdrl = make_list(b"hdrl", make_chunk(b"avih", avih) + strl)
    movi_list = b"LIST" + struct.pack("<I", len(movi_data)) + movi_data
    idx1_chunk = make_chunk(b"idx1", idx_data)
    riff_body = b"AVI " + hdrl + movi_list + idx1_chunk

    with open(output_path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", len(riff_body)))
        f.write(riff_body)
