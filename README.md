# itmonorepo

Учебный монорепозиторий Ивана Шибаева в Университете ИТМО. Каждая работа имеет свои инструменты, зависимости и порядок воспроизведения.

## Дисциплины

| Папка | Полное название | Работы | Титульник |
| --- | --- | --- | --- |
| [`algos`](subjects/algos/README.md) | Алгоритмы и структуры данных | [ЛР № 5, черновик](subjects/algos/lab5/README.md) | [Typst](subjects/algos/title-page.typ) |
| [`comp-seti`](subjects/comp-seti/README.md) | Компьютерные сети | [ЛР № 1–4](subjects/comp-seti/README.md#работы) | [Typst](subjects/comp-seti/title-page.typ) |
| [`ibbd`](subjects/ibbd/README.md) | Информационная безопасность баз данных | [ЛР № 1–5](subjects/ibbd/README.md), [курсовая](subjects/ibbd/курсач/README.md) | [Typst](subjects/ibbd/title-page.typ) |
| [`mlta`](subjects/mlta/README.md) | Математическая логика и теория алгоритмов | [ПР № 1–5](subjects/mlta/README.md) | [Typst](subjects/mlta/title-page.typ) |
| [`paszi`](subjects/paszi/README.md) | Программно-аппаратные средства защиты информации | [ЛР № 1–4](subjects/paszi/README.md#работы), [зачётная работа](subjects/paszi/coursework/README.md) | [Typst](subjects/paszi/title-page.typ) |
| [`timp`](subjects/timp/README.md) | Технологии и методы программирования | [ЛР № 1–3, 5 и 6](subjects/timp/README.md) | [Typst](subjects/timp/title-page.typ) |

## Структура работы

| Путь в `subjects/<код>/lab<N>/` | Содержимое |
| --- | --- |
| `README.md` | Тема, состояние, зависимости и ссылки на материалы работы |
| `Makefile` | Команды сборки, проверки и запуска |
| `task/` | Исходное задание и предоставленные материалы |
| `report/` | Исходник Typst, библиография, иллюстрации для вёрстки и готовый `report.pdf` |
| `artifacts/` | Решение, зависимости, данные и результаты проверок |
| `demo/` | Файлы, необходимые для показа на защите |

Папки добавляются по мере появления материалов. Порядок показа описывается в `README.md` или `DEFENSE.md` в корне работы. Отчёт и конспект могут ссылаться на одни и те же файлы решения. Титульник дисциплины лежит в её папке, общая вёрстка и графика находятся в [templates](templates).

## Команды

```sh
make help
make help SUBJECT=ibbd LAB=lab1
make check SUBJECT=ibbd LAB=lab1
make report SUBJECT=ibbd LAB=lab1
make run SUBJECT=timp LAB=lab5
```

Команды `help`, `check`, `report` и `run` можно запускать из корня с указанием работы. В папке лабораторной достаточно выполнить `make help`, чтобы увидеть доступные цели, включая специальные команды подготовки и экспериментов.

[AGENTS.md](AGENTS.md) описывает соглашения репозитория. Подготовка отчётов на Typst описана в [навыке gost-report](.agents/skills/gost-report/SKILL.md).
