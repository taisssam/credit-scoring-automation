"""Публичный gRPC-транспорт кредитного скоринга."""

from concurrent.futures import ThreadPoolExecutor

import grpc

from credit_scoring.application import ScoreApplication
from credit_scoring.application.errors import (
    CreditServiceDeadlineExceeded,
    CreditServiceError,
    CreditServiceUnavailable,
    StorageError,
)
from credit_scoring.domain import Money, ScoreRequest
from credit_scoring.generated import credit_scoring_pb2 as pb
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc

__all__ = ["create_server"]


class CreditScoringHandler(rpc.CreditScoringServiceServicer):
    def __init__(self, application: ScoreApplication) -> None:
        self._application = application

    def ScoreUser(
        self, request: pb.ScoreUserRequest, context: grpc.ServicerContext
    ) -> pb.ScoreUserResponse:
        missing_fields = [
            field for field in ("user_id", "age", "income", "amount") if not request.HasField(field)
        ]
        if missing_fields:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT, f"Отсутствуют поля: {', '.join(missing_fields)}"
            )
        if request.user_id <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "user_id должен быть положительным")

        try:
            score_request = ScoreRequest(
                user_id=request.user_id,
                age=request.age,
                income=Money(request.income.rubles, request.income.hundredths),
                amount=Money(request.amount.rubles, request.amount.hundredths),
            )
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Некорректный формат Money")

        try:
            result = self._application.score(score_request)
        except CreditServiceUnavailable:
            context.abort(grpc.StatusCode.UNAVAILABLE, "Сервис кредитных данных недоступен")
        except CreditServiceDeadlineExceeded:
            context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "Истёк срок ожидания кредитных данных")
        except CreditServiceError:
            context.abort(grpc.StatusCode.INTERNAL, "Не удалось получить кредитные данные")
        except StorageError:
            context.abort(grpc.StatusCode.INTERNAL, "Не удалось сохранить результат оценки")

        return pb.ScoreUserResponse(
            decision=pb.Decision.Value(f"DECISION_{result.decision.name}"),
            reasons=[pb.RejectionReason.Value(reason.name) for reason in result.reasons],
        )


def create_server(application: ScoreApplication, bind_address: str) -> tuple[grpc.Server, int]:
    """Создать сервер и вернуть порт. Запуск выполняет вызывающий код."""
    server = grpc.server(ThreadPoolExecutor(max_workers=4))
    rpc.add_CreditScoringServiceServicer_to_server(CreditScoringHandler(application), server)
    port = server.add_insecure_port(bind_address)
    return server, port
