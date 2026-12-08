import grpc

from credit_scoring.application.errors import (
    CreditServiceDeadlineExceeded,
    CreditServiceError,
    CreditServiceProtocolError,
    CreditServiceUnavailable,
)
from credit_scoring.domain import CreditInfo
from credit_scoring.generated import credit_scoring_pb2 as pb
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc


class CreditScoreClient:
    """Синхронный клиент внешнего Credit Score Service."""

    def __init__(self, target: str) -> None:
        self._channel = grpc.insecure_channel(target, options=(("grpc.enable_retries", 0),))
        self._stub = rpc.CreditScoreServiceStub(self._channel)

    def close(self) -> None:
        self._channel.close()

    def get_user_info(self, user_id: int) -> CreditInfo:
        try:
            response = self._stub.GetUserInfo(pb.GetUserInfoRequest(user_id=user_id), timeout=2)
        except grpc.RpcError as error:
            status = error.code()
            if status is grpc.StatusCode.DEADLINE_EXCEEDED:
                raise CreditServiceDeadlineExceeded("Истёк срок ожидания ответа") from error
            if status is grpc.StatusCode.UNAVAILABLE:
                raise CreditServiceUnavailable("Внешний сервис недоступен") from error
            raise CreditServiceError("Ошибка внешнего GetUserInfo") from error
        for field in ("user_id", "credit_score", "has_active_overdue"):
            if not response.HasField(field):
                raise CreditServiceProtocolError(f"В ответе отсутствует поле {field}")
        if response.user_id != user_id:
            raise CreditServiceProtocolError("В ответе указан другой пользователь")
        return CreditInfo(
            user_id=response.user_id,
            credit_score=response.credit_score,
            has_active_overdue=response.has_active_overdue,
        )
