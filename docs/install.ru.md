# Установка SmartRestaurant для Odoo 20

[Français](install.fr.md) · [English README](../README.md)

## Требования

- **Odoo 20 Community.** На Odoo 19 и ниже модули не установятся (используется новая система прав Odoo 20).
- PostgreSQL, на котором работает ваш Odoo.
- Модули: `smart_restaurant_base` (роли), `smart_restaurant_kds` (кухонные станции) `smart_restaurant_translate` (автоперевод через LibreTranslate, по желанию) и `smart_restaurant_catalog` (ингредиенты, рецепты, импорт/экспорт, загрузка фото; ставит модуль Производство). Point of Sale и Restaurant ставятся автоматически как зависимости.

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

## Каталог: ингредиенты, рецепты, импорт и фото

Установите **SmartRestaurant Catalog**. В SmartRestaurant → **Catalog** появятся:

- **Ingredients** — ингредиенты (складские товары, не продаются в POS). В карточке любого товара есть флажок **Ingredient**.
- **Recipes** — рецепты (спецификации типа «Комплект»): при продаже блюда списываются его ингредиенты. Строку можно отметить **Removable** (гость может попросить убрать). Платные добавки — вкладка **Paid extras** в карточке блюда.
- **Export** — выгрузка в Excel (листы Ingredients, Dishes, Recipes) или JSON. Это же готовый шаблон для импорта.
- **Import** — загрузка Excel/JSON с предпросмотром: «New / Changed / Unchanged / Error», галочки «Apply», затем **Apply**. Существующие товары находятся по Reference, иначе по названию. Единицы: kg, g, L, ml, Units, а также кг, г, л, мл, шт. Заголовки колонок можно писать по-русски (Название, Категория, Цена, Блюдо, Ингредиент, Количество, Тип). Тип строки рецепта: required / removable / extra (обязательный / можно убрать / доп). Если у блюда в файле нет строк рецепта, его рецепт не меняется.
- **Upload Photos** — выберите много фото или ZIP, назовите файлы как товары (`Бургер.jpg`, `cheese_burger.png` или Reference). Названия на любом активном языке, регистр, пробелы, «_» и «-» не важны. Затем **Match**: в таблице видно, что совпало, что похоже (нужно подтвердить галочкой) и что не найдено (выберите товар вручную). **Save photos** сохраняет.
- **Фото через папку (Samba):** удобнее всего для большого меню. Скопируйте фото в `\\homeassistant\share\smartrestaurant\photos\` (в HA это `/share/smartrestaurant/photos`, путь меняется в настройках SmartRestaurant → Photos): блюда в `dishes`, ингредиенты в `ingredients`, картинки категорий POS в `categories` (`rolls-to-go.jpg`, `BBQ Platter.png`). Имена файлов — как в мастере выше. Затем SmartRestaurant → Catalog → **Photo Folder** → **Sync now**, или включите в настройках **Sync automatically** (каждые N минут подхватываются новые и изменённые файлы). В списке видно, что сохранено, что похоже (кнопка **Confirm**) и что не найдено: выберите блюдо вручную и нажмите **Confirm**, выбор запоминается. Odoo хранит свою копию каждой картинки, поэтому файлы в папке можно менять и удалять. Приложение SmartRestaurant в HA само создаёт эту папку и запускает синхронизацию при старте. Мастер **Upload Photos** тоже умеет брать фото из папки (источник «Photo folder on the server»).

## Модификаторы на кассе (модуль SmartRestaurant POS)

Установите **SmartRestaurant POS** (Apps или опция `modules` приложения SmartRestaurant в HA). Модуль строит модификаторы блюд из рецептов:
- ингредиенты рецепта с галочкой **Removable** становятся галочками «Without …» («Без …»);
- платные добавки блюда (вкладка Paid extras) становятся галочками «+ …» с их ценой.

На кассе при выборе такого блюда открывается окно с галочками, цена пересчитывается, выбор виден в строке заказа, в чеке, на кухне и на киоске самообслуживания. Модификаторы обновляются сами при изменении рецепта, добавок или названия ингредиента; названия переводятся вместе с ингредиентами. Кнопка **Rebuild modifiers**: Settings → SmartRestaurant → Point of Sale. Свои атрибуты блюд (размер, острота) модуль не трогает. Чтобы касса увидела изменения, откройте её заново.

**Режим SmartRestaurant кассы:** Point of Sale → Configuration → Settings → блок PoS Interface → **SmartRestaurant mode**, там же выберите языки флагов (пусто — все активные). Касса выглядит как в старом SmartRestaurant: блюда слева белыми карточками с фото и ценой, корзина справа с кнопками − / + в каждой строке, цифровая клавиатура скрыта за ссылкой «Numpad». Флаги в верхней панели меняют язык кассира и перезагружают кассу (2–3 секунды, корзина сохраняется): на выбранном языке будет весь интерфейс, названия блюд, категорий, модификаторов и чеки. Перед проверкой откройте кассу заново.

## Экран-меню для гостей

Установите **SmartRestaurant Menu Board**. В SmartRestaurant → Configuration → Settings → блок **Menu screens** есть готовая ссылка на экран и токен доступа.

- **Fully Kiosk / браузер на телевизоре:** откройте ссылку как стартовую страницу.
- **Home Assistant:** карточка **Webpage** (iframe) с этой ссылкой. Если HA открыт по https, а Odoo по http, браузер не покажет такой фрейм; тогда откройте экран-меню прямо в Fully Kiosk.
- Параметры ссылки: `langs=ru_RU,fr_FR,de_DE` (языки по очереди), `rotate=20` (секунд на язык), `categories=1,2` (только эти категории POS и их подкатегории), `columns=3`, `theme=light`, `photos=0`, `descriptions=0`, `title=Название`.
- Меню обновляется само (раз в минуту), длинное меню медленно прокручивается. Цены показываются с налогами.
- **API для своих карточек HA:** `/smartrestaurant/api/menu?token=…&lang=ru_RU` (JSON) и `/smartrestaurant/api/image/<id>/512?token=…` (фото 128/256/512/1024/1920), картинки категорий `/smartrestaurant/api/category-image/<id>?token=…`.
- Если у категории POS есть картинка, экран-меню показывает её баннером в заголовке раздела.
- Токен открывает только меню. Кнопка **New token** выдаёт новый (старые ссылки перестанут работать). **Menu without token** — только для доверенной локальной сети.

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
