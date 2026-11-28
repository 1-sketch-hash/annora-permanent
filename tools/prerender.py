#!/usr/bin/env python3
"""Пререндер для SEO: кладёт все тексты сайта прямо в HTML для трёх языков.

Запуск (из корня проекта, нужен Google Chrome):
    python3 tools/prerender.py

Что делает: поднимает локальный сервер, открывает index.html в Chrome без окна
для de / uk / en, сохраняет готовую страницу (после работы app.js) и дописывает
в <head> title, description, canonical, hreflang, Open Graph и микроразметку.
Результат: index.html (DE), uk/index.html, en/index.html.

Запускать после любых правок текстов в app.js или разметки в index.html.
Если забыть — сайт всё равно покажет новые тексты (app.js перерисовывает
страницу при загрузке), но поисковики увидят старый снимок.
"""
import functools, html, http.server, json, os, pathlib, re, shutil, socketserver
import subprocess, sys, tempfile, threading

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://annorapermanent.com"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

PAGES = {
    "de": {"path": "/", "file": "index.html", "locale": "de_DE",
           "title": "Permanent Make-up München & PMU Ausbildung | Annora Permanent",
           "desc": "Permanent Make-up in München: Augenbrauen, Lippen, Wimpernkranz, Korrektur und Entfernung. PMU Ausbildung für Einsteiger und Profis bei Anna – über 12 Jahre Erfahrung."},
    "uk": {"path": "/uk/", "file": "uk/index.html", "locale": "uk_UA",
           "title": "Перманентний макіяж у Мюнхені та навчання PMU | Annora Permanent",
           "desc": "Перманентний макіяж у Мюнхені: брови, губи, міжвійка, корекція та видалення. Навчання PMU для початківців і майстрів у Анни — понад 12 років досвіду."},
    "en": {"path": "/en/", "file": "en/index.html", "locale": "en_GB",
           "title": "Permanent Make-up in Munich & PMU Training | Annora Permanent",
           "desc": "Permanent make-up in Munich: brows, lips, lash line, correction and removal. PMU training for beginners and professionals with Anna – over 12 years of experience."},
}

def seo_head(lang):
    p = PAGES[lang]
    url = SITE + p["path"]
    e = lambda s: html.escape(s, quote=True)
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{PAGES[l]["path"]}">\n' for l in PAGES)
    alts += f'<link rel="alternate" hreflang="x-default" href="{SITE}/">\n'
    others = "".join(f'<meta property="og:locale:alternate" content="{PAGES[l]["locale"]}">\n' for l in PAGES if l != lang)
    ld = {
        "@context": "https://schema.org",
        "@type": "BeautySalon",
        "@id": SITE + "/#salon",
        "name": "Annora Permanent",
        "url": url,
        "image": SITE + "/img/og.jpg",
        "description": p["desc"],
        "telephone": "+49 152 28742115",
        "email": "annorapermanent@gmail.com",
        "priceRange": "€€",
        "address": {"@type": "PostalAddress", "streetAddress": "Gebsattelstraße 11",
                    "postalCode": "81541", "addressLocality": "München", "addressCountry": "DE"},
        "areaServed": {"@type": "City", "name": "München"},
        "founder": {"@type": "Person", "name": "Anna Orlenko"},
        "knowsLanguage": ["de", "uk", "ru", "en"],
        "sameAs": ["https://www.instagram.com/annora_permanent/",
                   "https://www.facebook.com/share/1CsFVmTBYj/"],
    }
    return ("<!--seo-->\n"
            f"<title>{e(p['title'])}</title>\n"
            f'<meta name="description" content="{e(p["desc"])}">\n'
            f'<link rel="canonical" href="{url}">\n' + alts +
            '<meta property="og:type" content="website">\n'
            '<meta property="og:site_name" content="Annora Permanent">\n'
            f'<meta property="og:title" content="{e(p["title"])}">\n'
            f'<meta property="og:description" content="{e(p["desc"])}">\n'
            f'<meta property="og:url" content="{url}">\n'
            f'<meta property="og:image" content="{SITE}/img/og.jpg">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:locale" content="{p["locale"]}">\n' + others +
            '<meta name="twitter:card" content="summary_large_image">\n'
            '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>\n"
            "<!--/seo-->")

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=str(ROOT))
    srv = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

def dump(url):
    prof = tempfile.mkdtemp(prefix="prerender-")
    try:
        out = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run",
                              "--no-default-browser-check", f"--user-data-dir={prof}",
                              "--virtual-time-budget=4000", "--dump-dom", url],
                             capture_output=True, text=True, timeout=90)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    dom = out.stdout
    if "<html" not in dom or 'id="cards"' not in dom:
        sys.exit(f"Chrome не вернул страницу для {url}\n{out.stderr[-800:]}")
    return dom

def finish(dom, lang):
    sub = lang != "de"
    dom = re.sub(r"^\s*<!doctype html>\s*", "", dom, flags=re.I)   # doctype добавим сами
    # служебное состояние, которое скрипт ставит при загрузке
    dom = dom.replace('class="consent open"', 'class="consent"')
    dom = re.sub(r'(<b data-u="[dhms]">)\d+(</b>)', r"\g<1>00\2", dom)   # таймер акции — его заполняет app.js
    dom = re.sub(r"\s+</body>", "\n</body>", dom.strip())   # Chrome добавляет перевод строки при каждом прогоне
    # <html>: язык и базовый путь для вложенных страниц
    dom = re.sub(r"<html[^>]*>", f'<html lang="{lang}"' + (' data-base="../"' if sub else "") + ">", dom, count=1)
    # SEO-блок в <head>
    dom, n = re.subn(r"<!--seo-->.*?<!--/seo-->", lambda m: seo_head(lang), dom, count=1, flags=re.S)
    assert n == 1, "нет маркеров <!--seo--> в index.html"
    if sub:   # пути к файлам из папки /uk/ и /en/
        dom = re.sub(r'(src|href)="(?=(img/|fonts/|styles\.css|app\.js|impressum\.html|datenschutz\.html))', r'\1="../', dom)
    # проверка: в тексте страницы нет пустых мест с data-i18n
    empty = re.findall(r'data-i18n="([^"]+)"[^>]*></', dom)
    empty = [k for k in empty if k not in ("note", "tg.personal")]
    if empty:
        print(f"  внимание ({lang}): пустые тексты {sorted(set(empty))}")
    return "<!doctype html>\n" + dom + "\n"

def main():
    if not pathlib.Path(CHROME).exists():
        sys.exit("Не найден Google Chrome: " + CHROME)
    srv = serve()
    port = srv.server_address[1]
    try:
        pages = {l: finish(dump(f"http://127.0.0.1:{port}/index.html?lang={l}"), l) for l in PAGES}
    finally:
        srv.shutdown()
    for l, s in pages.items():
        f = ROOT / PAGES[l]["file"]
        f.parent.mkdir(exist_ok=True)
        f.write_text(s, encoding="utf-8")
        print(f"готово: {PAGES[l]['file']} ({len(s)//1024} КБ)")

if __name__ == "__main__":
    main()
