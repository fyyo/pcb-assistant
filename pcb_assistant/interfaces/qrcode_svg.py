"""Zero-dependency pure-Python QR Code (ISO/IEC 18004, Byte Mode, ECC-M) SVG generator.

Supports Versions 1-6 (up to 106 UTF-8 bytes), which covers all local LAN / Tailscale
mobile pairing URLs without any external packages or CDN calls.
"""
from __future__ import annotations

# (version, size, total_data_codewords, ec_codewords_per_block, num_blocks, alignment_centers)
# All entries are ISO/IEC 18004 Error Correction Level M.
_VERSION_SPECS: tuple[tuple[int, int, int, int, int, tuple[int, ...]], ...] = (
    (1, 21, 16, 10, 1, ()),
    (2, 25, 28, 16, 1, (6, 18)),
    (3, 29, 44, 26, 1, (6, 22)),
    (4, 33, 64, 18, 2, (6, 26)),
    (5, 37, 86, 24, 2, (6, 30)),
    (6, 41, 108, 16, 4, (6, 34)),
)

# Precompute GF(256) exp/log tables with primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11d)
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        root = _GF_EXP[i]
        nxt = [0] * (len(poly) + 1)
        for j, coef in enumerate(poly):
            nxt[j] ^= coef
            nxt[j + 1] ^= _gf_mul(coef, root)
        poly = nxt
    return poly


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    rem = [0] * ec_len
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        if factor:
            for i in range(ec_len):
                rem[i] ^= _gf_mul(gen[i + 1], factor)
    return rem


def _format_bits(ec_level_bits: int, mask_id: int) -> int:
    data = (ec_level_bits << 3) | mask_id
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ (0x537 if (rem >> 9) & 1 else 0)
    return ((data << 10) | rem) ^ 0x5412


def _encode_codewords(payload: bytes) -> tuple[int, int, tuple[int, ...], list[int]]:
    n = len(payload)
    spec = None
    for candidate in _VERSION_SPECS:
        # 4-bit mode (0100) + 8-bit length + 8*n data bits <= 8 * total_data_codewords
        if 4 + 8 + 8 * n <= 8 * candidate[2]:
            spec = candidate
            break
    if spec is None:
        raise ValueError(f"QR payload too long ({n} bytes > 106 bytes)")
    ver, size, data_cap, ec_per_block, num_blocks, align = spec

    bits: list[int] = []

    def _push(val: int, width: int) -> None:
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    _push(0b0100, 4)  # Byte mode
    _push(n, 8)
    for b in payload:
        _push(b, 8)
    # Terminator (up to 4 zero bits)
    term = min(4, data_cap * 8 - len(bits))
    _push(0, term)
    # Pad to byte boundary
    while len(bits) % 8:
        bits.append(0)

    data_bytes: list[int] = []
    for i in range(0, len(bits), 8):
        val = 0
        for b in bits[i:i + 8]:
            val = (val << 1) | b
        data_bytes.append(val)

    pad_cycle = (0xEC, 0x11)
    idx = 0
    while len(data_bytes) < data_cap:
        data_bytes.append(pad_cycle[idx & 1])
        idx += 1

    # Split into equal blocks (all v1-v6 ECC-M have evenly divisible block lengths)
    block_len = data_cap // num_blocks
    blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    for i in range(num_blocks):
        blk = data_bytes[i * block_len:(i + 1) * block_len]
        blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_per_block))

    interleaved: list[int] = []
    for i in range(block_len):
        for blk in blocks:
            interleaved.append(blk[i])
    for i in range(ec_per_block):
        for ec in ec_blocks:
            interleaved.append(ec[i])
    return ver, size, align, interleaved


def _build_matrix(text: str) -> list[list[bool]]:
    payload = text.encode("utf-8")
    ver, size, align, codewords = _encode_codewords(payload)

    modules: list[list[bool]] = [[False] * size for _ in range(size)]
    is_func: list[list[bool]] = [[False] * size for _ in range(size)]

    def _set_func(r: int, c: int, dark: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            modules[r][c] = dark
            is_func[r][c] = True

    # Finder patterns + separators
    for fr, fc in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = fr + dr, fc + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                else:
                    dark = False
                _set_func(r, c, dark)

    # Timing patterns
    for i in range(8, size - 8):
        dark = (i % 2) == 0
        _set_func(6, i, dark)
        _set_func(i, 6, dark)

    # Alignment patterns (v2-v6)
    for ar in align:
        for ac in align:
            if is_func[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    _set_func(ar + dr, ac + dc, dark)

    # Reserve format info areas & dark module
    for i in range(9):
        if i != 6:
            _set_func(8, i, False)
            _set_func(i, 8, False)
    for i in range(8):
        _set_func(8, size - 1 - i, False)
    for i in range(7):
        _set_func(size - 1 - i, 8, False)
    _set_func(4 * ver + 9, 8, True)

    # Place data bits in upward/downward 2-column zig-zag
    bit_stream: list[bool] = []
    for cw in codewords:
        for shift in range(7, -1, -1):
            bit_stream.append(bool((cw >> shift) & 1))

    bit_idx = 0
    upward = True
    col = size - 1
    while col >= 1:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not is_func[r][c]:
                    modules[r][c] = bit_stream[bit_idx] if bit_idx < len(bit_stream) else False
                    bit_idx += 1
        upward = not upward
        col -= 2

    # Choose best mask (0..7) by minimal penalty
    mask_fns = (
        lambda r, c: (r + c) % 2 == 0,
        lambda r, c: r % 2 == 0,
        lambda r, c: c % 3 == 0,
        lambda r, c: (r + c) % 3 == 0,
        lambda r, c: (r // 2 + c // 3) % 2 == 0,
        lambda r, c: ((r * c) % 2 + (r * c) % 3) == 0,
        lambda r, c: (((r * c) % 2 + (r * c) % 3) % 2) == 0,
        lambda r, c: (((r + c) % 2 + (r * c) % 3) % 2) == 0,
    )

    def _apply_format(mat: list[list[bool]], mask_id: int) -> None:
        # ECC Level M indicator bits = 0b00
        fb = _format_bits(0b00, mask_id)
        for i in range(6):
            mat[8][i] = bool((fb >> (14 - i)) & 1)
        mat[8][7] = bool((fb >> 8) & 1)
        mat[8][8] = bool((fb >> 7) & 1)
        mat[7][8] = bool((fb >> 6) & 1)
        for i in range(6):
            mat[5 - i][8] = bool((fb >> (5 - i)) & 1)
        for i in range(7):
            mat[size - 1 - i][8] = bool((fb >> (14 - i)) & 1)
        for i in range(8):
            mat[8][size - 8 + i] = bool((fb >> (7 - i)) & 1)

    def _penalty(mat: list[list[bool]]) -> int:
        score = 0
        # Adjacent runs in rows & cols
        for r in range(size):
            run_c = 1
            for c in range(1, size):
                if mat[r][c] == mat[r][c - 1]:
                    run_c += 1
                    if run_c == 5:
                        score += 3
                    elif run_c > 5:
                        score += 1
                else:
                    run_c = 1
        for c in range(size):
            run_r = 1
            for r in range(1, size):
                if mat[r][c] == mat[r - 1][c]:
                    run_r += 1
                    if run_r == 5:
                        score += 3
                    elif run_r > 5:
                        score += 1
                else:
                    run_r = 1
        # 2x2 blocks
        for r in range(size - 1):
            for c in range(size - 1):
                v = mat[r][c]
                if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                    score += 3
        return score

    best_mat = None
    best_pen = 10**9
    for mask_id, fn in enumerate(mask_fns):
        cand = [
            [
                (not modules[r][c]) if (not is_func[r][c] and fn(r, c)) else modules[r][c]
                for c in range(size)
            ]
            for r in range(size)
        ]
        _apply_format(cand, mask_id)
        pen = _penalty(cand)
        if pen < best_pen:
            best_pen = pen
            best_mat = cand

    assert best_mat is not None
    return best_mat


def render_qr_svg(text: str, *, border: int = 3, pixel_size: int = 168) -> str:
    """Return a crisp, self-contained inline SVG QR code for ``text``."""
    mat = _build_matrix(text)
    size = len(mat)
    vb = size + border * 2
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}" '
        f'width="{pixel_size}" height="{pixel_size}" shape-rendering="crispEdges" role="img" aria-label="QR Code">',
        f'<rect width="{vb}" height="{vb}" fill="#ffffff"/>',
        '<path fill="#0f172a" d="',
    ]
    cmds: list[str] = []
    for r in range(size):
        row = mat[r]
        c = 0
        while c < size:
            if row[c]:
                start = c
                while c < size and row[c]:
                    c += 1
                cmds.append(f"M{start + border},{r + border}h{c - start}v1h-{c - start}z")
            else:
                c += 1
    parts.append("".join(cmds))
    parts.append('"/></svg>')
    return "".join(parts)
