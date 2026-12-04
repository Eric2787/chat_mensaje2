-- Objects owned exclusively by Audit Service (Oracle 19c)
CREATE TABLE audit_chain_head (
  chain_id NUMBER(1) CONSTRAINT pk_audit_chain_head PRIMARY KEY,
  sequence_no NUMBER(19) NOT NULL,
  event_hash VARCHAR2(64 CHAR) NOT NULL,
  updated_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
  CONSTRAINT ck_audit_chain_single CHECK (chain_id = 1)
);
INSERT INTO audit_chain_head(chain_id,sequence_no,event_hash) VALUES(1,0,RPAD('0',64,'0'));
CREATE TABLE audit_events (
  sequence_no NUMBER(19) CONSTRAINT pk_audit_events PRIMARY KEY,
  event_id VARCHAR2(64 CHAR) CONSTRAINT uq_audit_events_event_id UNIQUE NOT NULL,
  occurred_at TIMESTAMP(6) WITH TIME ZONE NOT NULL,
  received_at TIMESTAMP(6) WITH TIME ZONE NOT NULL,
  source_service VARCHAR2(64 CHAR) NOT NULL,
  action VARCHAR2(128 CHAR) NOT NULL,
  outcome VARCHAR2(16 CHAR) NOT NULL,
  severity VARCHAR2(16 CHAR) NOT NULL,
  actor_type VARCHAR2(16 CHAR) NOT NULL,
  actor_id VARCHAR2(128 CHAR), resource_type VARCHAR2(64 CHAR), resource_id VARCHAR2(128 CHAR),
  correlation_id VARCHAR2(128 CHAR), client_ip VARCHAR2(45 CHAR), metadata_json CLOB NOT NULL,
  previous_hash VARCHAR2(64 CHAR) NOT NULL, event_hash VARCHAR2(64 CHAR) NOT NULL,
  CONSTRAINT ck_audit_outcome CHECK(outcome IN('SUCCESS','FAILURE','DENIED')),
  CONSTRAINT ck_audit_severity CHECK(severity IN('INFO','WARNING','CRITICAL')),
  CONSTRAINT ck_audit_actor_type CHECK(actor_type IN('USER','SERVICE','SYSTEM','ANONYMOUS')),
  CONSTRAINT ck_audit_metadata_json CHECK(metadata_json IS JSON)
);
CREATE INDEX ix_audit_occurred ON audit_events(occurred_at);
CREATE INDEX ix_audit_actor ON audit_events(actor_id,occurred_at);
CREATE INDEX ix_audit_source_action ON audit_events(source_service,action,occurred_at);
CREATE INDEX ix_audit_resource ON audit_events(resource_type,resource_id,occurred_at);
-- Prevent UPDATE/DELETE, including accidental application writes.
CREATE OR REPLACE TRIGGER trg_audit_events_immutable
BEFORE UPDATE OR DELETE ON audit_events
BEGIN RAISE_APPLICATION_ERROR(-20001,'AUDIT_EVENTS is append-only'); END;
/
COMMIT;
