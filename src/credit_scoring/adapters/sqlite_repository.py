"""Хранилище завершённых оценок в SQLite."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from credit_scoring.application.errors import StorageError
from credit_scoring.domain import EvaluationSnapshot

_CREATE_EVALUATIONS = """
CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    age INTEGER NOT NULL,
    income_rubles INTEGER NOT NULL CHECK (typeof(income_rubles) = 'integer'),
    income_hundredths INTEGER NOT NULL CHECK (
        typeof(income_hundredths) = 'integer' AND income_hundredths BETWEEN -99 AND 99
    ),
    amount_rubles INTEGER NOT NULL CHECK (typeof(amount_rubles) = 'integer'),
    amount_hundredths INTEGER NOT NULL CHECK (
        typeof(amount_hundredths) = 'integer' AND amount_hundredths BETWEEN -99 AND 99
    ),
    credit_score INTEGER NOT NULL,
    has_active_overdue INTEGER NOT NULL CHECK (has_active_overdue IN (0, 1)),
    decision TEXT NOT NULL,
    reasons_json TEXT NOT NULL,
    CHECK (income_rubles >= 0 OR income_hundredths <= 0),
    CHECK (income_rubles <= 0 OR income_hundredths >= 0),
    CHECK (amount_rubles >= 0 OR amount_hundredths <= 0),
    CHECK (amount_rubles <= 0 OR amount_hundredths >= 0)
)
"""

_INSERT_EVALUATION = """
INSERT INTO evaluations (
    user_id, age, income_rubles, income_hundredths, amount_rubles, amount_hundredths,
    credit_score, has_active_overdue, decision, reasons_json
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class SQLiteEvaluationRepository:
    def __init__(self, path: Path, *, timeout: float = 5.0) -> None:
        self._path = path
        self._timeout = timeout
        with self._transaction() as connection:
            connection.execute(_CREATE_EVALUATIONS)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        try:
            with (
                closing(
                    sqlite3.connect(self._path, timeout=self._timeout, autocommit=False)
                ) as connection,
                connection,
            ):
                yield connection
        except sqlite3.Error as error:
            raise StorageError("Ошибка транзакции SQLite") from error

    def save(self, snapshot: EvaluationSnapshot) -> None:
        request = snapshot.request
        credit_info = snapshot.credit_info
        result = snapshot.result
        with self._transaction() as connection:
            connection.execute(
                _INSERT_EVALUATION,
                (
                    request.user_id,
                    request.age,
                    request.income.rubles,
                    request.income.hundredths,
                    request.amount.rubles,
                    request.amount.hundredths,
                    credit_info.credit_score,
                    credit_info.has_active_overdue,
                    result.decision.name,
                    json.dumps([reason.name for reason in result.reasons]),
                ),
            )
