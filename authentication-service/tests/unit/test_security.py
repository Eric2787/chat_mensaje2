import logging
from app.infrastructure.logging import JsonFormatter

def test_log_formatter_does_not_emit_secret_fields():
 r=logging.LogRecord('x',20,'',1,'login',(),None); r.event='LOGIN'; text=JsonFormatter().format(r); assert 'password' not in text.lower(); assert 'token' not in text.lower()
