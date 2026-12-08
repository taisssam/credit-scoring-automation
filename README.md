# Credit Scoring Automation

Практическая работа 6 по курсу тестирования ПО ИТМО, вариант 5
Сервис предварительной оценки кредитной заявки на Python и gRPC с разработкой по TDD

Сервис предназначен для проверки возраста, дохода, суммы кредита, кредитного рейтинга и активной просрочки
Результат оценки - APPROVED или REJECTED со списком причин отказа

Доменная функция `evaluate` возвращает все применимые причины отказа в порядке R1–R6
Денежный тип `Money` сохраняет точность до копейки при преобразованиях и расчёте лимита
Прикладной сценарий `ScoreApplication` получает кредитные данные через порт, выполняет оценку и сохраняет снимок перед возвратом результата

## Установка

Требуются Python 3.12 и Git
Команды выполняются из корня клонированного репозитория

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
```

В Windows - py -3.12 для запуска Python и .venv\Scripts\Activate.ps1 для активации в PowerShell

## Проверки

```sh
python -m ruff check .
python -m ruff format --check .
python -m build --wheel --no-isolation
python -m pytest tests/unit --junitxml=reports/unit.xml
```

Unit-тесты в `tests/unit` проверяют доменные правила, Money и прикладной сценарий без сети и БД
Кейсы U01–U12 и ссылки на тесты перечислены в [матрице требований](docs/traceability.md)
Домен участника 2 ([nkozlov1](https://github.com/nkozlov1)) проверен локально на [`1f70c51`](https://github.com/taisssam/credit-scoring-automation/commit/1f70c5147ed23f7438caa3e89761095cb756ef43), прошли 47 Unit-тестов

## CI

[Workflow](.github/workflows/ci.yml) запускает проверки при создании и обновлении PR в main, push в main и вручную
Проверяет зависимости, Ruff, сборку wheel, установку и импорт пакета в отдельном окружении, запускает Unit-тесты
Логи и отчёт JUnit сохраняются в артефакте bootstrap-logs на 3 дня, включая неуспешные запуски

Наборы API, Contract и System будут подключены вместе с соответствующими компонентами

## Документация

- [Требования задания и бизнес-правила](docs/requirements.md)
- [Protobuf-схема](docs/contracts/credit_scoring.proto)
- [Формат Money](docs/money-contract.md)
- [Архитектура и правила RPC](docs/architecture.md)
- [Тест-кейсы Unit, API, Contract и System](docs/test-cases.md)
- [Матрица покрытия требований](docs/traceability.md)
- [Критерии готовности к сдаче](docs/requirements.md#проверка-перед-сдачей)
