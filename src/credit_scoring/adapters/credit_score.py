import grpc

from credit_scoring.domain import CreditInfo
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc


class CreditScoreClient:
    """Синхронный клиент внешнего Credit Score Service."""

    def __init__(self, target: str) -> None:
        self._channel = grpc.insecure_channel(target, options=(("grpc.enable_retries", 0),))
        self._stub = rpc.CreditScoreServiceStub(self._channel)

    def close(self) -> None:
        self._channel.close()

    def get_user_info(self, user_id: int) -> CreditInfo:
        raise NotImplementedError
