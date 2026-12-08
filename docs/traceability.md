# Матрица требований и тестов

Кейсы пока запланированы а не реализованы
Источник R-ID и D-ID - [требования](requirements.md)
Полные предусловия шаги и результаты - [каталог](test-cases.md)

| Кейс | Основание | Статус |
| --- | --- | --- |
| U01 | R1 | planned |
| U02 | R2 | planned |
| U03 | R3 | planned |
| U04 | R4 | planned |
| U05 | R5 | planned |
| U06 | R6 | planned |
| U07 | R7 | planned |
| U08 | R8 | planned |
| U09 | R9 | planned |
| U10 | D-MONEY | planned |
| U11 | D-MONEY | planned |
| U12 | R4 D-MONEY | planned |
| A01 | R8 D-MONEY D-STORAGE | planned |
| A02 | R7 D-RESPONSE | planned |
| A03 | R9 | planned |
| A04 | D-INPUT | planned |
| A05 | D-EXTERNAL D-ERRORS | planned |
| A06 | D-STORAGE D-ERRORS | planned |
| A07 | D-MONEY D-INPUT | planned |
| A08 | R3 D-INPUT D-MONEY | planned |
| C01 | D-EXTERNAL | planned |
| C02 | D-EXTERNAL | planned |
| C03 | D-EXTERNAL | planned |
| C04 | D-EXTERNAL | planned |
| C05 | D-EXTERNAL | planned |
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
