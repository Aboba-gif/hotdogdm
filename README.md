<h1 align="center">
  <br>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hotdogdm-dark.svg">
    <img src="assets/hotdogdm-light.svg" width="390" alt="hotdogdm">
  </picture>
  <br>
</h1>

[![Python 3.11+](assets/badges/python.svg)](pyproject.toml)
[![types: py.typed](assets/badges/types.svg)](docs/api.md#hddm)
[![parallel: MPI](assets/badges/mpi.svg)](#mpi)
[![license: BSD-3-Clause](assets/badges/license.svg)](LICENSE)

**hotdogdm** показывает прогресс Python-цикла в терминале и Jupyter. Один 🌭 за каждые 10 %, целый процент справа.

[Справочник API](docs/api.md) · [Примеры](examples/) · [Участие в разработке](CONTRIBUTING.md)

```text
Загрузка [🌭🌭🌭▫️▫️▫️▫️▫️▫️▫️] 37%
```

```python
from time import sleep
from hotdogdm import hddm

for _ in hddm(range(100), desc="Загрузка"):
    sleep(0.02)
```

В терминале шкала обновляется на месте, в Jupyter — в одной области вывода. Терминальный вывод идёт в `stderr`. При перенаправлении в файл там будут обычные строки с процентами.

## Установка

Для установки нужен Python 3.11 или новее.

```sh
python -m pip install hotdogdm
```

Для установки из исходников выполните `python -m pip install .` в корне репозитория.

## Ручной счётчик

```python
from hotdogdm import hddm

with hddm(total=100) as bar:
    bar.update(37)
```

При выходе из этого блока на шкале останется 37 %. В цикле по генератору передайте `total`, если знаете его длину. Без общего объёма `hddm` показывает число обработанных элементов.

## Своя тема

Для пивных кружек достаточно `hddm(range(100), theme="beer")`. Свои символы можно задать в файле `progress.toml`.

```toml
[hotdogdm]
theme = "blocks"

[themes.blocks]
filled = "#"
empty = "."
```

Передайте `config="progress.toml"` в `hddm()` или задайте путь в переменной окружения `HOTDOGDM_CONFIG`. Оба поля принимают многострочные строки TOML. В теме `arcade` каждое деление занимает три строки терминала. [Пример ASCII-арта](examples/themes.toml)

## MPI

Пример для четырёх процессов. На машине должна быть установлена реализация MPI. Выполните команды из каталога репозитория с примерами.

```sh
python -m pip install "hotdogdm[mpi]"
mpiexec -n 4 python examples/mpi_batches.py
```

Каждый процесс передаёт свой объём работы в `mpi_progress(comm, local_total=...)`. Метод `update()` меняет локальный счётчик. На общей границе этапа все процессы вызывают `sync()` в одинаковом порядке, включая процессы без работы на этом этапе. Процесс с рангом 0 показывает общий процент. [Полный пример](examples/mpi_batches.py)
