# Annora Permanent — сайт

Одностраничный сайт на трёх языках, у каждого свой адрес: `/` — DE, `/uk/` — UA, `/en/` — EN. Файлы: `index.html`, `uk/index.html`, `en/index.html`, `impressum.html`, `datenschutz.html`, `styles.css`, `app.js`, `img/`, `fonts/`.

## Как править
- Тексты на трёх языках — объект `T` в `app.js`; цены, программа курса, отзывы — там же.
- Ссылки на Instagram/WhatsApp/Facebook/Telegram, акция и ID тегов Google — объект `CONFIG` в начале `app.js`.
- Разметку страницы править в `index.html` (немецкая версия = шаблон для всех языков); `uk/index.html` и `en/index.html` руками не править — они собираются.
- Title и description для поиска, микроразметка (BeautySalon) — в `tools/prerender.py` (`PAGES`, `seo_head`).
- Картинки — `img/*.webp` (карточки услуг 600×800, галерея 720×900), превью для мессенджеров — `img/og.jpg` 1200×630. При замене меняйте `?v=` в `app.js` и `index.html`, чтобы браузеры не держали старые.
- Локально: `python3 -m http.server 4173` в этой папке.

## Свободные окна (раздел «Freie Termine», `#termine`)
Файл `slots.json`: `{"slots":{"2026-12-23":["11:00","15:00"]}}` — дата и время по Мюнхену. Показываются текущая и следующая неделя; прошедшее скрывается само. Занятое время удалить из файла. Файл пустой — вместо календаря видна кнопка WhatsApp. `prerender.py` после правки `slots.json` запускать не нужно.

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
- Юридическая проверка Impressum и Datenschutz.
- Google: принять AVV/DPA в Ads и Analytics; Analytics — срок хранения 2/14 мес., Google Signals выключены; в Ads проверить ремаркетинг/персонализацию.

## Аналитика
Теги загружаются только после «Принять» в баннере (Consent Mode v2): одним gtag.js — Google Analytics 4 `G-4XM3ZPK94D` (ресурс 330077124, связан с Ads) и Google Ads `AW-10978525985` с конверсией «Клик WhatsApp» (клики по WhatsApp и телефону). Google Tag Manager отключён (`gtmId: ""`): контейнер GTM-KB9NSLTW слал данные в ресурс G-PZTKSJJKF4, к которому нет доступа. События уходят в GA4 напрямую через `track()` в `app.js`.
