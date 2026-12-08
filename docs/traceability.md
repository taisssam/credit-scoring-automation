# Матрица требований и тестов

Кейсы U01–U12 проверены локально на [`1f70c51`](https://github.com/taisssam/credit-scoring-automation/commit/1f70c5147ed23f7438caa3e89761095cb756ef43), все 47 вариантов прошли
Источник R-ID и D-ID - [требования](requirements.md)
Полные предусловия шаги и результаты - [каталог](test-cases.md)

| Кейс | Основание | Статус или тест |
| --- | --- | --- |
| U01 | R1 | [Границы возраста](../tests/unit/test_scoring.py#L49) |
| U02 | R2 | [Порог дохода](../tests/unit/test_scoring.py#L77) |
| U03 | R3 | [Положительная сумма](../tests/unit/test_scoring.py#L103) |
| U04 | R4 | [Лимит суммы](../tests/unit/test_scoring.py#L130) |
| U05 | R5 | [Порог рейтинга](../tests/unit/test_scoring.py#L176) |
| U06 | R6 | [Активная просрочка](../tests/unit/test_scoring.py#L197) |
| U07 | R7 | [Полный список причин](../tests/unit/test_scoring.py#L210) |
| U08 | R8 | [Одобрение базовой заявки](../tests/unit/test_scoring.py#L30) |
| U09 | R9 | [Независимость оценок](../tests/unit/test_scoring.py#L230) |
| U10 | D-MONEY | [Точное преобразование Money](../tests/unit/test_money.py#L20) |
| U11 | D-MONEY | [Невалидные пары Money](../tests/unit/test_money.py#L46) |
| U12 | R4 D-MONEY | [Точность расчёта лимита](../tests/unit/test_scoring.py#L157) |
| A01 | R8 D-MONEY D-STORAGE | planned, прикладной сценарий покрыт отдельным [Unit-тестом](../tests/unit/test_application.py) |
| A02 | R7 D-RESPONSE | planned |
| A03 | R9 | planned |
| A04 | D-INPUT | planned |
| A05 | D-EXTERNAL D-ERRORS | planned |
| A06 | D-STORAGE D-ERRORS | planned |
| A07 | D-MONEY D-INPUT | planned |
| A08 | R3 D-INPUT D-MONEY | planned |
| C01 | D-EXTERNAL | [Передача user_id и точное отображение ответа](../tests/contract/test_credit_score_client.py#L37), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C02 | D-EXTERNAL | [Регрессия значений false и true](../tests/contract/test_credit_score_client.py#L58), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C03 | D-EXTERNAL | [Отсутствующее обязательное поле](../tests/contract/test_credit_score_client.py#L79), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C04 | D-EXTERNAL | [Ответ с другим user_id](../tests/contract/test_credit_score_client.py#L93), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C05 | D-EXTERNAL | [Deadline](../tests/contract/test_credit_score_client.py#L105) и [ошибки RPC](../tests/contract/test_credit_score_client.py#L137), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C06 | D-MONEY D-INPUT | [Регрессия сериализации и presence](../tests/contract/test_schema.py), проверенный коммит [177edaf](https://github.com/taisssam/credit-scoring-automation/commit/177edaf) |
| S01 | R8 D-STORAGE | planned |
| S02 | R7 D-STORAGE D-RESPONSE | planned |
| S03 | R4 R9 D-MONEY D-STORAGE | planned |
| S04 | D-EXTERNAL D-STORAGE D-ERRORS | planned |
| S05 | D-STORAGE D-ERRORS | planned |

R1-R6 независимо проверяются в U01-U06
R7 проверяет полный набор причин через U07 A02 S02
R8 проверяется в U08 A01 S01
R9 проверяется в U09 A03 S03
Наличие всех уровней не требуется внутри каждого PR
Статус переводится в implemented только со ссылкой на фактический тест и проверенный коммит
