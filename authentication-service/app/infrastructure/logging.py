"""Structured JSON logging with sensitive-value redaction."""
import json,logging,re
from datetime import datetime,timezone
SENSITIVE=re.compile(r'(password|token|secret|authorization)',re.I)
class JsonFormatter(logging.Formatter):
 def format(self,record):
  data={'timestamp':datetime.now(timezone.utc).isoformat(),'level':record.levelname,'service':'authentication-service','event':getattr(record,'event',record.getMessage()),'correlation_id':getattr(record,'correlation_id',None),'result':getattr(record,'result',None)}
  return json.dumps({k:('[REDACTED]' if SENSITIVE.search(k) else v) for k,v in data.items()},ensure_ascii=False)
def configure_logging():
 h=logging.StreamHandler(); h.setFormatter(JsonFormatter()); root=logging.getLogger(); root.handlers=[h]; root.setLevel(logging.INFO)
