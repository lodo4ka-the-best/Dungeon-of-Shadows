# Dungeon of Shadows

Многомодульная версия игры на Python + Arcade 3.x.

## Запуск

```bash
pip install arcade pillow
python main.py
```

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
- E — перезарядка
- Q — сменить оружие
- F — сменить гранату
- R — перезапуск
- H — скрыть подсказки
- ENTER — меню контрактов после победы или смерти

## Git

```bash
git init
git add .
git commit -m "Dungeon of Shadows"
```

`.gitignore` уже исключает кэш Python, виртуальные окружения и локальные архивы.
