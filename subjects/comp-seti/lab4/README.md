# Лабораторная работа № 4 — протоколы локальных сетей

[Задание](task/task.pdf) · [Пример отчёта](task/report.example.pdf) · [Отчёт PDF](report/report.pdf) · [Исходник Typst](report/report.typ) · [Команды](Makefile)

Выбран вариант 2 из [задания преподавателя](https://docs.google.com/document/d/1bg8a7JiHx8lcXnnKpeXk--duMkI6Z3nmaH-0fyatMxw/edit?tab=t.0#heading=h.32sx9ocq5zk8). В локальной части схемы три коммутатора соединены каскадом. PC1 и PC2 входят в VLAN 90 и подключены к IOU1 и IOU2 соответственно. PC3 входит в VLAN 110 на IOU2, PC4 — в VLAN 100 на IOU3. R1 подключён к IOU1 одним транком и обслуживает три сети 10.X.0.0/16. Шлюз каждого VLAN — 10.X.0.1, пул DHCP — 10.X.0.10–10.X.0.100 включительно. Опыты проводятся в пределах LAN, поэтому внешнее облако из задания не подключается.

[Схема](artifacts/generated/topology.svg), [план адресации и портов](artifacts/generated/plan.json), [конфигурации IOS](artifacts/configs/), [сборщик проекта GNS3](artifacts/build.py), [сценарий опытов](artifacts/experiment.py) и [проверка журналов и pcap](artifacts/verify.py) находятся в каталоге работы. В PDF включены теория VLAN по главе 11 Олиферов, конфигурация и методика проверки. Сверка исходных конфигураций выполнена. Для подтверждения пересылки кадров и DHCP требуется прогон в GNS3 с рабочими образами IOL.

## Сборка отчёта и сверка конфигураций

Нужны Python ≥ 3.9, Typst CLI, пакет Typst Gost `modern-g7-32` 0.2.0 и шрифты Times New Roman и Courier New. Из корня репозитория:

```sh
make help SUBJECT=comp-seti LAB=lab4
make -C subjects/comp-seti/lab4 check-configs
make report SUBJECT=comp-seti LAB=lab4
```

## Прогон GNS3

Для подготовленной конфигурации macOS нужны [GNS3 2.2.63](https://github.com/GNS3/gns3-gui/releases/tag/v2.2.63) в `/Applications`, Docker Desktop с поддержкой `linux/amd64` и [Wireshark с TShark](https://www.wireshark.org/download.html). На Apple Silicon вычислительный сервер запускается как `linux/amd64`. API и консоли контейнера опубликованы только на 127.0.0.1.

Нужны два совместимых образа Cisco IOL — L2 для IOU1–IOU3 и L3 для R1 — и файл `iourc.txt` для лицензии, действующей в вычислительном окружении из [compose.yaml](artifacts/stand/compose.yaml). Образы и лицензию запрашивают у преподавателя, если вуз предоставляет их для GNS3, или у Cisco. Образы из ISO Cisco Modeling Labs требуют отдельного права на использование в GNS3. [Документация GNS3 об IOL](https://docs.gns3.com/docs/emulators/non-native-iou-for-windows-and-osx) · [Условия Cisco CML](https://developer.cisco.com/docs/modeling-labs/cml-free/).

В каталоге работы выполните:

```sh
make setup
make build IMAGES="$HOME/Downloads/iol"
make run
make check
make report
```

`IMAGES` указывает на каталог с обоими образами и `iourc.txt`. Для коммутатора скрипт ожидает имя с префиксом `x86_64_crb_linux_l2-adventerprisek9`, для маршрутизатора — `x86_64_crb_linux-adventerprisek9`. Путь к созданному проекту печатается при сборке. Его можно открыть в установленном GNS3. Первый прогон запишет выводы и захваты в `artifacts/verification/`, после чего `make report` включит результаты. Для повторного прогона используйте свободный путь, например `make run RUN=artifacts/verification/runs/second` и `make check RUN=artifacts/verification/runs/second`. `make stop` останавливает вычислительный контейнер с сохранением проекта и образов.

## Сценарий показа после прогона

1. Открыть проект и сверить порты доступа и транки с выводами `show vlan brief` и `show interfaces trunk`.
2. Сравнить статические пробы до и после подключения R1. В `trunk-r1-iou1.pcap` применить фильтр `icmp.type == 8` и сопоставить две копии запроса PC1 → PC4 по адресам, идентификатору и номеру последовательности. Сравнить `vlan.id` и `ip.ttl` с захватом `access-iou3-pc4.pcap`.
3. Сверить четыре адреса, маски и шлюзы в выводах `show ip` VPCS с записями `show ip dhcp binding` на R1. Проверить выдачу только внутри заданных границ каждого пула.
