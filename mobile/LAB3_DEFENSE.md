# Защита лабораторной работы № 3

**Приложение «Списки авиации».** Три связанных списка: авиакомпании → рейсы → пассажиры. Приложение написано на Kotlin и поддерживает Android 8.0 и выше. Минимальная версия задана параметром `minSdk = 26` в [app/build.gradle.kts](app/build.gradle.kts).

## Какой файл открыть по каждому требованию

| Требование | Файл и что в нём показать |
| --- | --- |
| **Три фрагмента и TabLayout** | [MainActivity.kt](app/src/main/java/com/example/lab3/MainActivity.kt) — `onCreate()` добавляет вкладки, `showList()` помещает нужный фрагмент в контейнер, `openChildren()` открывает рейсы выбранной авиакомпании или пассажиров выбранного рейса. Сам `TabLayout` и контейнер заданы в [activity_main.xml](app/src/main/res/layout/activity_main.xml). |
| **RecyclerView** | [AviationFragments.kt](app/src/main/java/com/example/lab3/AviationFragments.kt) — здесь объявлены `AirlinesFragment`, `FlightsFragment` и `PassengersFragment`. Общий метод `onViewCreated()` подключает адаптер и выбирает записи нужного типа. `AviationAdapter.onBindViewHolder()` заполняет строку и назначает действия по нажатию. Список задан в [fragment_aviation_list.xml](app/src/main/res/layout/fragment_aviation_list.xml), строка — в [row_entry.xml](app/src/main/res/layout/row_entry.xml). |
| **Menu для добавления** | [aviation_menu.xml](app/src/main/res/menu/aviation_menu.xml) задаёт пункты «Добавить» и «Синхронизировать». `MainActivity.onOptionsItemSelected()` обрабатывает выбор. [EntryDialog.kt](app/src/main/java/com/example/lab3/EntryDialog.kt) показывает [форму](app/src/main/res/layout/dialog_entry.xml), проверяет ввод и собирает запись для сохранения. Пункты изменения и удаления находятся в [entry_menu.xml](app/src/main/res/menu/entry_menu.xml). |
| **Room** | [AviationDatabase.kt](app/src/main/java/com/example/lab3/AviationDatabase.kt) содержит модель `AviationEntry`, таблицу `entries` и `AviationDao`. Метод `save()` добавляет или обновляет запись, `observeAll()` сообщает спискам об изменениях, `deleteTree()` помечает запись и её потомков удалёнными. Поле `type` задаёт вид записи, а `parentId` связывает рейс с авиакомпанией и пассажира с рейсом. |
| **Retrofit для сохранения и синхронизации** | [AviationSync.kt](app/src/main/java/com/example/lab3/AviationSync.kt) настраивает Retrofit и описывает запрос `POST /sync`. `MainActivity.sync()` отправляет записи из Room и применяет ответ через `AviationDao.merge()`. [server.py](server.py) принимает запрос, сравнивает версии по `updatedAt` и сохраняет записи в `aviation-data.json`. |
| **Звонок через Intent** | `MainActivity.call()` проверяет разрешение на звонок. `openPhone()` передаёт номер с URI `tel:` через `Intent.ACTION_CALL`. Если пользователь отклонил разрешение, открывается набор номера через `ACTION_DIAL`. Разрешение `CALL_PHONE` и запуск главного экрана объявлены в [AndroidManifest.xml](app/src/main/AndroidManifest.xml). |

## Основной сценарий

1. **Добавление.** Выбираю пункт меню. `MainActivity.editEntry()` открывает форму. После проверки данных вызывается `dao.save()`, и Room уведомляет список об изменении.
2. **Синхронизация.** После сохранения приложение запускает `sync()`. Этот же метод вызывается при запуске, после удаления и по пункту меню «Синхронизировать». Если сервер недоступен, с записями можно продолжать работать локально.
3. **Демонстрация в MuMu.** Добавляю авиакомпанию, открываю её рейсы и добавляю рейс. Затем открываю рейс, добавляю пассажира и показываю кнопку звонка. В конце нажимаю «Синхронизировать» и показываю статус «Данные синхронизированы» при запущенном сервере.
