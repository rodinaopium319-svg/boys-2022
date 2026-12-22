#!/usr/bin/env python3
"""Rebuild an Electron app.asar with byte-level replacements, keeping offsets valid."""
import json, struct, sys, os

def parse_header(f):
    h = f.read(16)
    u = struct.unpack('<IIII', h)
    header = json.loads(f.read(u[3]).decode('utf-8'))
    base = 8 + u[1]
    return header, base, u

def collect(node, path='', out=None):
    if out is None: out = []
    for name, meta in node.get('files', {}).items():
        p = path + '/' + name
        if 'files' in meta:
            collect(meta, p, out)
        else:
            out.append((p, meta))
    return out

def main(src, dst, rules):
    with open(src, 'rb') as f:
        header, base, u = parse_header(f)
        entries = collect(header)
        entries.sort(key=lambda e: int(e[1].get('offset', 0)))
        total = os.path.getsize(src)
        # data section runs from base to EOF
        with open(dst, 'wb') as o:
            # placeholder header, written at the end
            o.write(b'\x00' * base)
            pos = base
            changed = 0
            for path, meta in entries:
                if meta.get('unpacked') or 'link' in meta:
                    continue
                size = int(meta.get('size', 0))
                off = int(meta.get('offset', 0))
                if size <= 0:
                    continue
                f.seek(base + off)
                data = f.read(size)
                if path in rules:
                    new = data
                    for old, rep in rules[path]:
                        if old in new:
                            n = new.count(old)
                            new = new.replace(old, rep)
                            print("  patched %-28s %-46r x%d" % (path, old[:40], n))
                            changed += 1
                        else:
                            print("  !! NOT FOUND in %s: %r" % (path, old[:60]))
                    data = new
                o.write(data)
                meta['offset'] = str(pos - base)
                meta['size'] = len(data)
                if 'integrity' in meta:
                    del meta['integrity']
                pos += len(data)
            # write header
            hjson = json.dumps(header, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
            pad = (4 - (len(hjson) % 4)) % 4
            hjson_padded = hjson + b'\x00' * pad
            u1 = len(hjson_padded) + 8
            u2 = len(hjson_padded) + 4
            u3 = len(hjson)
            o.seek(0)
            o.write(struct.pack('<IIII', 4, u1, u2, u3))
            o.write(hjson_padded)
            assert o.tell() == base, (o.tell(), base)
    print("changed entries:", changed)

if __name__ == '__main__':
    src, dst, rules_json = sys.argv[1], sys.argv[2], sys.argv[3]
    rules = json.load(open(rules_json, encoding='utf-8'))
    rules = {k: [(a.encode(), b.encode()) for a, b in v] for k, v in rules.items()}
    main(src, dst, rules)
