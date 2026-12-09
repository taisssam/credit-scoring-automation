# Credit Scoring Automation

Практическая работа 6 по курсу тестирования ПО ИТМО, вариант 5

Сервис предварительной оценки кредитной заявки на Python и gRPC, разработанный по TDD

Сервис проверяет возраст, доход, сумму кредита, кредитный рейтинг и наличие активной просрочки по [требованиям варианта](docs/requirements.md)

Результат оценки - `APPROVED` или `REJECTED` со списком всех применимых причин отказа

### Обработка заявки

1. Публичный RPC `ScoreUser` принимает заявку и проверяет её формат
2. Сценарий `ScoreApplication` получает кредитные данные через порт, реализованный gRPC-клиентом внешнего Credit Score Service, клиент проверяет полноту ответа и совпадение `user_id`
3. Доменная функция `evaluate` выполняет оценку и формирует причины отказа в порядке правил R1-R6
4. Сервис сохраняет снимок заявки, кредитных данных и результата в SQLite, затем возвращает решение

### Технические решения

- Денежные значения представлены типом `Money`, который сохраняет точность до копейки при преобразованиях и расчёте лимита
- Для запроса к Credit Score Service установлен deadline 2 секунды, автоматические повторные запросы не выполняются

Подробное описание компонентов и правил взаимодействия приведено в [архитектуре сервиса](docs/architecture.md)

## Быстрый старт

Окружение проекта можно подготовить через Nix или установленный Python 3.12

Команды выполняются из корня репозитория

```sh
git clone https://github.com/taisssam/credit-scoring-automation.git
cd credit-scoring-automation
```

### 1. Подготовить окружение

#### Через Nix

При установленном Nix выполните

```sh
nix --extra-experimental-features 'nix-command flakes' develop
```

Окружение предоставляет Python 3.12, Git и SQLite CLI, версия Nixpkgs закреплена в `flake.lock`

На Linux окружение добавляет C++ runtime (`libstdc++` и `libgcc_s`) в `LD_LIBRARY_PATH` для загрузки бинарных модулей gRPC из pip-пакетов

Если direnv подключён к оболочке, вместо ручного входа выполните

```sh
direnv allow
```

Direnv загружает Nix-окружение при входе в каталог проекта и активирует существующую `.venv`

#### Через установленный Python

Требуются Python 3.12 и Git, для работы с SQLite используется стандартный модуль Python `sqlite3`

При использовании этого способа переходите к установке зависимостей

### 2. Установить зависимости

Для обоих способов подготовки окружения выполните

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
python -c "import grpc; import grpc_tools.protoc; print('gRPC imports OK')"
```

На NixOS после установки или переустановки Ruff выполните с активной `.venv`

```sh
patch-venv-ruff
```

Команда настраивает бинарник Ruff на библиотеки Nix

<details>
<summary>Windows и PowerShell</summary>

Для создания и активации окружения используйте

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Остальные команды установки с `python -m pip` остаются без изменений

Во втором терминале окружение активируется этой же командой

</details>

### 3. Запустить все тесты

Команда выполняется из корня проекта с активной `.venv`

```sh
python -m pytest tests -v --tb=short
```

Тестовые фикстуры запускают необходимые серверы и создают временную базу SQLite, предварительный ручной запуск сервиса не требуется

Команды установки через Python проверены на macOS, CI работает на Ubuntu

## Запуск сервиса вручную

Откройте два терминала в корне проекта

При использовании Nix в каждом терминале сначала войдите в окружение через `nix --extra-experimental-features 'nix-command flakes' develop` или direnv, затем активируйте `.venv`

**Терминал 1 - stub внешнего Credit Score Service**

```sh
source .venv/bin/activate
python tests/support/credit_score_stub.py --port 50052
```

Готовность stub подтверждается сообщением `READY 127.0.0.1:50052`

Для пользователя `101` настроен ответ с кредитным рейтингом `700` и отсутствием активной просрочки

**Терминал 2 - сервис кредитного скоринга**

```sh
source .venv/bin/activate
mkdir -p data
python -m credit_scoring.server --bind 127.0.0.1:50051 --credit-score-target 127.0.0.1:50052 --db-path ./data/evaluations.sqlite
```

Готовность сервиса подтверждается сообщением `READY 127.0.0.1:50051`

Публичный gRPC-метод - `ScoreUser`, данные сохраняются в `data/evaluations.sqlite`

В PowerShell используйте команду активации из блока Windows, для создания каталога выполните `New-Item -ItemType Directory -Force data`

Для остановки процессов нажмите `Ctrl+C` в каждом терминале

## Уровни тестов

| Уровень | Команда запуска | Назначение |
|---|---|---|
| Unit | `python -m pytest tests/unit -v` | Бизнес-правила, Money и application-слой без сети и БД |
| API | `python -m pytest tests/api -v` | Публичный gRPC API с тестовыми двойниками provider и repository |
| Contract | `python -m pytest tests/contract -v` | Protobuf-контракт и внешний gRPC-клиент с управляемым stub |
| System | `python -m pytest tests/system -v` | Собранный сервис, установленный из wheel и запущенный отдельным процессом с SQLite |

В System-тестах внешний Credit Score Service заменён stub, остальные компоненты используются без тестовых двойников

Полные сценарии находятся в [тест-кейсах](docs/test-cases.md), связь с требованиями - в [матрице](docs/traceability.md)

<details>
<summary>Линтинг, генерация Protobuf и сборка wheel</summary>

```sh
python -m ruff check .
python -m ruff format --check .
python scripts/generate_proto.py
git diff --exit-code -- src/credit_scoring/generated
python -m build --wheel --no-isolation
```

Источник схемы - [credit_scoring.proto](docs/contracts/credit_scoring.proto)

Повторная генерация должна оставлять generated-файлы без изменений

</details>

## CI и отчёты

Дополнительная часть выполнена - [workflow](.github/workflows/ci.yml) запускает тесты при создании и обновлении PR в `main`, при push в `main` и вручную

- `Quality and package` проверяет зависимости, Ruff, Protobuf и установленный wheel
- `Unit`, `API`, `Contract` и `System` выполняются независимо

Отчёты доступны в **Actions → запуск → Artifacts** и хранятся 14 дней

| Артефакт | Содержимое |
|---|---|
| `quality-logs` | Логи проверок качества и сборки |
| `test-logs-unit`, `test-logs-api`, `test-logs-contract`, `test-logs-system` | HTML, JUnit XML и логи своего уровня |

## PR и TDD

Начальная структура - [init-коммит](https://github.com/taisssam/credit-scoring-automation/commit/26d9b15e5b9815a70046ccca4b38c865b51642b2)

Рекомендуемый порядок просмотра PR

| PR | Что добавлено | Пример TDD |
|---|---|---|
| [#1](https://github.com/taisssam/credit-scoring-automation/pull/1) | Начальный CI | Инфраструктура |
| [#2](https://github.com/taisssam/credit-scoring-automation/pull/2) | Домен, Money и Unit-тесты | [Red](https://github.com/taisssam/credit-scoring-automation/commit/35c71f88f66c918dfdcbf88b8a2187077c66a468) → [Green](https://github.com/taisssam/credit-scoring-automation/commit/a33f8cd16f24316236a4d69c0025bf8d3c4be874) |
| [#5](https://github.com/taisssam/credit-scoring-automation/pull/5) | Внешний клиент, stub и Contract-тесты | [Red](https://github.com/taisssam/credit-scoring-automation/commit/3532504e019bbf5edcdb525f267ca277cd893e89) → [Green](https://github.com/taisssam/credit-scoring-automation/commit/e44de045289d0c1633f0bc21607b7c2f5307f654) |
| [#4](https://github.com/taisssam/credit-scoring-automation/pull/4), [#6](https://github.com/taisssam/credit-scoring-automation/pull/6) | Публичный API, SQLite, запуск сервиса, API- и System-тесты | API: [Red](https://github.com/taisssam/credit-scoring-automation/commit/97f765299e431877677cd29a1ffee31e4588174e) → [Green](https://github.com/taisssam/credit-scoring-automation/commit/a89f9897cefe37367a80836393c117a5761da476), System: [Red](https://github.com/taisssam/credit-scoring-automation/commit/133b37b40ea2e220ecb9f0c72ae711053ff88e84) → [Green](https://github.com/taisssam/credit-scoring-automation/commit/59be19078dd6b93d3018dac96524ab91df10d04d) |
| [#3](https://github.com/taisssam/credit-scoring-automation/pull/3) | Необязательное Nix-окружение и pre-commit hook | Инфраструктура |
| [#7](https://github.com/taisssam/credit-scoring-automation/pull/7) | Отдельные jobs и HTML/JUnit-отчёты | Инфраструктура |

PR #4 содержит историю разработки, PR #6 перенёс те же изменения в `main`

В таблице приведены пары Red → Green, отдельных Refactor-коммитов для этих примеров нет

Инфраструктурные PR содержат настройку окружения и CI, поэтому ссылки на TDD-циклы для них не приводятся

## Версия и отчёты тестирования

Коммит текущей версии README

```sh
git log -1 --format=%H -- README.md
```

Отчёты из [успешного запуска CI](https://github.com/taisssam/credit-scoring-automation/actions/runs/48317870804) относятся к реализации `58dbd5b`, на которой основана эта ветка

| Уровень | Скачать отчёт |
|---|---|
| Unit | [test-logs-unit](https://github.com/taisssam/credit-scoring-automation/actions/runs/48317870804/artifacts/16292621448) |
| API | [test-logs-api](https://github.com/taisssam/credit-scoring-automation/actions/runs/48317870804/artifacts/16292213102) |
| Contract | [test-logs-contract](https://github.com/taisssam/credit-scoring-automation/actions/runs/48317870804/artifacts/16292193358) |
| System | [test-logs-system](https://github.com/taisssam/credit-scoring-automation/actions/runs/48317870804/artifacts/16293845685) |

Каждый архив содержит HTML-отчёт, JUnit XML и лог запуска

Для просмотра отчёта распакуйте архив и откройте HTML-файл в браузере

Скачивание требует входа в GitHub, эти артефакты хранятся до 23 декабря 2026 года

### Ограничения

Внешний Credit Score Service заменён управляемым gRPC stub, интеграция с настоящим кредитным сервисом не проверялась

## Участники

Группа 5

| Участник | GitHub | Основная часть |
|---|---|---|
| Лукин Даниил Валерьевич | [Claucdan](https://github.com/Claucdan) | Application, API, SQLite, API- и System-тесты, Nix |
| Козлов Никита Сергеевич | [nkozlov1](https://github.com/nkozlov1) | Домен, Money и Unit-тесты |
| Минакова Таисия Алексеевна | [taisssam](https://github.com/taisssam) | Контракты, архитектура, документация, CI и отчёты |
| Марьясова Алёна Андреевна | [cloalenka](https://github.com/cloalenka) | Внешний клиент, Protobuf, stub и Contract-тесты |

## Дополнительная настройка

<details>
<summary>Pre-commit hook - необязательно, Linux и macOS</summary>

После настройки `.venv` выполните из корня проекта

```sh
install -m 755 utils/pre-commit "$(git rev-parse --git-path hooks/pre-commit)"
```

Команда заменяет существующий локальный hook

Хук форматирует полностью подготовленные Python-файлы и запускает Ruff

После автоматического форматирования проверьте изменения, выполните `git add` и повторите коммит

При частично подготовленных Python-файлах hook останавливает коммит, требуется подготовить файлы целиком или разделить изменения

</details>

## Документация

- [Требования и критерии сдачи](docs/requirements.md)
- [Архитектура и правила RPC](docs/architecture.md)
- [Protobuf-контракт](docs/contracts/credit_scoring.proto) и [Money](docs/money-contract.md)
- [Тест-кейсы](docs/test-cases.md) и [матрица покрытия требований](docs/traceability.md)
