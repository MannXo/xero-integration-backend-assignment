from loguru import logger
import sys
from pathlib import Path


def setup_logging():
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    logger.remove()

    # Console log
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<yellow>[{extra[trace_id]}]</yellow> <level>{message}</level>",
        level="DEBUG",
        colorize=True,
    )

    # File log
    logger.add(
        log_dir / "app.log",
        rotation="1 day",
        retention="7 days",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | "
        "[{extra[trace_id]}] {message}",
        level="INFO",
        encoding="utf-8",
    )
