# Annora Permanent — сайт

Одностраничный сайт на трёх языках, у каждого свой адрес: `/` — DE, `/uk/` — UA, `/en/` — EN. Файлы: `index.html`, `uk/index.html`, `en/index.html`, `impressum.html`, `datenschutz.html`, `styles.css`, `app.js`, `img/`, `fonts/`.

## Как править
- Тексты на трёх языках — объект `T` в `app.js`; цены, программа курса, отзывы — там же.
- Ссылки на Instagram/WhatsApp/Facebook/Telegram, акция и ID тегов Google — объект `CONFIG` в начале `app.js`.
- Разметку страницы править в `index.html` (немецкая версия = шаблон для всех языков); `uk/index.html` и `en/index.html` руками не править — они собираются.
- Title и description для поиска, микроразметка (BeautySalon) — в `tools/prerender.py` (`PAGES`, `seo_head`).
- Картинки — `img/*.webp` (карточки услуг 600×800, галерея 720×900), превью для мессенджеров — `img/og.jpg` 1200×630. При замене меняйте `?v=` в `app.js` и `index.html`, чтобы браузеры не держали старые.
- Локально: `python3 -m http.server 4173` в этой папке.

## SEO-сборка (после любых правок текстов или разметки)
```
python3 tools/prerender.py
```
Скрипт открывает страницу в Google Chrome без окна для каждого языка и сохраняет её уже с текстами внутри HTML, плюс title, description, canonical, hreflang, Open Graph и JSON-LD. Так поисковики видят тексты сразу, без выполнения JS. Если забыть запустить — посетители всё равно увидят новые тексты (их подставляет `app.js`), но в поиске останется старый снимок. Повторный запуск без правок файлы не меняет.

## Публикация
GitHub Pages: ветка `main`, корень. Любой `git push` в `main` обновляет сайт за 1–2 минуты. Заголовки из `_headers` GitHub Pages не применяет (они нужны, если сайт переедет на Netlify/Cloudflare); защита держится на CSP в `<meta>`.

## Запуск (17.11.2026) и что осталось
Сайт открыт для поиска: `noindex` снят с главной; Impressum и Datenschutz — `noindex, follow` (в поиске не нужны). Пометки «ENTWURF» и жёлтые `todo` убраны, хостинг в Datenschutz — GitHub Pages.

Осталось доделать (сейчас не видно на сайте):
- Impressum: USt-IdNr (§ 27a UStG) или указание на Kleinunternehmerregelung (§ 19 UStG); подтвердить членство в Handwerkskammer и Berufsbezeichnung.
- Юридическая проверка Impressum и Datenschutz.
- Google: принять AVV/DPA в Ads и Analytics; Analytics — срок хранения 2/14 мес., Google Signals выключены; в Ads проверить ремаркетинг/персонализацию.

## Аналитика
Теги загружаются только после «Принять» в баннере (Consent Mode v2): GTM `GTM-KB9NSLTW` (внутри него GA4) и отдельно из кода сайта Google Ads `AW-10978525985`. В GTM тега Ads нет — если добавить его туда, из `app.js` (`loadAds`) убрать, иначе будет двойной подсчёт. События кликов уходят в `dataLayer`: `whatsapp_click`, `instagram_click`, `facebook_click`, `appointment_click`, `training_click`, `structure_open`.
