import logging

import structlog


def setup_logging(level: str = "INFO") -> None:
    min_level = getattr(logging, level.upper(), logging.INFO)
    structlog.configure(
        #processors se aplica a cada linea del log, agrega contexto
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level, #nivel de error o info
            structlog.processors.TimeStamper(fmt="iso", utc=True), #hora en utc 
            structlog.processors.JSONRenderer(), #convension a JSON
        ],
        wrapper_class=structlog.make_filtering_bound_logger(min_level), #descarta lo que este debajo del .env 
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )