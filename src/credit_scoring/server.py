"""Запуск публичного сервиса кредитного скоринга."""

import argparse
import signal
from contextlib import closing
from pathlib import Path
from threading import Event

from credit_scoring.adapters.credit_score import CreditScoreClient
from credit_scoring.adapters.sqlite_repository import SQLiteEvaluationRepository
from credit_scoring.application import ScoreApplication
from credit_scoring.transport import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1:50051")
    parser.add_argument("--credit-score-target", required=True)
    parser.add_argument("--db-path", type=Path, required=True)
    parser.add_argument("--sqlite-timeout", type=float, default=5.0)
    args = parser.parse_args()

    shutdown = Event()

    def request_shutdown(_signum: int, _frame: object) -> None:
        shutdown.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, request_shutdown)

    repository = SQLiteEvaluationRepository(args.db_path, timeout=args.sqlite_timeout)
    with closing(CreditScoreClient(args.credit_score_target)) as provider:
        server, port = create_server(ScoreApplication(provider, repository), args.bind)
        server.start()
        try:
            host, _, _ = args.bind.rpartition(":")
            print(f"READY {host}:{port}", flush=True)
            shutdown.wait()
        finally:
            if not server.stop(grace=5).wait(timeout=6):
                raise TimeoutError("Не удалось остановить gRPC-сервер")


if __name__ == "__main__":
    main()
