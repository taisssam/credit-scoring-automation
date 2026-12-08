# Credit Scoring Automation

Практическая работа 6 по курсу тестирования ПО ИТМО, вариант 5
Сервис предварительной оценки кредитной заявки на Python и gRPC с разработкой по TDD

Сервис предназначен для проверки возраста, дохода, суммы кредита, кредитного рейтинга и активной просрочки
Результат оценки - APPROVED или REJECTED со списком причин отказа

На этапе init подготовлены каркас проекта, контракт и план тестирования

## Установка

Требуются Python 3.12 и Git
Команды выполняются из корня клонированного репозитория

### Вход через Nix

При установленном Nix запустите команду

```sh
nix --extra-experimental-features 'nix-command flakes' develop
```

Окружение добавляет Python 3.12, Git и SQLite CLI
Версия Nixpkgs закреплена в `flake.lock`

Если direnv подключён к оболочке, разрешите загрузку окружения из каталога проекта

```sh
direnv allow
```

При входе в каталог direnv загрузит Nix-окружение, если доступна команда `nix`
Существующая `.venv` подключается и на системах без Nix

### Установка Python-зависимостей

Команды выполняются в Nix-окружении или с установленным Python 3.12

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
```

В Windows - py -3.12 для запуска Python и .venv\Scripts\Activate.ps1 для активации в PowerShell

На NixOS после установки или переустановки Ruff запустите в Nix-окружении с активной `.venv`

```sh
patch-venv-ruff
```

Команда настраивает бинарник Ruff внутри проекта на использование библиотек из Nix

### Локальный хук перед коммитом

На Linux и macOS после настройки `.venv` установите хук из корня репозитория

```sh
install -m 755 utils/pre-commit "$(git rev-parse --git-path hooks/pre-commit)"
```

Команда заменяет существующий локальный `pre-commit`, если он есть
Хук форматирует полностью подготовленные Python-файлы через Ruff и проверяет линтинг
Если форматирование изменило файлы, проверьте правки, добавьте их через `git add` и повторите коммит
Если Python-файл подготовлен частично, хук останавливает коммит до форматирования

## Проверки каркаса

```sh
python -m ruff check .
python -m ruff format --check .
python -m build --wheel --no-isolation
```

## CI

[Workflow](.github/workflows/ci.yml) запускает проверки при создании и обновлении PR в main, push в main и вручную
Проверяет зависимости, Ruff, сборку wheel, установку и импорт пакета в отдельном окружении
Логи проверок сохраняются в артефакте bootstrap-logs на 3 дня, включая неуспешные запуски

На этом этапе CI проверяет каркас, тестовые наборы подключаются вместе с их реализацией

## Документация

- [Требования задания и бизнес-правила](docs/requirements.md)
- [Protobuf-схема](docs/contracts/credit_scoring.proto)
- [Формат Money](docs/money-contract.md)
- [Архитектура и правила RPC](docs/architecture.md)
- [Тест-кейсы Unit, API, Contract и System](docs/test-cases.md)
- [Матрица покрытия требований](docs/traceability.md)
- [Критерии готовности к сдаче](docs/requirements.md#проверка-перед-сдачей)
