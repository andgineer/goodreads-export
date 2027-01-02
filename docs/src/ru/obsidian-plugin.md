# Плагин для Obsidian

Ваша библиотека Goodreads в Obsidian, с обновлением каждую неделю. Без терминала.

## Установка {#install}

1. [Откройте BRAT в Obsidian](obsidian://show-plugin?id=obsidian42-brat), установите и включите его.
   BRAT устанавливает плагины с GitHub.
2. [Добавьте Goodreads Export](obsidian://brat?plugin=andgineer/goodreads-export-obsidian): выберите
   **Latest version** и нажмите **Add plugin**.
3. Откройте **Настройки → Goodreads Export**, нажмите **Set up** и войдите в Goodreads.

Первый импорт начнётся сразу и займёт несколько минут. Дальше новые книги и рецензии будут появляться
каждую неделю, даже если Obsidian закрыт.

??? note "Ссылки не открывают Obsidian?"
    В Obsidian откройте **Настройки → Сторонние плагины → Обзор**, установите и включите **BRAT**.
    В его настройках нажмите **Add beta plugin** и вставьте `andgineer/goodreads-export-obsidian`.

## Полезно знать {#good-to-know}

- **Что-то не так?** В строке состояния появится **needs attention**. Откройте настройки плагина и
  нажмите **Sign in** или **Import now**. Сделайте то же самое, если уведомление на рабочем столе
  предлагает выполнить `goodreads-export login`.
- **Еженедельный импорт уже есть?** Плагин сам его найдёт, настраивать ничего не нужно.
- **Удаление:** сначала нажмите **Remove what the plugin installed** в настройках плагина: если просто
  отключить плагин, еженедельный импорт продолжит работать. Книги всегда остаются.
- **Только для компьютера:** macOS, Windows и Linux с systemd. Obsidian из Flatpak или изолированного
  пакета Snap не подойдёт, установите пакет с сайта [obsidian.md](https://obsidian.md/download).

[Что скачивает плагин, приватность и другие подробности](https://github.com/andgineer/goodreads-export-obsidian/blob/main/DETAILS.md) (на английском)
