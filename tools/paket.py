#!/usr/bin/env python3
"""install.sh sonundaki paketi depodaki dosyalardan yeniden kurar."""
import base64
import gzip
import io
import os
import re
import tarfile
import textwrap

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ISARET = "\n__YUK_BASLANGICI__\n"


def sec(bilgi):
    ad = bilgi.name
    if ("__pycache__" in ad or ad.endswith(".pyc") or re.match(r"server/(tests|yedek)(/|$)", ad)
            or ad == "server/olay.log" or re.match(r"server/[^/]*\.db", ad)):
        return None
    bilgi.uid = bilgi.gid = 0
    bilgi.uname = bilgi.gname = ""
    bilgi.mtime = 0
    bilgi.mode = 0o755 if bilgi.isdir() or bilgi.mode & 0o100 else 0o644
    return bilgi


def paket():
    ham = io.BytesIO()
    with gzip.GzipFile(fileobj=ham, mode="wb", mtime=0, filename="") as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as t:
            t.add(os.path.join(KOK, "README.md"), "OKU.md", filter=sec)
            for d in ("server", "site", "tools"):
                t.add(os.path.join(KOK, d), d, filter=sec)
    return ham.getvalue()


def yaz():
    yol = os.path.join(KOK, "install.sh")
    with open(yol, encoding="utf-8") as f:
        s = f.read()
    i = s.rindex(ISARET) + len(ISARET)
    yeni = s[:i] + "\n".join(textwrap.wrap(base64.b64encode(paket()).decode(), 76)) + "\n"
    if yeni != s:
        with open(yol, "w", encoding="utf-8", newline="\n") as f:
            f.write(yeni)
    print("paket hazir:", len(yeni), "bayt")


if __name__ == "__main__":
    yaz()
