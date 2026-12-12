"""应用日志配置。

print 会直接写 stdout，而 logging 需要：
1. logger 级别允许；
2. 至少一个 handler；
3. 日志能够传播到 handler。

这里给 `app` 命名空间配置独立的 stdout handler，
不再依赖 uvicorn 或 IDE 是否配置了 root logger。
"""

import logging
import sys


def configure_logging() -> None:
    app_logger = logging.getLogger("app")
    app_logger.setLevel(logging.INFO)

    # 避免 uvicorn reload 或多次导入时重复添加 handler。
    if not app_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s [%(name)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        app_logger.addHandler(handler)

    # 已由 app logger 自己输出，阻止继续传播给 root，避免重复日志。
    app_logger.propagate = False
