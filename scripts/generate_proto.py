"""Генерация Python-модулей из канонической схемы Protobuf."""

from pathlib import Path

from grpc_tools import protoc


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    source = root / "docs" / "contracts"
    output = root / "src"
    package_path = "credit_scoring/generated"
    return protoc.main(
        [
            "grpc_tools.protoc",
            f"-I{package_path}={source}",
            f"--python_out={output}",
            f"--grpc_python_out={output}",
            f"{package_path}/credit_scoring.proto",
        ]
    )


if __name__ == "__main__":
    raise SystemExit(main())
