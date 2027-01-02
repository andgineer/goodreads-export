# Плагин для Obsidian

Ищите рецензии в Obsidian и переходите от книг к авторам и сериям.

## Установка {#install}

1. [Откройте BRAT в Obsidian](obsidian://show-plugin?id=obsidian42-brat), установите и включите его.
2. [Добавьте Goodreads Export](obsidian://brat?plugin=andgineer/goodreads-export-obsidian), выберите
   **Latest version** и нажмите **Add plugin**.
3. Следуйте инструкциям при первом запуске или в разделе **Настройки → Goodreads Export**.
   Если нужно, скопируйте команды в терминал для установки программы и Chromium.
   Вернитесь в плагин, выберите папку и нажмите **Set up**, чтобы войти в Goodreads.

??? note "Ссылки не открывают Obsidian?"
    В Obsidian откройте **Настройки → Сторонние плагины → Обзор**, установите и включите **BRAT**.
    В его настройках нажмите **Add beta plugin** и вставьте `andgineer/goodreads-export-obsidian`.

## Полезно знать {#good-to-know}

- **Что-то не так?** В строке состояния появится **needs attention**. Откройте настройки плагина и
  нажмите **Sign in** или **Import now**. Если понадобится снова войти в Goodreads, на рабочем столе
  появится уведомление.
- **Еженедельный импорт уже есть?** Плагин сам его найдёт, настраивать ничего не нужно.
- **Удаление:** сначала нажмите **Remove what the plugin installed** в настройках плагина: если просто
  отключить плагин, еженедельный импорт продолжит работать. Книги всегда остаются.
- **Только для компьютера:** macOS, Windows и Linux с systemd. Obsidian из Flatpak или изолированного
  пакета Snap не подойдёт, установите пакет с сайта [obsidian.md](https://obsidian.md/download).
