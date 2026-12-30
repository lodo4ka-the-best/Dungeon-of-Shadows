# Dungeon of Shadows

Многомодульная версия игры на Python + Arcade 3.x.

## Запуск

Виртуальное окружение уже создано в `.venv` (Python 3.13).

Windows:

```bash
run.bat
```

или вручную:

```bash
.venv\Scripts\activate
python main.py
```

Пересоздать окружение с нуля:

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

> Внимание: нужен Python 3.10–3.13. На Python 3.14 `pymunk 6.9` (зависимость `arcade 3.x`)
> не имеет готового wheel и не собирается без MSVC Build Tools.

## Структура

```
main.py                  — окно и запуск
dungeon/config.py        — константы, цвета, контракты, классы охранников
dungeon/textures.py      — процедурные пиксель-арт текстуры
dungeon/levelgen.py      — генератор комнат Soul Knight и проверка проходимости
dungeon/visibility.py    — слепая зона, стены, маршруты патруля
dungeon/guards.py        — зрение, ИИ, стрельба и смерть охранников
dungeon/view.py          — основной игровой экран
dungeon/menu.py          — меню выбора контрактов
```

## Управление

- WASD / стрелки — движение
- Мышь — прицел
- ЛКМ / Пробел — атака
- ПКМ — граната
- Колесо мыши — сменить оружие
- Shift + колесо мыши — сменить тип гранаты
- E — перезарядка
- Кнопки в HUD — перезапуск уровня и показ/скрытие подсказок
- ENTER — меню контрактов после победы или смерти

## Git

```bash
git init
git add .
git commit -m "Dungeon of Shadows"
```

`.gitignore` уже исключает кэш Python, виртуальные окружения и локальные архивы.
