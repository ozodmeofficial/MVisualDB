"""Uch tilli interfeys: o'zbek (uz), rus (ru), ingliz (en)."""
from __future__ import annotations

LANGS = {"uz": "O'zbekcha", "ru": "Русский", "en": "English"}
_lang = "uz"

T: dict[str, tuple[str, str, str]] = {
    # Menyular
    "file": ("&Fayl", "&Файл", "&File"),
    "edit": ("&Tahrir", "&Правка", "&Edit"),
    "project": ("&Loyiha", "&Проект", "&Project"),
    "language": ("Ti&l", "&Язык", "&Language"),
    "help": ("&Yordam", "&Справка", "&Help"),
    "new_project": ("Yangi loyiha", "Новый проект", "New project"),
    "new_sample": ("Namuna loyiha (Mijozlar)", "Пример проекта (Клиенты)", "Sample project (Clients)"),
    "open": ("Ochish...", "Открыть...", "Open..."),
    "save": ("Saqlash", "Сохранить", "Save"),
    "save_as": ("Boshqacha saqlash...", "Сохранить как...", "Save as..."),
    "recent": ("Oxirgi loyihalar", "Недавние проекты", "Recent projects"),
    "export_app": ("Dastur yaratish (EXE)...", "Создать программу (EXE)...", "Build application (EXE)..."),
    "exit": ("Chiqish", "Выход", "Exit"),
    "undo": ("Bekor qilish", "Отменить", "Undo"),
    "redo": ("Qaytarish", "Повторить", "Redo"),
    "copy": ("Nusxalash", "Копировать", "Copy"),
    "paste": ("Qo'yish", "Вставить", "Paste"),
    "delete": ("O'chirish", "Удалить", "Delete"),
    "duplicate": ("Dublikat", "Дублировать", "Duplicate"),
    "select_all": ("Hammasini tanlash", "Выделить всё", "Select all"),
    "bring_front": ("Oldinga chiqarish", "На передний план", "Bring to front"),
    "send_back": ("Orqaga yuborish", "На задний план", "Send to back"),
    "align_left": ("Chap chetga tekislash", "Выровнять по левому краю", "Align left"),
    "align_top": ("Yuqori chetga tekislash", "Выровнять по верхнему краю", "Align top"),
    "same_size": ("Bir xil o'lcham", "Одинаковый размер", "Same size"),
    "add_table": ("Jadval qo'shish", "Добавить таблицу", "Add table"),
    "add_form": ("Forma qo'shish", "Добавить форму", "Add form"),
    "run": ("Ishga tushirish", "Запустить", "Run"),
    "settings": ("Loyiha sozlamalari...", "Настройки проекта...", "Project settings..."),
    "sql_console": ("SQL konsol", "SQL консоль", "SQL console"),
    "browse_data": ("Ma'lumotlarni ko'rish", "Просмотр данных", "Browse data"),
    "open_db_folder": ("Baza papkasini ochish", "Открыть папку базы", "Open DB folder"),
    "about": ("Dastur haqida", "О программе", "About"),
    "guide": ("Qisqa qo'llanma", "Краткое руководство", "Quick guide"),
    # Panellar
    "project_tree": ("Loyiha", "Проект", "Project"),
    "tables": ("Jadvallar", "Таблицы", "Tables"),
    "forms": ("Formalar", "Формы", "Forms"),
    "components": ("Komponentlar", "Компоненты", "Components"),
    "properties": ("Xossalar", "Свойства", "Properties"),
    "rename": ("Nomini o'zgartirish", "Переименовать", "Rename"),
    "set_main": ("Asosiy forma qilish", "Сделать главной", "Set as main form"),
    "open_designer": ("Dizaynerda ochish", "Открыть в дизайнере", "Open in designer"),
    "edit_structure": ("Strukturani tahrirlash", "Редактировать структуру", "Edit structure"),
    "main_mark": ("(asosiy)", "(главная)", "(main)"),
    # Jadval muharriri
    "table_editor": ("Jadval strukturasi", "Структура таблицы", "Table structure"),
    "table_name": ("Jadval nomi (lotin):", "Имя таблицы (латиница):", "Table name (latin):"),
    "caption": ("Sarlavha", "Заголовок", "Caption"),
    "field_name": ("Maydon", "Поле", "Field"),
    "field_type": ("Turi", "Тип", "Type"),
    "required": ("Majburiy", "Обязательное", "Required"),
    "unique": ("Unikal", "Уникальное", "Unique"),
    "default": ("Standart", "По умолчанию", "Default"),
    "lookup_table": ("Bog'langan jadval", "Связанная таблица", "Lookup table"),
    "lookup_display": ("Ko'rsatiladigan maydon", "Отображаемое поле", "Display field"),
    "add_field": ("+ Maydon", "+ Поле", "+ Field"),
    "remove_field": ("- Maydon", "- Поле", "- Field"),
    "up": ("Yuqoriga", "Вверх", "Up"),
    "down": ("Pastga", "Вниз", "Down"),
    "ok": ("OK", "OK", "OK"),
    "cancel": ("Bekor qilish", "Отмена", "Cancel"),
    "close": ("Yopish", "Закрыть", "Close"),
    "execute": ("Bajarish (F5)", "Выполнить (F5)", "Execute (F5)"),
    # Maydon turlari
    "t_text": ("Matn", "Текст", "Text"),
    "t_memo": ("Uzun matn", "Длинный текст", "Memo"),
    "t_integer": ("Butun son", "Целое число", "Integer"),
    "t_real": ("Haqiqiy son", "Дробное число", "Real"),
    "t_currency": ("Pul", "Деньги", "Currency"),
    "t_boolean": ("Ha/Yo'q", "Да/Нет", "Yes/No"),
    "t_date": ("Sana", "Дата", "Date"),
    "t_datetime": ("Sana va vaqt", "Дата и время", "Date & time"),
    "t_lookup": ("Bog'lanish (jadvaldan)", "Связь (из таблицы)", "Lookup (from table)"),
    # Komponentlar
    "c_Label": ("Yozuv", "Надпись", "Label"),
    "c_Edit": ("Matn maydoni", "Поле ввода", "Edit"),
    "c_Memo": ("Ko'p qatorli matn", "Многострочный текст", "Memo"),
    "c_Number": ("Son maydoni", "Числовое поле", "Number"),
    "c_Date": ("Sana", "Дата", "Date"),
    "c_CheckBox": ("Belgilash katagi", "Флажок", "CheckBox"),
    "c_ComboBox": ("Ochiluvchi ro'yxat", "Выпадающий список", "ComboBox"),
    "c_Button": ("Tugma", "Кнопка", "Button"),
    "c_Grid": ("Jadval (Grid)", "Таблица (Grid)", "Grid"),
    "c_GroupBox": ("Guruh", "Группа", "GroupBox"),
    "c_Image": ("Rasm", "Изображение", "Image"),
    # Xossalar
    "p_name": ("Nomi", "Имя", "Name"),
    "p_x": ("X", "X", "X"), "p_y": ("Y", "Y", "Y"),
    "p_w": ("Kenglik", "Ширина", "Width"), "p_h": ("Balandlik", "Высота", "Height"),
    "p_text": ("Matn", "Текст", "Text"),
    "p_font_size": ("Shrift o'lchami", "Размер шрифта", "Font size"),
    "p_bold": ("Qalin", "Жирный", "Bold"),
    "p_color": ("Matn rangi", "Цвет текста", "Text color"),
    "p_bgcolor": ("Fon rangi", "Цвет фона", "Background"),
    "p_visible": ("Ko'rinadi", "Видимый", "Visible"),
    "p_enabled": ("Faol", "Доступен", "Enabled"),
    "p_readonly": ("Faqat o'qish", "Только чтение", "Read only"),
    "p_tooltip": ("Maslahat", "Подсказка", "Tooltip"),
    "p_field": ("Maydon", "Поле", "Field"),
    "p_table": ("Jadval", "Таблица", "Table"),
    "p_columns": ("Ustunlar (vergul bilan)", "Столбцы (через запятую)", "Columns (comma)"),
    "p_sql": ("SQL so'rov", "SQL запрос", "SQL query"),
    "p_search_edit": ("Qidiruv maydoni", "Поле поиска", "Search edit"),
    "p_edit_form": ("Tahrirlash formasi", "Форма редактирования", "Edit form"),
    "p_master_grid": ("Bosh grid (master)", "Главный grid (master)", "Master grid"),
    "p_link_field": ("Bog'lovchi maydon", "Поле связи", "Link field"),
    "p_action": ("Amal", "Действие", "Action"),
    "p_target_form": ("Maqsad forma", "Целевая форма", "Target form"),
    "p_target_grid": ("Maqsad grid", "Целевой grid", "Target grid"),
    "p_message": ("Xabar", "Сообщение", "Message"),
    "p_script": ("Skript (Python)", "Скрипт (Python)", "Script (Python)"),
    "p_items": ("Elementlar (; bilan)", "Элементы (через ;)", "Items (; separated)"),
    "p_decimals": ("Kasr xonalari", "Знаков после запятой", "Decimals"),
    "p_min": ("Minimum", "Минимум", "Minimum"),
    "p_max": ("Maksimum", "Максимум", "Maximum"),
    "p_default_today": ("Bugungi sana", "Сегодняшняя дата", "Default today"),
    "p_image": ("Rasm fayli", "Файл изображения", "Image file"),
    "p_align": ("Tekislash", "Выравнивание", "Alignment"),
    "p_anchor_right": ("O'ngga cho'zilish", "Растягивать вправо", "Stretch right"),
    "p_anchor_bottom": ("Pastga cho'zilish", "Растягивать вниз", "Stretch down"),
    "p_stick_right": ("O'ng chetga yopishish", "Прилипать справа", "Stick right"),
    "p_stick_bottom": ("Pastki chetga yopishish", "Прилипать снизу", "Stick bottom"),
    "p_password": ("Parol maydoni", "Поле пароля", "Password"),
    "p_placeholder": ("Ko'rsatma matni", "Подсказка в поле", "Placeholder"),
    "f_title": ("Sarlavha", "Заголовок", "Title"),
    "f_width": ("Kenglik", "Ширина", "Width"),
    "f_height": ("Balandlik", "Высота", "Height"),
    "f_table": ("Forma jadvali (yozuv)", "Таблица формы (запись)", "Form table (record)"),
    "f_close_on_save": ("Saqlagach yopish", "Закрыть после сохранения", "Close on save"),
    "f_on_show": ("Ochilganda skript", "Скрипт при открытии", "On show script"),
    # Amallar
    "a_none": ("Yo'q", "Нет", "None"),
    "a_open_form": ("Formani ochish", "Открыть форму", "Open form"),
    "a_new_record": ("Yangi yozuv", "Новая запись", "New record"),
    "a_edit_record": ("Yozuvni tahrirlash", "Редактировать запись", "Edit record"),
    "a_save_record": ("Yozuvni saqlash", "Сохранить запись", "Save record"),
    "a_delete_record": ("Yozuvni o'chirish", "Удалить запись", "Delete record"),
    "a_close_form": ("Formani yopish", "Закрыть форму", "Close form"),
    "a_refresh": ("Yangilash", "Обновить", "Refresh"),
    "a_print_grid": ("Chop etish / hisobot", "Печать / отчёт", "Print / report"),
    "a_export_csv": ("Excel/CSV ga eksport", "Экспорт в Excel/CSV", "Export to Excel/CSV"),
    "a_run_sql": ("SQL bajarish", "Выполнить SQL", "Run SQL"),
    "a_show_message": ("Xabar ko'rsatish", "Показать сообщение", "Show message"),
    "a_script": ("Skript (Python)", "Скрипт (Python)", "Script (Python)"),
    "a_quit": ("Dasturdan chiqish", "Выйти из программы", "Quit application"),
    # Xabarlar
    "confirm_delete": ("Tanlangan yozuv o'chirilsinmi?", "Удалить выбранную запись?", "Delete selected record?"),
    "confirm_delete_refs": ("Bu yozuvga {n} ta bog'langan yozuv bor. Baribir o'chirilsinmi?",
                            "На эту запись ссылается {n} записей. Всё равно удалить?",
                            "{n} records reference this record. Delete anyway?"),
    "no_selection": ("Avval yozuvni tanlang.", "Сначала выберите запись.", "Select a record first."),
    "required_empty": ("\"{f}\" maydoni to'ldirilishi shart.", "Поле \"{f}\" обязательно.", "Field \"{f}\" is required."),
    "not_unique": ("\"{f}\" qiymati takrorlanmasligi kerak.", "Значение \"{f}\" должно быть уникальным.", "Value of \"{f}\" must be unique."),
    "saved": ("Saqlandi.", "Сохранено.", "Saved."),
    "error": ("Xatolik", "Ошибка", "Error"),
    "warning": ("Ogohlantirish", "Предупреждение", "Warning"),
    "info": ("Ma'lumot", "Информация", "Information"),
    "question": ("Savol", "Вопрос", "Question"),
    "unsaved": ("Loyihada saqlanmagan o'zgarishlar bor. Saqlansinmi?",
                "В проекте есть несохранённые изменения. Сохранить?",
                "The project has unsaved changes. Save?"),
    "no_main_form": ("Asosiy forma tanlanmagan. Loyiha sozlamalarida belgilang.",
                     "Главная форма не задана. Укажите её в настройках проекта.",
                     "Main form is not set. Choose it in project settings."),
    "save_first": ("Avval loyihani saqlang.", "Сначала сохраните проект.", "Save the project first."),
    "invalid_name": ("Noto'g'ri nom. Faqat lotin harflari, raqamlar va _ (raqam bilan boshlanmasin).",
                     "Неверное имя. Только латиница, цифры и _ (не с цифры).",
                     "Invalid name. Latin letters, digits and _ only (not starting with digit)."),
    "name_exists": ("Bunday nom allaqachon mavjud.", "Такое имя уже существует.", "This name already exists."),
    "enter_name": ("Nomini kiriting:", "Введите имя:", "Enter name:"),
    "confirm_delete_table": ("\"{n}\" jadvali va undagi BARCHA ma'lumotlar o'chirilsinmi?",
                             "Удалить таблицу \"{n}\" и ВСЕ её данные?",
                             "Delete table \"{n}\" and ALL its data?"),
    "confirm_delete_form": ("\"{n}\" formasi o'chirilsinmi?", "Удалить форму \"{n}\"?", "Delete form \"{n}\"?"),
    "db_synced": ("Baza yangilandi", "База обновлена", "Database updated"),
    "rows_count": ("Qatorlar: {n}", "Строк: {n}", "Rows: {n}"),
    "script_error": ("Skriptda xatolik", "Ошибка в скрипте", "Script error"),
    "lang_changed": ("Til o'zgartirildi.", "Язык изменён.", "Language changed."),
    "project_errors": ("Loyihada xatolar bor:", "В проекте есть ошибки:", "Project has errors:"),
    "form_no_table": ("Bu formaga jadval biriktirilmagan (Forma jadvali xossasi).",
                      "К форме не привязана таблица (свойство «Таблица формы»).",
                      "No table bound to this form (Form table property)."),
    "export_done": ("Dastur tayyor:\n{p}", "Программа готова:\n{p}", "Application is ready:\n{p}"),
    "export_dev": ("Diqqat: dizayner .exe sifatida emas, Python orqali ishlayapti. Eksport qilingan papkada run.bat yaratiladi (Python va PySide6 kerak).",
                   "Внимание: дизайнер запущен не как .exe, а через Python. В папке будет создан run.bat (нужны Python и PySide6).",
                   "Note: the designer runs from Python, not as .exe. A run.bat will be created (requires Python and PySide6)."),
    # Eksport dialogi
    "export_title": ("Dastur yaratish", "Создание программы", "Build application"),
    "app_name": ("Dastur nomi (lotin):", "Имя программы (латиница):", "Application name (latin):"),
    "target_dir": ("Papka:", "Папка:", "Folder:"),
    "browse": ("Tanlash...", "Обзор...", "Browse..."),
    "include_data": ("Joriy ma'lumotlarni qo'shish", "Включить текущие данные", "Include current data"),
    "make_iss": ("O'rnatuvchi (Inno Setup) skriptini yaratish", "Создать скрипт установщика (Inno Setup)", "Create installer script (Inno Setup)"),
    "icon_file": ("Ikonka (.ico):", "Иконка (.ico):", "Icon (.ico):"),
    # Sozlamalar
    "proj_name": ("Loyiha nomi:", "Имя проекта:", "Project name:"),
    "proj_author": ("Muallif:", "Автор:", "Author:"),
    "proj_version": ("Versiya:", "Версия:", "Version:"),
    "proj_lang": ("Dastur tili (xabarlar):", "Язык программы (сообщения):", "App language (messages):"),
    "proj_main": ("Asosiy forma:", "Главная форма:", "Main form:"),
    "proj_db": ("Baza fayli:", "Файл базы:", "Database file:"),
    "yes": ("Ha", "Да", "Yes"), "no": ("Yo'q", "Нет", "No"),
    "ready": ("Tayyor", "Готово", "Ready"),
    "guide_text": (
        "<h3>Qisqa qo'llanma</h3><ol>"
        "<li><b>Jadval qo'shing</b> — chapdagi Loyiha panelida «Jadvallar» ustida o'ng tugma yoki menyu Loyiha → Jadval qo'shish. Maydonlar va ularning turlarini belgilang.</li>"
        "<li><b>Forma qo'shing</b> — Komponentlar panelidan elementlarni formaga <i>sudrab olib</i> tashlang. Sichqoncha bilan suring, burchaklardan o'lchamini o'zgartiring.</li>"
        "<li><b>Xossalar</b> — o'ng panelda komponentni jadval maydoniga bog'lang (Maydon), tugmaga amal bering (Amal).</li>"
        "<li>Yozuv formasi uchun formaning «Forma jadvali» xossasini belgilang va «Yozuvni saqlash» tugmasini qo'ying.</li>"
        "<li><b>F5</b> — dasturni darhol sinab ko'rish.</li>"
        "<li><b>Fayl → Dastur yaratish (EXE)</b> — mustaqil ishlaydigan dastur papkasi va o'rnatuvchi skripti.</li></ol>"
        "<p>Skriptlarda: <code>app</code>, <code>form</code>, <code>db</code>, <code>msg()</code>, <code>ask()</code>, <code>form.value('nom')</code>, <code>form.set_value('nom', v)</code>.</p>",
        "<h3>Краткое руководство</h3><ol>"
        "<li><b>Добавьте таблицу</b> — правый клик на «Таблицы» в панели проекта или меню Проект → Добавить таблицу. Задайте поля и их типы.</li>"
        "<li><b>Добавьте форму</b> — <i>перетащите</i> элементы из панели компонентов на форму. Двигайте мышью, меняйте размер за углы.</li>"
        "<li><b>Свойства</b> — справа привяжите компонент к полю таблицы (Поле), задайте действие кнопке (Действие).</li>"
        "<li>Для формы записи укажите свойство «Таблица формы» и добавьте кнопку «Сохранить запись».</li>"
        "<li><b>F5</b> — сразу запустить и проверить программу.</li>"
        "<li><b>Файл → Создать программу (EXE)</b> — папка с готовой программой и скрипт установщика.</li></ol>"
        "<p>В скриптах: <code>app</code>, <code>form</code>, <code>db</code>, <code>msg()</code>, <code>ask()</code>, <code>form.value('имя')</code>, <code>form.set_value('имя', v)</code>.</p>",
        "<h3>Quick guide</h3><ol>"
        "<li><b>Add a table</b> — right-click «Tables» in the project panel or Project → Add table. Define fields and types.</li>"
        "<li><b>Add a form</b> — <i>drag</i> items from the Components panel onto the form. Move with the mouse, resize by the corners.</li>"
        "<li><b>Properties</b> — on the right, bind a component to a table field (Field), give buttons an action (Action).</li>"
        "<li>For a record form set the form's «Form table» property and add a «Save record» button.</li>"
        "<li><b>F5</b> — run and test immediately.</li>"
        "<li><b>File → Build application (EXE)</b> — standalone app folder and installer script.</li></ol>"
        "<p>In scripts: <code>app</code>, <code>form</code>, <code>db</code>, <code>msg()</code>, <code>ask()</code>, <code>form.value('name')</code>, <code>form.set_value('name', v)</code>.</p>"),
}

_IDX = {"uz": 0, "ru": 1, "en": 2}


def set_lang(lang: str) -> None:
    global _lang
    _lang = lang if lang in _IDX else "uz"


def get_lang() -> str:
    return _lang


def tr(key: str, **kw) -> str:
    v = T.get(key)
    s = v[_IDX[_lang]] if v else key
    return s.format(**kw) if kw else s


def tr_nomnem(key: str) -> str:
    return tr(key).replace("&", "")
