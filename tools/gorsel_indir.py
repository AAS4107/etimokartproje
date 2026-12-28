#!/usr/bin/env python3
import io
import os
import urllib.parse
import urllib.request

from PIL import Image

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "kozmetik")
TEMEL = "https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/"
LISTE = {
    "tac": "Crown", "kupa": "Trophy", "roket": "Rocket", "elmas": "Gem stone", "ates": "Fire", "yildiz": "Glowing star",
    "simsek": "High voltage", "ejder": "Dragon", "kartal": "Eagle", "kurt": "Wolf", "aslan": "Lion", "kaplan": "Tiger face",
    "baykus": "Owl", "tilki": "Fox", "panda": "Panda", "kedi": "Cat face", "kelebek": "Butterfly", "tekboynuz": "Unicorn",
    "balina": "Spouting whale", "ahtapot": "Octopus", "gokkusagi": "Rainbow", "gezegen": "Ringed planet", "ay": "Crescent moon",
    "gunes": "Sun", "kale": "Castle", "kristal": "Crystal ball", "kitaplar": "Books", "tomar": "Scroll", "keman": "Violin",
    "davul": "Drum", "lale": "Tulip", "gul": "Rose", "cicek": "Cherry blossom", "yonca": "Four leaf clover",
    "kalkan": "Shield", "kilic": "Crossed swords", "pusula": "Compass", "capa": "Anchor", "ucurtma": "Kite", "hediye": "Wrapped gift",
}


def indir(ad, klasor):
    dosya = klasor.lower().replace(" ", "_") + "_3d.png"
    url = TEMEL + urllib.parse.quote(klasor) + "/3D/" + dosya
    with urllib.request.urlopen(url, timeout=30) as r:
        resim = Image.open(io.BytesIO(r.read())).convert("RGBA")
    resim.thumbnail((160, 160), Image.LANCZOS)
    resim.quantize(256, method=Image.Quantize.FASTOCTREE).save(os.path.join(KOK, ad + ".png"), optimize=True)


for ad, klasor in LISTE.items():
    try:
        indir(ad, klasor)
    except Exception as e:
        print("alınamadı:", ad, e)
