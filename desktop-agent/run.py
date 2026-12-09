"""Start the KIRA Desktop Agent."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn  # noqa: E402

from app import config  # noqa: E402


def main() -> None:
    print("=" * 62)
    print(" KIRA Desktop Agent")
    print(f" Website   : http://{config.HOST}:{config.PORT}")
    print(f" Token file: {config.TOKEN_FILE}")
    try:
        print(f" Token     : {config.AUTH_TOKEN}")
    except Exception:
        pass
    print("=" * 62)
    uvicorn.run(
        "app.main:app",
        host=config.HOST,
        port=config.PORT,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
