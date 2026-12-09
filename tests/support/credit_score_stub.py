"""Управляемая gRPC-заглушка внешнего сервиса для Contract и System."""

import argparse
import signal
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Condition, Event

import grpc

from credit_scoring.generated import credit_scoring_pb2 as pb
from credit_scoring.generated import credit_scoring_pb2_grpc as rpc

_READY_TIMEOUT = 5
_HOLD_TIMEOUT = 10
_STOP_TIMEOUT = 5


@dataclass(frozen=True)
class _Reply:
    payload: bytes
    status: grpc.StatusCode | None
    gate: Event | None


class CreditScoreStub(rpc.CreditScoreServiceServicer):
    def __init__(self) -> None:
        self._changed = Condition()
        self._requests: list[int | None] = []
        self._replies: dict[int, _Reply] = {}
        self._gates: set[Event] = set()
        self._closed = False

    def reply(
        self, user_id: int, response: pb.GetUserInfoResponse, *, hold: bool = False
    ) -> Event | None:
        """Настроить ответ и вернуть событие освобождения, если ответ удерживается."""
        gate = Event() if hold else None
        payload = response.SerializeToString()
        with self._changed:
            if self._closed:
                raise RuntimeError("gRPC-заглушка уже остановлена")
            if gate is not None:
                self._gates.add(gate)
            self._replies[user_id] = _Reply(payload, None, gate)
        return gate

    def fail(self, user_id: int, status: grpc.StatusCode) -> None:
        if status is grpc.StatusCode.OK:
            raise ValueError("Для ошибки нужен статус, отличный от OK")
        with self._changed:
            if self._closed:
                raise RuntimeError("gRPC-заглушка уже остановлена")
            self._replies[user_id] = _Reply(b"", status, None)

    @property
    def requests(self) -> tuple[int | None, ...]:
        with self._changed:
            return tuple(self._requests)

    def wait_for_requests(self, count: int, *, timeout: float) -> bool:
        with self._changed:
            return self._changed.wait_for(lambda: len(self._requests) >= count, timeout)

    def close(self) -> None:
        with self._changed:
            self._closed = True
            for gate in self._gates:
                gate.set()

    def GetUserInfo(
        self, request: pb.GetUserInfoRequest, context: grpc.ServicerContext
    ) -> pb.GetUserInfoResponse:
        user_id = request.user_id if request.HasField("user_id") else None
        with self._changed:
            self._requests.append(user_id)
            reply = self._replies.get(user_id)
            self._changed.notify_all()

        if reply is None:
            context.abort(grpc.StatusCode.NOT_FOUND, "Для пользователя нет настроенного ответа")
        if reply.status is not None:
            context.abort(reply.status, "Настроенная ошибка внешнего сервиса")
        if reply.gate is not None and not reply.gate.wait(_HOLD_TIMEOUT):
            context.abort(grpc.StatusCode.INTERNAL, "Истёк лимит удержания ответа заглушкой")
        return pb.GetUserInfoResponse.FromString(reply.payload)


@contextmanager
def serve_credit_score_stub(port: int = 0) -> Iterator[tuple[str, CreditScoreStub]]:
    stub = CreditScoreStub()
    with ThreadPoolExecutor(max_workers=4) as executor:
        server = grpc.server(executor)
        rpc.add_CreditScoreServiceServicer_to_server(stub, server)
        actual_port = server.add_insecure_port(f"127.0.0.1:{port}")
        target = f"127.0.0.1:{actual_port}"
        server.start()
        try:
            with grpc.insecure_channel(target) as channel:
                grpc.channel_ready_future(channel).result(timeout=_READY_TIMEOUT)
            yield target, stub
        finally:
            stub.close()
            if not server.stop(grace=None).wait(_STOP_TIMEOUT):
                raise TimeoutError("Не удалось остановить gRPC-заглушку")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=50052)
    args = parser.parse_args()
    stop = Event()

    def request_shutdown(_signum: int, _frame: object) -> None:
        stop.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    with serve_credit_score_stub(args.port) as (target, stub):
        stub.reply(
            101, pb.GetUserInfoResponse(user_id=101, credit_score=700, has_active_overdue=False)
        )
        print(f"READY {target}", flush=True)
        stop.wait()


if __name__ == "__main__":
    main()
