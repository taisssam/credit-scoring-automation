# Матрица требований и тестов

Кейсы U01–U12 проверены локально на [`1f70c51`](https://github.com/taisssam/credit-scoring-automation/commit/1f70c5147ed23f7438caa3e89761095cb756ef43), все 47 вариантов прошли
Кейсы A01–A08 и S01–S05 проверены локально на `59be190`. Прошли 27 API-тестов, включая проверку соответствия enum, и 5 System-тестов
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
| A01 | R8 D-MONEY D-STORAGE | [Успешный ответ и точный снимок](../tests/api/test_score_user.py#L71), [ожидание save](../tests/api/test_score_user.py#L93) |
| A02 | R7 D-RESPONSE D-STORAGE | [Полный список причин в ответе и снимке](../tests/api/test_score_user.py#L130) |
| A03 | R9 D-STORAGE | [Повторный запрос и оба снимка](../tests/api/test_score_user.py#L172) |
| A04 | D-INPUT | [Обязательные поля и user_id](../tests/api/test_score_user.py#L214) |
| A05 | D-EXTERNAL D-ERRORS | [Статусы ошибок provider](../tests/api/test_score_user.py#L293) |
| A06 | D-STORAGE D-ERRORS | [Ошибка сохранения](../tests/api/test_score_user.py#L311) |
| A07 | D-MONEY D-INPUT | [Отсутствующие и некорректные суммы](../tests/api/test_score_user.py#L240) |
| A08 | R3 D-INPUT D-MONEY | [Нулевая и отрицательная сумма](../tests/api/test_score_user.py#L264) |
| C01 | D-EXTERNAL | [Передача user_id и точное отображение ответа](../tests/contract/test_credit_score_client.py#L37), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C02 | D-EXTERNAL | [Регрессия значений false и true](../tests/contract/test_credit_score_client.py#L58), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C03 | D-EXTERNAL | [Отсутствующее обязательное поле](../tests/contract/test_credit_score_client.py#L79), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C04 | D-EXTERNAL | [Ответ с другим user_id](../tests/contract/test_credit_score_client.py#L93), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C05 | D-EXTERNAL | [Deadline](../tests/contract/test_credit_score_client.py#L105) и [ошибки RPC](../tests/contract/test_credit_score_client.py#L137), [2e82e1d](https://github.com/taisssam/credit-scoring-automation/commit/2e82e1d) |
| C06 | D-MONEY D-INPUT | [Регрессия сериализации и presence](../tests/contract/test_schema.py), проверенный коммит [177edaf](https://github.com/taisssam/credit-scoring-automation/commit/177edaf) |
| S01 | R8 D-STORAGE | [Одобрение и сохранение снимка](../tests/system/test_score_user_system.py#L189) |
| S02 | R7 D-STORAGE D-RESPONSE | [Все причины отказа в ответе и SQLite](../tests/system/test_score_user_system.py#L208) |
| S03 | R4 R9 D-MONEY D-STORAGE | [Дробные суммы и повтор после перезапуска](../tests/system/test_score_user_system.py#L249) |
| S04 | D-EXTERNAL D-STORAGE D-ERRORS | [Восстановление после сбоя внешнего сервиса](../tests/system/test_score_user_system.py#L286) |
| S05 | D-STORAGE D-ERRORS | [Ошибка при блокировке SQLite](../tests/system/test_score_user_system.py#L312) |

R1-R6 независимо проверяются в U01-U06
R7 проверяет полный набор причин через U07 A02 S02
R8 проверяется в U08 A01 S01
R9 проверяется в U09 A03 S03
Наличие всех уровней не требуется внутри каждого PR
Статус переводится в implemented только со ссылкой на фактический тест и проверенный коммит
