import sys, urllib.request, urllib.parse
UA = "Mozilla/5.0 (compatible; EtimokartKesif/6.0)"
for u in sys.argv[1:]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25)
        b = r.read().decode("utf-8", "replace")
        print("==", u, r.status, len(b)); print(b[:700].replace("\n", " "))
    except Exception as e:
        body = ""
        try: body = e.read().decode("utf-8", "replace")[:200].replace("\n", " ")
        except Exception: pass
        print("==", u, "HATA", repr(e)[:150], body)
