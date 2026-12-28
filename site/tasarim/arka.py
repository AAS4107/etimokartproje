import urllib.parse


def svg(g, y, ic):
    return "url(\"data:image/svg+xml," + urllib.parse.quote(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g} {y}" preserveAspectRatio="xMidYMax slice">{ic}</svg>') + "\")"


def kart(x, y, aci, harf, renk="#fffdf5"):
    return (f'<g transform="translate({x} {y}) rotate({aci})"><rect y="7" width="66" height="78" rx="12" fill="#14163a"/>'
            f'<rect width="66" height="78" rx="12" fill="{renk}" stroke="#14163a" stroke-width="5"/>'
            f'<text x="33" y="54" text-anchor="middle" font-family="sans-serif" font-weight="800" font-size="42" fill="#14163a">{harf}</text></g>')


def bayrak(x, y, renk):
    return f'<path d="M{x} {y}v-70" stroke="#14163a" stroke-width="7" stroke-linecap="round"/><path d="M{x} {y - 70}l48 14-48 17z" fill="{renk}" stroke="#14163a" stroke-width="5" stroke-linejoin="round"/>'


DIYAR = svg(1440, 360,
    '<path fill="#fff" fill-opacity=".09" d="M0 240 150 90l120 120L430 40l190 210 150-140 170 150 190-200 190 180v120H0z"/>'
    '<path fill="#000" fill-opacity=".22" d="M0 250q180-90 380-20t420-10q190-80 380-5 130 50 260 10v135H0z"/>'
    + bayrak(250, 262, "#ff5a5f") + bayrak(1190, 232, "#ffc531")
    + '<path fill="#1c7d5a" stroke="#14163a" stroke-width="6" d="M-10 320q200-90 430-25t450 5q240-80 580 0v70H-10z"/>'
    + kart(70, 225, -12, "ğ") + kart(148, 250, 9, "ş", "#ffc531") + kart(1290, 218, 11, "ŋ") + kart(1215, 262, -7, "ı", "#3fb6ff")
    + '<path fill="#14663f" d="M0 345q360-50 720-5t720-5v25H0z"/>')

BULUT = svg(1440, 300, "".join(
    f'<path transform="translate({x} {y}) scale({s})" fill="#fff" fill-opacity="{o}" d="M30 80a30 30 0 0 1 6-59 45 45 0 0 1 84-4 34 34 0 0 1 24 63z"/>'
    for x, y, s, o in ((60, 40, 1.3, .13), (520, 130, .8, .09), (880, 20, 1, .11), (1140, 150, 1.2, .08))))

CSS = f'''
#arka::before {{ content: ""; position: absolute; left: 0; top: 4rem; width: 200%; height: 300px; background: {BULUT} 0 0 / 50% 100% repeat-x; animation: bulut 90s linear infinite; }}
#arka::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: min(38vh, 360px); background: {DIYAR} bottom center / cover no-repeat; }}
@keyframes bulut {{ to {{ transform: translateX(-50%); }} }}
html body[data-ekran="difficulty-screen"], html body[data-ekran="lives-screen"], html body[data-ekran="game-screen"] {{ --zemin1: #0f9d8a; --zemin2: #0b2f45; }}
html body[data-ekran="friends-screen"], html body[data-ekran="duel-screen"] {{ --zemin1: #d63a5c; --zemin2: #2a1038; }}
html body[data-ekran="shop-screen"] {{ --zemin1: #e0701a; --zemin2: #33163f; }}
html body[data-ekran="pass-screen"] {{ --zemin1: #7c3aed; --zemin2: #1b1147; }}
html body[data-ekran="leaderboard-screen"], html body[data-ekran="summary-screen"] {{ --zemin1: #b8860b; --zemin2: #261a45; }}
'''
