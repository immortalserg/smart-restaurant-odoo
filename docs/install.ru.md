# Установка SmartRestaurant для Odoo 20

[Français](install.fr.md) · [English README](../README.md)

## Требования

- **Odoo 20 Community.** На Odoo 19 и ниже модули не установятся (используется новая система прав Odoo 20).
- PostgreSQL, на котором работает ваш Odoo.
- Модули: `smart_restaurant_base` (роли), `smart_restaurant_kds` (кухонные станции) и `smart_restaurant_translate` (автоперевод через LibreTranslate, по желанию). Point of Sale и Restaurant ставятся автоматически как зависимости.

## Какую ветку брать

| Ветка | Для чего |
|---|---|
| `20.0` | Стабильная версия |
| `develop` | Текущая разработка (draft PR #1), для тестирования новых изменений |

## Вариант 1. Home Assistant, аддон «Odoo 20 Community (DEV)»

Аддон из репозитория [ha-apps](https://github.com/immortalserg/ha-apps) подключает дополнительные модули из папки `/share/odoo20_dev/addons` (только чтение). Для рабочего аддона «Odoo 20 Community» используется папка `/share/odoo20/addons`.

1. Создайте папку `odoo20_dev/addons` в общей папке `share` (через аддон Samba share или Terminal & SSH).
2. Склонируйте репозиторий в эту папку. Если git на компьютере, подключите `share` по SMB (например, в `/share`) и выполните:
   ```sh
   git clone -b develop https://github.com/immortalserg/smart-restaurant-odoo /share/odoo20_dev/addons
   ```
   Для стабильной версии замените `develop` на `20.0`. Модули должны лежать прямо в `addons`: `addons/smart_restaurant_kds/__manifest__.py`.
3. Перезапустите аддон. В логе должна появиться строка `Extra addons from /share/odoo20_dev/addons`.
4. Откройте Odoo (порт 8072 для DEV, 8071 для рабочего) и выполните шаги из раздела «Установка в Odoo».

## Вариант 2. Обычный сервер Odoo 20

1. Склонируйте репозиторий в любую папку, например `/opt/odoo/smart-restaurant-odoo`:
   ```sh
   git clone -b 20.0 https://github.com/immortalserg/smart-restaurant-odoo /opt/odoo/smart-restaurant-odoo
   ```
2. Добавьте эту папку в `addons_path` в конфиге Odoo:
   ```ini
   addons_path = /usr/lib/python3/dist-packages/odoo/addons,/opt/odoo/smart-restaurant-odoo
   ```
3. Перезапустите Odoo и выполните шаги из раздела «Установка в Odoo».

## Вариант 3. Docker для разработки

В корне репозитория:
```sh
docker compose up -d
```
Odoo откроется на `http://localhost:8069`. Создайте базу данных и выполните шаги из раздела «Установка в Odoo».

## Установка в Odoo

1. Settings → внизу страницы **Activate the developer mode**.
2. Apps → **Update Apps List** → Update.
3. В поиске Apps уберите фильтр «Apps» и введите `SmartRestaurant`.
4. У **SmartRestaurant KDS** нажмите **Activate**.

Загрузить модули через Apps → Import Module не получится: Odoo принимает так только модули без Python-кода.

## Автоперевод (LibreTranslate)

1. Установите модуль **SmartRestaurant Auto Translate** (Apps).
2. Settings → Languages: активируйте нужные языки (например, русский и французский).
3. **SmartRestaurant** (меню приложений) → Configuration → **Settings** → блок **Automatic translation (LibreTranslate)**: включите, укажите адрес сервера, например `http://192.168.20.99:5000` (не `localhost`: Odoo работает в своём контейнере), и API-ключ, если сервер его требует. Сохраните и нажмите **Test connection**.
4. Для уже созданных записей нажмите **Translate existing names**: в очередь попадут языки, где пока стоит тот же текст, что и на вашем языке.

Как работает: при создании или изменении названия товара, категории POS или станции на любом языке остальные активные языки переводятся в фоне за несколько секунд. Перевод, исправленный вручную (окно Translate или форма на этом языке), больше не перезаписывается. Если очистить язык в окне Translate, он снова станет автоматическим. Очередь и ошибки: SmartRestaurant → Configuration → **Translation Queue**.

## Проверка

- В меню приложений появилось **SmartRestaurant** (видно менеджерам): Kitchen → **Kitchen Stations**, Catalog (товары, категории POS), Configuration (настройки, точки продаж, пользователи и роли, языки, очередь переводов).
- SmartRestaurant → Kitchen → **Kitchen Stations**: создайте станцию и выберите для неё категории POS.
- Settings → Users → пользователь → раздел **SmartRestaurant**: роли Cook, Cashier, Manager.

## Обновление

```sh
git -C /share/odoo20_dev/addons pull      # или путь к вашей копии
```
Затем перезапустите Odoo (аддон) и в Apps у модуля нажмите **⋮ → Upgrade**. Без Upgrade новые поля, экраны и права не применятся.

## Частые проблемы

| Симптом | Что проверить |
|---|---|
| Модуля нет в Apps | Нажали ли Update Apps List и убрали ли фильтр «Apps»; правильный ли путь (модули прямо в папке из `addons_path`) |
| В логе аддона `Optional addons folder … not found` | Папка создана не в той общей папке или с другим именем |
| Ошибка про `ir.access` или версию при установке | Это не Odoo 20 |
| Изменения не видны после `git pull` | Нужны перезапуск и Upgrade модуля |
