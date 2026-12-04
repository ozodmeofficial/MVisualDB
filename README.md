# QVisualDB

QVisualDB — Qt (PySide6) va SQLite asosidagi vizual ma'lumotlar bazasi ilovalari konstruktori, "My Visual Database" uslubida. Interfeysi o'zbek, rus va ingliz tillarida.

## Imkoniyatlar
- **Jadval dizayneri.** Maydon turlari: matn, uzun matn, butun son, haqiqiy son, pul, Ha/Yo'q, sana, sana-vaqt, boshqa jadvalga bog'lanish (lookup). Har bir maydonga majburiy/unikal belgisi, standart qiymat (`today`, `now` ham bo'ladi) va sarlavha berish mumkin.
- **SQLite bilan avtomatik sinxronlash.** Jadval yoki maydon nomini o'zgartirsangiz, qo'shsangiz yoki o'chirsangiz, ma'lumotlar yo'qolmaydi.
- **Forma dizayneri.** Komponentlarni sudrab tashlaysiz, sichqoncha bilan surasiz va o'lchamini o'zgartirasiz. Bir nechta elementni tanlash, nusxalash/qo'yish, dublikat qilish, tekislash, oldinga/orqaga chiqarish, Undo/Redo (Ctrl+Z/Y) bor. Elementlar 8px to'rga yopishadi, Alt bosilsa erkin suriladi.
- **Komponentlar:** Yozuv, Matn maydoni, Ko'p qatorli matn, Son, Sana, Belgilash katagi, Ochiluvchi ro'yxat (lookup), Tugma, Grid, Guruh, Rasm.
- **Grid** quyidagilarni qo'llaydi: qidiruv maydoni, master-detail bog'lanish, maxsus SQL so'rovi (`:edName` kabi parametrlar bilan), saralash, ikki marta bosib tahrirlash.
- **Tugma amallari:** forma ochish, yangi yozuv, tahrirlash, saqlash, o'chirish (bog'langan yozuvlarni tekshirib), yangilash, chop etish/hisobot, Excel/CSV ga eksport, SQL bajarish, xabar ko'rsatish, **Python skripti**, chiqish.
- **Yozuvlarni tekshirish:** majburiy va unikal maydonlar saqlashdan oldin tekshiriladi.
- **Anchors:** forma kattalashganda elementlar cho'ziladi yoki chetga yopishadi.
- **Yordamchi oynalar:** SQL konsol, jadval ma'lumotlarini ko'rish/tahrirlash, F5 bilan darhol sinash.
- **Dasturdan dastur yaratish** (Fayl → Dastur yaratish). Natijada mustaqil `MyApp.exe`, baza va `setup.iss` chiqadi. Kompyuterda Inno Setup o'rnatilgan bo'lsa, tayyor `MyApp-Setup.exe` ham avtomatik yig'iladi.

## Windows uchun .exe va installer (GitHub Actions)
1. Shu papkani GitHub repozitoriyga yuklang.
2. Actions → **Build Windows installer** avtomatik ishga tushadi (yoki "Run workflow" tugmasini bosing).
3. Bu jarayon testlarni o'tkazadi, PyInstaller bilan `QVisualDB.exe`ni yig'adi, exe ishga tushishini tekshiradi va Inno Setup bilan `QVisualDB-Setup-1.0.0.exe`ni yaratadi.
4. Tayyor fayllar **Releases** bo'limida (`v<versiya>`) va Actions → **Artifacts** da paydo bo'ladi. Yangi versiya uchun `app/__init__.py` dagi `APP_VERSION` ni oshiring.

## Lokal ishga tushirish
```
pip install PySide6
python main.py
```
Exe'ni lokal yig'ish: `pip install pyinstaller` dan keyin `pyinstaller --onefile --windowed --name QVisualDB --icon icon.ico --add-data "icon.ico;." main.py`

## Skriptlar
Tugma amali "Skript" bo'lganda Python kodi bajariladi. Mavjud nomlar:
`app` (runtime), `form` (joriy forma), `db` (baza), `msg()`, `ask()`, `input()`, `vars`, `today()`, `now()`, `open_form()`, `refresh()`.
```python
n = db.scalar("SELECT COUNT(*) FROM Clients")
msg(f"Mijozlar soni: {n}")
form.set_value("edName", "Yangi")
```
