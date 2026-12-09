# Credit Scoring Automation

Практическая работа 6 по курсу тестирования ПО ИТМО, вариант 5
Сервис предварительной оценки кредитной заявки на Python и gRPC с разработкой по TDD

Сервис предназначен для проверки возраста, дохода, суммы кредита, кредитного рейтинга и активной просрочки
Результат оценки - APPROVED или REJECTED со списком причин отказа

Доменная функция `evaluate` возвращает все применимые причины отказа в порядке R1–R6
Денежный тип `Money` сохраняет точность до копейки при преобразованиях и расчёте лимита
Прикладной сценарий `ScoreApplication` получает кредитные данные через порт, выполняет оценку и сохраняет снимок перед возвратом результата
Внешний gRPC-клиент получает кредитные данные, проверяет полноту ответа и совпадение user_id
Для внешнего вызова установлен deadline 2 секунды, автоматических повторов нет
Публичный RPC `ScoreUser` проверяет формат заявки и возвращает решение после сохранения оценки
Собранный сервис сохраняет оценки в SQLite и использует gRPC-клиент для получения кредитных данных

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

## Проверки

```sh
python -m ruff check .
python -m ruff format --check .
python scripts/generate_proto.py
git diff --exit-code -- src/credit_scoring/generated
python -m build --wheel --no-isolation
python -m pytest tests/unit --junitxml=reports/unit.xml
python -m pytest tests/api --junitxml=reports/api.xml
python -m pytest tests/contract --junitxml=reports/contract.xml
python -m pytest tests/system --junitxml=reports/system.xml
```

Unit-тесты в `tests/unit` проверяют доменные правила, Money и прикладной сценарий без сети и БД
Кейсы U01–U12 и ссылки на тесты перечислены в [матрице требований](docs/traceability.md)
Домен участника 2 ([nkozlov1](https://github.com/nkozlov1)) проверен локально на [`1f70c51`](https://github.com/taisssam/credit-scoring-automation/commit/1f70c5147ed23f7438caa3e89761095cb756ef43), прошли 47 Unit-тестов

[API-тесты A01–A08](tests/api/test_score_user.py) вызывают настоящий gRPC-сервер с двойниками provider и repository
На `59be190` локально прошли все 103 теста, включая 48 Unit, 27 API, 23 Contract и 5 System
System-тесты устанавливают wheel в отдельную `.venv`, запускают сервис отдельным процессом и читают SQLite через независимое соединение

Регрессия [C06](tests/contract/test_schema.py) проверяет точную передачу Money и различие между отсутствующим и присутствующим нулём
Проверенный коммит C06 - [177edaf](https://github.com/taisssam/credit-scoring-automation/commit/177edaf)
[C01–C05](tests/contract/test_credit_score_client.py) проверяют настоящий клиент по gRPC с управляемой заглушкой
Проверенная реализация клиента - [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d)
Модели клиента основаны на домене из [PR №2](https://github.com/taisssam/credit-scoring-automation/pull/2)

## Запуск тестовой заглушки

```sh
python tests/support/credit_score_stub.py --port 50052
```

[Заглушка](tests/support/credit_score_stub.py) выводит `READY 127.0.0.1:50052` после проверки готовности
При локальном запуске для пользователя 101 настроены рейтинг 700 и отсутствие просрочки
Порт 0 позволяет выбрать свободный порт, Ctrl+C или SIGTERM останавливает сервер
Для Contract и System используйте `serve_credit_score_stub()` с отдельными ответами и журналом на каждый тест

## Запуск сервиса

При работающей тестовой заглушке запустите в другом терминале с активной `.venv`

```sh
mkdir -p data
python -m credit_scoring.server --bind 127.0.0.1:50051 \
  --credit-score-target 127.0.0.1:50052 --db-path ./data/evaluations.sqlite
```

Сервис выводит `READY 127.0.0.1:50051` после подготовки SQLite и запуска gRPC
Для автоматического выбора порта используйте `--bind 127.0.0.1:0`. Фактический порт будет указан в `READY`
Ctrl+C или SIGTERM запускает штатную остановку. Параметр `--sqlite-timeout` задаёт время ожидания блокировки SQLite в секундах, по умолчанию 5

## CI

[Workflow](.github/workflows/ci.yml) запускает проверки при создании и обновлении PR в main, push в main и вручную
Проверяет зависимости, Ruff, воспроизводимость генерации Protobuf, Unit, API, Contract, System, сборку wheel и импорт компонентов из установленного пакета
Логи и отчёты JUnit сохраняются в артефакте bootstrap-logs на 3 дня, включая неуспешные запуски

## Документация

- [Требования задания и бизнес-правила](docs/requirements.md)
- [Protobuf-схема](docs/contracts/credit_scoring.proto)
- [Формат Money](docs/money-contract.md)
- [Архитектура и правила RPC](docs/architecture.md)
- [Тест-кейсы Unit, API, Contract и System](docs/test-cases.md)
- [Матрица покрытия требований](docs/traceability.md)
- [Критерии готовности к сдаче](docs/requirements.md#проверка-перед-сдачей)
