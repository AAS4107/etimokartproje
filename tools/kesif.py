import re, sys, urllib.request
UA = "Mozilla/5.0 (compatible; EtimokartKesif/6.0)"
for u in sys.argv[1:]:
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25).read().decode("utf-8", "replace")
    except Exception as e:
        print("==", u, "HATA", repr(e)[:100]); continue
    print("==", u, len(b))
    n = 0
    for m in re.finditer(r"Fransızca|Arapça|Türkçe|etymology|Köken|köken", b):
        a = max(0, m.start() - 160)
        print("  >>", b[a:m.start() + 220].replace("\n", " ")[:380]); n += 1
        if n >= 5: break
    t = re.search(r"<title>(.*?)</title>", b, re.S); print("  title:", t.group(1)[:100] if t else None)
