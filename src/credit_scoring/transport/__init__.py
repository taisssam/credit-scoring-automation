"""Публичный gRPC-транспорт кредитного скоринга."""

from concurrent.futures import ThreadPoolExecutor

import grpc

from credit_scoring.application import ScoreApplication
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc

__all__ = ["create_server"]


class CreditScoringHandler(rpc.CreditScoringServiceServicer):
    def __init__(self, application: ScoreApplication) -> None:
        self._application = application


def create_server(application: ScoreApplication, bind_address: str) -> tuple[grpc.Server, int]:
    """Создать сервер и вернуть порт. Запуск выполняет вызывающий код."""
    server = grpc.server(ThreadPoolExecutor(max_workers=4))
    rpc.add_CreditScoringServiceServicer_to_server(CreditScoringHandler(application), server)
    port = server.add_insecure_port(bind_address)
    return server, port
