#!/bin/bash
# Netlify'a yuklenecek sifresiz paket + indirme sayfasi
set -e
K="$(cd "$(dirname "$0")/.." && pwd)"
S="$(mktemp -d)"
C=$S/acik; Y="$(realpath -m "${1:-$K/yayin/cikti}")"; mkdir -p $C/Etimokart $Y; rm -f $Y/Etimokart.zip
cd "$K"
cp -r server site tools README.md install.sh $C/Etimokart/
cd $C/Etimokart
if [ -n "$INDIR_KAYNAK" ]; then mkdir -p indir && cp "$INDIR_KAYNAK"/* indir/; fi
rm -rf server/tests server/yedek; rm -f server/*.db*; find . -name __pycache__ -prune -exec rm -rf {} +; rm -f server/olay.log
python3 - <<'PY'
def deg(p, a, b):
    s = open(p, 'rb').read(); assert a.encode() in s, (p, a); open(p, 'wb').write(s.replace(a.encode(), b.encode(), 1))
deg('install.sh', '\nETIMOKART_ADMIN_PASSWORD=Etimokart-Admin-2026\n', '\nETIMOKART_ADMIN_PASSWORD=\n')
deg('install.sh', 'ayar_yaz ETIMOKART_ADMIN_PASSWORD "Etimokart-Admin-2026"', 'ayar_yaz ETIMOKART_ADMIN_PASSWORD "$(python3 -c \'import secrets; print(secrets.token_urlsafe(12))\')"')
deg('server/etimokart_server.py', '"ETIMOKART_ADMIN_PASSWORD", "Etimokart-Admin-2026"', '"ETIMOKART_ADMIN_PASSWORD", ""')
deg('server/API.md', 'varsayılan `Etimokart-Admin-2026`', 'kurulumda rastgele üretilir')
deg('README.md', 'Şifre `Etimokart-Admin-2026` (', 'Şifre kurulumda rastgele üretilip ekrana yazılır (')
PY
cp README.md OKU.md
tar czf $S/acik.tgz OKU.md server site tools
python3 - $S <<'PY'
import base64, textwrap, sys
s = open('install.sh', encoding='utf-8').read(); m = '\n__YUK_BASLANGICI__\n'; i = s.rindex(m) + len(m)
b = base64.b64encode(open(sys.argv[1] + '/acik.tgz', 'rb').read()).decode()
open('install.sh', 'w', encoding='utf-8').write(s[:i] + '\n'.join(textwrap.wrap(b, 76)) + '\n')
PY
rm OKU.md; bash -n install.sh
cd $C && zip -qr $Y/Etimokart.zip Etimokart
cp $K/site/yazi/{baloo-2,nunito}-latin*-wght-normal.woff2 $Y/
cp $K/yayin/indir.html $Y/index.html
