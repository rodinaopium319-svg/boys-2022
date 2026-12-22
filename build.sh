#!/usr/bin/env bash
# Rebuild the patched portable app from the original WhatsApp 2.2242.6 installer.
# usage: bash build.sh [path/to/WhatsAppSetup.exe]
set -euo pipefail
cd "$(dirname "$0")"
SETUP="${1:-WhatsAppSetup.exe}"
[ -f "$SETUP" ] || { echo "missing $SETUP"; exit 1; }

python3 - "$SETUP" <<'PY'
import io, sys, zipfile, struct
data = open(sys.argv[1], 'rb').read()
# find the Squirrel package (a zip) inside the PE
pos = [i for i in range(len(data)) if data.startswith(b'PK\x05\x06', i)]
for p in pos:
    sig, d1, d2, n1, n2, cd_size, cd_off, clen = struct.unpack('<IHHHHIIH', data[p:p+22])
    start = (p - cd_size) - cd_off
    if start < 0 or data[start:start+4] != b'PK\x03\x04':
        continue
    try:
        z = zipfile.ZipFile(io.BytesIO(data[start:p+22+clen]))
    except Exception:
        continue
    names = z.namelist()
    nupkg = [n for n in names if n.endswith('.nupkg')]
    if nupkg:
        open('WhatsApp.nupkg', 'wb').write(z.read(nupkg[0]))
        print('nupkg:', nupkg[0])
        break
PY

mkdir -p app && (cd app && unzip -oq ../WhatsApp.nupkg)
mkdir -p out && rm -rf out/Boys2022
cp -r app/lib/net45 out/Boys2022
python3 patch_asar.py app/lib/net45/resources/app.asar out/Boys2022/resources/app.asar rules.json
cp assets/boys2022.ico out/Boys2022/resources/boys2022.ico
cp extra/* out/Boys2022/ 2>/dev/null || true
(cd out && 7z a -t7z -mx=3 -mmt=8 -y Boys2022-full.7z Boys2022)
echo "done: out/Boys2022-full.7z"
