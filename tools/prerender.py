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
           "desc": "Permanent Make-up in München: Powder Brows, Lippen, Wimpernkranz, Lidstrich, Korrektur & Entfernung. PMU Ausbildung im Einzelunterricht bei Anna Orlenko."},
    "uk": {"path": "/uk/", "file": "uk/index.html", "locale": "uk_UA",
           "title": "Перманентний макіяж у Мюнхені та навчання PMU | Annora Permanent",
           "desc": "Перманентний макіяж у Мюнхені: пудрові брови, губи, міжвійка, стрілки, корекція та видалення. Індивідуальне навчання PMU з Анною Орленко."},
    "en": {"path": "/en/", "file": "en/index.html", "locale": "en_GB",
           "title": "Permanent Make-up in Munich & PMU Training | Annora Permanent",
           "desc": "Permanent make-up in Munich: powder brows, lips, lash line, eyeliner, correction & removal. One-to-one PMU training with Anna Orlenko."},
}

L10N = {
    "de": {"job": "Permanent-Make-up-Artist und Trainerin", "awards": ["Top 10 der Artists Europas, Europa Beauty Festival 2018 (München)", "Champion der Ukraine im Permanent Make-up"],
           "svc": "Permanent Make-up", "train": "PMU Ausbildung", "city": "München", "about": ["Permanent Make-up", "Powder Brows", "Lippenpigmentierung", "Wimpernkranz", "PMU Ausbildung"]},
    "uk": {"job": "Майстер і тренер з перманентного макіяжу", "awards": ["Топ-10 майстрів Європи, Europa Beauty Festival 2018 (Мюнхен)", "Чемпіонка України з перманентного макіяжу"],
           "svc": "Перманентний макіяж", "train": "Навчання PMU", "city": "Мюнхен", "about": ["Перманентний макіяж", "Пудрові брови", "Перманентний макіяж губ", "Міжвійка", "Навчання PMU"]},
    "en": {"job": "Permanent make-up artist and trainer", "awards": ["Top 10 artists in Europe, Europa Beauty Festival 2018 (Munich)", "Champion of Ukraine in permanent make-up"],
           "svc": "Permanent make-up", "train": "PMU training", "city": "Munich", "about": ["Permanent make-up", "Powder brows", "Lip blush", "Lash line", "PMU training"]},
}
INLANG = {"de": "de-DE", "uk": "uk-UA", "en": "en-GB"}

def _txt(x):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", x)).split())

def _price(x):
    nums = re.findall(r"\d[\d\s\u202f\u00a0]*", _txt(x))
    return int(re.sub(r"\D", "", nums[-1])) if nums else None

def _rows(ul):
    out = []
    for a, b in re.findall(r"<li><span>(.*?)</span><b[^>]*>(.*?)</b></li>", ul, re.S):
        reg = re.search(r"<s>(.*?)</s>", b)          # во время акции берём обычную цену
        out.append((_txt(a), _price(reg.group(1) if reg else b)))
    return out

def parse_offers(dom):
    """Услуги и курсы с ценами — прямо из отрисованной страницы (цены правятся в app.js)."""
    cards = []
    for m in re.finditer(r'<article class="card">.*?<h3>([^<]*)</h3><p>([^<]*)</p><ul class="rows">(.*?)</ul>', dom, re.S):
        cards.append((_txt(m.group(1)), _txt(m.group(2)), _rows(m.group(3))))
    i = dom.find('id="formats"')
    formats = []
    for m in re.finditer(r'<div class="format"><h3>([^<]*)</h3><p>([^<]*)</p><ul class="rows">(.*?)</ul></div>', dom[i:], re.S):
        formats.append((_txt(m.group(1)), _txt(m.group(2)), _rows(m.group(3))))
        if len(formats) == 3:
            break
    return cards, formats

def schema_graph(lang, dom):
    p, L = PAGES[lang], L10N[lang]
    url = SITE + p["path"]
    salon, anna, site = SITE + "/#salon", SITE + "/#anna", SITE + "/#website"
    cards, formats = parse_offers(dom)
    offers = []
    for name, desc, rows in cards:
        for rname, price in rows:
            if price is None:
                continue
            key = re.split(r"[ ·&–]", name)[0].lower()
            full = name if len(rows) == 1 else (rname if key in rname.lower() else f"{name} – {rname}")
            offers.append({"@type": "Offer", "price": price, "priceCurrency": "EUR",
                           "itemOffered": {"@type": "Service", "name": full, "description": desc,
                                           "serviceType": L["svc"], "provider": {"@id": salon},
                                           "areaServed": {"@type": "City", "name": L["city"]}}})
    courses = []
    def course(cid, name, desc, offer, mode):
        if "PMU" not in name:
            name = f"{L['svc']}: {name}"
        c = {"@type": "Course", "@id": f"{url}#{cid}", "name": name, "description": desc, "inLanguage": INLANG[lang][:2],
             "provider": {"@id": salon}, "offers": offer,
             "hasCourseInstance": {"@type": "CourseInstance", "courseMode": mode, "instructor": {"@id": anna}}}
        if mode != "Online":
            c["hasCourseInstance"]["location"] = {"@id": salon}
        courses.append(c)
    if len(formats) == 3:
        (b_name, b_desc, b_rows), (s_name, s_desc, s_rows), (w_name, w_desc, w_rows) = formats
        if b_rows and b_rows[0][1]:
            course("basiskurs", b_name, b_desc, {"@type": "Offer", "price": b_rows[0][1], "priceCurrency": "EUR", "category": "Paid"}, "Blended")
        for k, (rname, price) in enumerate(s_rows):
            if price:
                online = re.search(r"online|онлайн", rname, re.I)
                course(f"einzelkurs-{k+1}", f"{s_name} – {rname}", s_desc,
                       {"@type": "Offer", "price": price, "priceCurrency": "EUR", "category": "Paid"}, "Online" if online else "Onsite")
        prices = [x for _, x in w_rows if x]
        if prices:
            course("weiterbildung", w_name, w_desc, {"@type": "AggregateOffer", "lowPrice": min(prices), "highPrice": max(prices),
                                                    "offerCount": len(prices), "priceCurrency": "EUR", "category": "Paid"}, "Onsite")
    graph = [
        {"@type": "BeautySalon", "@id": salon, "name": "Annora Permanent", "alternateName": "ANNORA Permanent",
         "url": url, "logo": {"@type": "ImageObject", "url": SITE + "/img/icon-512.png", "width": 512, "height": 512},
         "image": [SITE + "/img/hero.webp", SITE + "/img/og.jpg"], "description": p["desc"],
         "telephone": "+49 152 28742115", "email": "annorapermanent@gmail.com",
         "priceRange": "€€", "currenciesAccepted": "EUR",
         "openingHoursSpecification": [{"@type": "OpeningHoursSpecification",
             "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
             "opens": "10:00", "closes": "18:00"}],
         "address": {"@type": "PostalAddress", "streetAddress": "Gebsattelstraße 11", "postalCode": "81541",
                     "addressLocality": "München", "addressRegion": "Bayern", "addressCountry": "DE"},
         "hasMap": "https://www.google.com/maps/search/?api=1&query=Gebsattelstra%C3%9Fe+11%2C+81541+M%C3%BCnchen",
         "areaServed": {"@type": "City", "name": L["city"]},
         "founder": {"@id": anna}, "employee": {"@id": anna},
         "knowsLanguage": ["de", "uk", "ru", "en"], "knowsAbout": L["about"],
         "sameAs": ["https://www.instagram.com/annora_permanent/", "https://www.facebook.com/share/1CsFVmTBYj/",
                    "https://t.me/annorapermanentclients", "https://t.me/annorapermanetartists"],
         "hasOfferCatalog": {"@type": "OfferCatalog", "name": L["svc"], "itemListElement": offers}},
        {"@type": "Person", "@id": anna, "name": "Anna Orlenko", "jobTitle": L["job"], "image": SITE + "/img/hero.webp",
         "worksFor": {"@id": salon}, "award": L["awards"], "knowsAbout": L["about"],
         "knowsLanguage": ["de", "uk", "ru", "en"], "sameAs": ["https://www.instagram.com/annora_permanent/"]},
        {"@type": "WebSite", "@id": site, "url": SITE + "/", "name": "Annora Permanent",
         "inLanguage": ["de-DE", "uk-UA", "en-GB"], "publisher": {"@id": salon}},
        {"@type": "WebPage", "@id": url + "#webpage", "url": url, "name": p["title"], "description": p["desc"],
         "inLanguage": INLANG[lang], "isPartOf": {"@id": site}, "about": {"@id": salon},
         "primaryImageOfPage": {"@type": "ImageObject", "url": SITE + "/img/hero.webp"}},
    ] + courses
    return {"@context": "https://schema.org", "@graph": graph}

def seo_head(lang, dom=""):
    p = PAGES[lang]
    url = SITE + p["path"]
    e = lambda s: html.escape(s, quote=True)
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{PAGES[l]["path"]}">\n' for l in PAGES)
    alts += f'<link rel="alternate" hreflang="x-default" href="{SITE}/">\n'
    others = "".join(f'<meta property="og:locale:alternate" content="{PAGES[l]["locale"]}">\n' for l in PAGES if l != lang)
    ld = schema_graph(lang, dom)
    return ("<!--seo-->\n"
            f"<title>{e(p['title'])}</title>\n"
            f'<meta name="description" content="{e(p["desc"])}">\n'
            '<meta name="robots" content="index, follow, max-image-preview:large">\n'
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
    dom, n = re.subn(r"<!--seo-->.*?<!--/seo-->", lambda m: seo_head(lang, dom), dom, count=1, flags=re.S)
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
