import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))
from llb.dat.archive import DatArchive
CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
MATS = ['31005ADA', '31005AD9', '31005B04', '31005B07', '3100740F', '3100052D']

def props(d, did):
    pos = 8
    out = {}
    for _ in range(struct.unpack_from('<I', d, 4)[0]):
        key, kind = struct.unpack_from('<IH', d, pos)
        size, = struct.unpack_from('<I', d, pos + 6)
        if kind == 0x3E8:
            n = d[pos + 10]
            entries = [struct.unpack_from('<3f', d, pos + 11 + 12 * i) for i in range(n)]
            out[key] = entries
            pos += 11 + 12 * n
        else:
            out[key] = d[pos + 10:pos + 10 + size]
            pos += 15 + size
    return out

with DatArchive(CLIENT / 'client_general.dat') as g:
    for mat in MATS:
        raw = g.read(int(mat, 16))
        if not raw:
            print(mat, 'fehlt'); continue
        _, shader, sel, count = struct.unpack_from('<4I', raw)
        print(f'== {mat} shader {shader:08X} sel {sel:08X}')
        for sid in struct.unpack_from(f'<{count}I', raw, 16):
            d = g.read(sid)
            p = props(d, sid)
            alb = p.get(0xBB8, b'').hex()
            sec = p.get(0xBB9, b'').hex()
            nrm = p.get(0xBC3, b'').hex()
            uv = {k: [tuple(round(v, 3) for v in e) for e in p.get(k, [])] for k in (0x3E8, 0x3EB, 0x3EC)}
            print(f'  {sid:08X} alb {alb} sec {sec} nrm {nrm} uv {uv}')
