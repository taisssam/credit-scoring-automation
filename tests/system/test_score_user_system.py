import json
import os
import signal
import sqlite3
import subprocess
import sys
import venv
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

import grpc
import pytest

from credit_scoring.generated import credit_scoring_pb2 as pb
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc
from tests.support.credit_score_stub import CreditScoreStub, serve_credit_score_stub

pytestmark = pytest.mark.system
_START_TIMEOUT = 10
_STOP_TIMEOUT = 10
_RPC_TIMEOUT = 5


@pytest.fixture(scope="session")
def installed_python(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("installed-service")
    dist = directory / "dist"
    project = Path(__file__).resolve().parents[2]
    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(dist)],
        cwd=project,
        check=True,
        timeout=60,
    )
    (wheel,) = dist.glob("*.whl")
    environment = directory / "venv"
    venv.create(environment, with_pip=True)
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(
        [str(python), "-I", "-m", "pip", "install", str(wheel)],
        cwd=directory,
        check=True,
        timeout=120,
    )
    subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            "import sys, credit_scoring; from pathlib import Path; "
            "assert Path(credit_scoring.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())",
        ],
        cwd=directory,
        check=True,
        timeout=10,
    )
    return python


@pytest.fixture
def external_service() -> Iterator[tuple[str, CreditScoreStub]]:
    with serve_credit_score_stub() as (target, stub):
        stub.reply(
            101, pb.GetUserInfoResponse(user_id=101, credit_score=700, has_active_overdue=False)
        )
        yield target, stub


@contextmanager
def run_service(
    python: Path, database: Path, external_target: str
) -> Iterator[rpc.CreditScoringServiceStub]:
    args = [
        str(python),
        "-I",
        "-X",
        "utf8",
        "-m",
        "credit_scoring.server",
        "--bind",
        "127.0.0.1:0",
        "--credit-score-target",
        external_target,
        "--db-path",
        str(database),
        "--sqlite-timeout",
        "1",
    ]
    output: list[str] = []
    readiness: Queue[str | None] = Queue()
    with subprocess.Popen(
        args,
        cwd=database.parent,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    ) as process:
        stream = process.stdout
        assert stream is not None

        def collect_output() -> None:
            for line in stream:
                output.append(line)
                if line.startswith("READY "):
                    readiness.put(line.removeprefix("READY ").strip())
            readiness.put(None)

        reader = Thread(target=collect_output, daemon=True)
        reader.start()
        started = False
        try:
            try:
                target = readiness.get(timeout=_START_TIMEOUT)
            except Empty as error:
                raise AssertionError(f"Сервис не сообщил READY: {''.join(output)}") from error
            assert target is not None, f"Сервис завершился до READY: {''.join(output)}"
            host, _, port = target.rpartition(":")
            assert host == "127.0.0.1" and int(port) > 0
            with grpc.insecure_channel(target) as channel:
                grpc.channel_ready_future(channel).result(timeout=_START_TIMEOUT)
                started = True
                yield rpc.CreditScoringServiceStub(channel)
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    process.terminate()
                try:
                    process.wait(timeout=_STOP_TIMEOUT)
                except subprocess.TimeoutExpired as error:
                    process.kill()
                    process.wait(timeout=_STOP_TIMEOUT)
                    raise AssertionError(f"Сервис не остановился: {''.join(output)}") from error
            reader.join(timeout=_STOP_TIMEOUT)
            assert not reader.is_alive()
            if started:
                assert process.returncode == 0, "".join(output)


@pytest.fixture
def request_message() -> pb.ScoreUserRequest:
    return pb.ScoreUserRequest(
        user_id=101, age=30, income=pb.Money(rubles=30_000), amount=pb.Money(rubles=120_000)
    )


def read_evaluations(database: Path) -> list[dict[str, object]]:
    with closing(sqlite3.connect(database)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """SELECT user_id, age, income_rubles, income_hundredths,
                      amount_rubles, amount_hundredths, credit_score,
                      has_active_overdue, decision, reasons_json
                 FROM evaluations ORDER BY id"""
        ).fetchall()
    evaluations = []
    for row in rows:
        evaluation = dict(row)
        for field in ("income_rubles", "income_hundredths", "amount_rubles", "amount_hundredths"):
            assert type(evaluation[field]) is int
        evaluation["reasons"] = json.loads(evaluation.pop("reasons_json"))
        evaluations.append(evaluation)
    return evaluations


def expected_evaluation(**changes: object) -> dict[str, object]:
    return {
        "user_id": 101,
        "age": 30,
        "income_rubles": 30_000,
        "income_hundredths": 0,
        "amount_rubles": 120_000,
        "amount_hundredths": 0,
        "credit_score": 700,
        "has_active_overdue": 0,
        "decision": "APPROVED",
        "reasons": [],
        **changes,
    }


def test_s01_approves_and_persists_snapshot(
    installed_python: Path,
    tmp_path: Path,
    external_service: tuple[str, CreditScoreStub],
    request_message: pb.ScoreUserRequest,
) -> None:
    database = tmp_path / "evaluations.sqlite"
    target, stub = external_service
    with run_service(installed_python, database, target) as client:
        assert read_evaluations(database) == []

        response, call = client.ScoreUser.with_call(request_message, timeout=_RPC_TIMEOUT)

        assert call.code() == grpc.StatusCode.OK
        assert response == pb.ScoreUserResponse(decision=pb.DECISION_APPROVED)
        assert stub.requests == (101,)
        assert read_evaluations(database) == [expected_evaluation()]


def test_s02_persists_all_rejection_reasons_in_order(
    installed_python: Path,
    tmp_path: Path,
    external_service: tuple[str, CreditScoreStub],
    request_message: pb.ScoreUserRequest,
) -> None:
    database = tmp_path / "evaluations.sqlite"
    target, stub = external_service
    stub.reply(101, pb.GetUserInfoResponse(user_id=101, credit_score=599, has_active_overdue=True))
    request_message.age = 20
    request_message.income.CopyFrom(pb.Money(rubles=29_999, hundredths=99))
    request_message.amount.CopyFrom(pb.Money(rubles=360_000, hundredths=1))
    expected_reasons = [
        "AGE_OUT_OF_RANGE",
        "INCOME_TOO_LOW",
        "AMOUNT_EXCEEDS_LIMIT",
        "CREDIT_SCORE_TOO_LOW",
        "OVERDUE_DEBT",
    ]

    with run_service(installed_python, database, target) as client:
        response, call = client.ScoreUser.with_call(request_message, timeout=_RPC_TIMEOUT)

        assert call.code() == grpc.StatusCode.OK
        assert response.decision == pb.DECISION_REJECTED
        assert [pb.RejectionReason.Name(reason) for reason in response.reasons] == expected_reasons
        assert read_evaluations(database) == [
            expected_evaluation(
                age=20,
                income_rubles=29_999,
                income_hundredths=99,
                amount_rubles=360_000,
                amount_hundredths=1,
                credit_score=599,
                has_active_overdue=1,
                decision="REJECTED",
                reasons=expected_reasons,
            )
        ]


def test_s03_preserves_exact_amounts_and_repeats_evaluation_after_restart(
    installed_python: Path,
    tmp_path: Path,
    external_service: tuple[str, CreditScoreStub],
    request_message: pb.ScoreUserRequest,
) -> None:
    database = tmp_path / "evaluations.sqlite"
    target, _ = external_service
    request_message.income.hundredths = 1
    request_message.amount.CopyFrom(pb.Money(rubles=360_000, hundredths=13))
    expected_response = pb.ScoreUserResponse(
        decision=pb.DECISION_REJECTED, reasons=[pb.AMOUNT_EXCEEDS_LIMIT]
    )
    expected = expected_evaluation(
        income_hundredths=1,
        amount_rubles=360_000,
        amount_hundredths=13,
        decision="REJECTED",
        reasons=["AMOUNT_EXCEEDS_LIMIT"],
    )

    with run_service(installed_python, database, target) as client:
        first, first_call = client.ScoreUser.with_call(request_message, timeout=_RPC_TIMEOUT)
        assert first_call.code() == grpc.StatusCode.OK
        assert first == expected_response
        assert read_evaluations(database) == [expected]

    with run_service(installed_python, database, target) as client:
        assert read_evaluations(database) == [expected]

        second, second_call = client.ScoreUser.with_call(request_message, timeout=_RPC_TIMEOUT)

        assert second_call.code() == grpc.StatusCode.OK
        assert second == expected_response
        assert read_evaluations(database) == [expected, expected]


def test_s04_recovers_after_external_service_failure(
    installed_python: Path,
    tmp_path: Path,
    external_service: tuple[str, CreditScoreStub],
    request_message: pb.ScoreUserRequest,
) -> None:
    database = tmp_path / "evaluations.sqlite"
    target, stub = external_service
    stub.fail(101, grpc.StatusCode.UNAVAILABLE)
    with run_service(installed_python, database, target) as client:
        with pytest.raises(grpc.RpcError) as error:
            client.ScoreUser(request_message, timeout=_RPC_TIMEOUT)

        assert error.value.code() == grpc.StatusCode.UNAVAILABLE
        assert read_evaluations(database) == []

        stub.reply(
            101, pb.GetUserInfoResponse(user_id=101, credit_score=700, has_active_overdue=False)
        )
        response, call = client.ScoreUser.with_call(request_message, timeout=_RPC_TIMEOUT)

        assert call.code() == grpc.StatusCode.OK
        assert response == pb.ScoreUserResponse(decision=pb.DECISION_APPROVED)
        assert read_evaluations(database) == [expected_evaluation()]


def test_s05_reports_locked_database_without_persisting(
    installed_python: Path,
    tmp_path: Path,
    external_service: tuple[str, CreditScoreStub],
    request_message: pb.ScoreUserRequest,
) -> None:
    database = tmp_path / "evaluations.sqlite"
    target, stub = external_service
    with run_service(installed_python, database, target) as client:
        with closing(sqlite3.connect(database, isolation_level=None)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            try:
                with pytest.raises(grpc.RpcError) as error:
                    client.ScoreUser(request_message, timeout=_RPC_TIMEOUT)
            finally:
                lock.execute("ROLLBACK")

        assert stub.requests == (101,)
        assert read_evaluations(database) == []
        assert error.value.code() == grpc.StatusCode.INTERNAL
