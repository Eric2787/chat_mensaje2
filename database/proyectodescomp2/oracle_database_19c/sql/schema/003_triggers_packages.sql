CREATE OR REPLACE TRIGGER trg_users_biu
BEFORE INSERT OR UPDATE ON users FOR EACH ROW
BEGIN
 IF INSERTING AND :NEW.user_id IS NULL THEN :NEW.user_id:=seq_users.NEXTVAL; END IF;
 :NEW.username:=LOWER(TRIM(:NEW.username)); :NEW.email:=LOWER(TRIM(:NEW.email)); :NEW.updated_at:=SYSTIMESTAMP;
END;
/
CREATE OR REPLACE TRIGGER trg_roles_bi BEFORE INSERT ON roles FOR EACH ROW
BEGIN IF :NEW.role_id IS NULL THEN :NEW.role_id:=seq_roles.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_permissions_bi BEFORE INSERT ON permissions FOR EACH ROW
BEGIN IF :NEW.permission_id IS NULL THEN :NEW.permission_id:=seq_permissions.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_conversations_biu BEFORE INSERT OR UPDATE ON conversations FOR EACH ROW
BEGIN IF INSERTING AND :NEW.conversation_id IS NULL THEN :NEW.conversation_id:=seq_conversations.NEXTVAL; END IF; :NEW.updated_at:=SYSTIMESTAMP; END;
/
CREATE OR REPLACE TRIGGER trg_messages_bi BEFORE INSERT ON messages FOR EACH ROW
BEGIN IF :NEW.message_id IS NULL THEN :NEW.message_id:=seq_messages.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_message_history_bi BEFORE INSERT ON message_history FOR EACH ROW
BEGIN IF :NEW.history_id IS NULL THEN :NEW.history_id:=seq_message_history.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_sessions_bi BEFORE INSERT ON chat_sessions FOR EACH ROW
BEGIN IF :NEW.session_id IS NULL THEN :NEW.session_id:=seq_chat_sessions.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_audit_bi BEFORE INSERT ON audit_log FOR EACH ROW
BEGIN IF :NEW.audit_id IS NULL THEN :NEW.audit_id:=seq_audit_log.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_monitor_bi BEFORE INSERT ON monitoring_events FOR EACH ROW
BEGIN IF :NEW.event_id IS NULL THEN :NEW.event_id:=seq_monitoring_events.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_policy_biu BEFORE INSERT OR UPDATE ON file_policies FOR EACH ROW
BEGIN IF INSERTING AND :NEW.policy_id IS NULL THEN :NEW.policy_id:=seq_file_policies.NEXTVAL; END IF; :NEW.updated_at:=SYSTIMESTAMP; END;
/
CREATE OR REPLACE TRIGGER trg_files_bi BEFORE INSERT ON files FOR EACH ROW
BEGIN
 IF :NEW.file_id IS NULL THEN :NEW.file_id:=seq_files.NEXTVAL; END IF;
 :NEW.extension:=LOWER(TRIM(LEADING '.' FROM :NEW.extension)); :NEW.mime_type:=LOWER(TRIM(:NEW.mime_type));
END;
/
CREATE OR REPLACE TRIGGER trg_file_shares_bi BEFORE INSERT ON file_shares FOR EACH ROW
BEGIN IF :NEW.share_id IS NULL THEN :NEW.share_id:=seq_file_shares.NEXTVAL; END IF; END;
/
CREATE OR REPLACE TRIGGER trg_download_bi BEFORE INSERT ON file_download_log FOR EACH ROW
BEGIN IF :NEW.download_id IS NULL THEN :NEW.download_id:=seq_file_download_log.NEXTVAL; END IF; END;
/
CREATE OR REPLACE PACKAGE pkg_file_security AS
 FUNCTION is_extension_allowed(p_extension VARCHAR2) RETURN NUMBER;
 FUNCTION is_mime_allowed(p_mime_type VARCHAR2) RETURN NUMBER;
 FUNCTION is_size_allowed(p_size_bytes NUMBER) RETURN NUMBER;
 FUNCTION has_file_access(p_file_id NUMBER,p_user_id NUMBER,p_conversation_id NUMBER DEFAULT NULL) RETURN NUMBER;
END pkg_file_security;
/
CREATE OR REPLACE PACKAGE BODY pkg_file_security AS
 FUNCTION active_policy RETURN file_policies%ROWTYPE IS l_policy file_policies%ROWTYPE;
 BEGIN SELECT * INTO l_policy FROM file_policies WHERE is_active=1 FETCH FIRST 1 ROW ONLY; RETURN l_policy;
 END;
 FUNCTION is_extension_allowed(p_extension VARCHAR2) RETURN NUMBER IS p file_policies%ROWTYPE; v VARCHAR2(30):=LOWER(TRIM(LEADING '.' FROM p_extension));
 BEGIN p:=active_policy; RETURN CASE WHEN INSTR(','||p.allowed_extensions||',',','||v||',')>0 THEN 1 ELSE 0 END; EXCEPTION WHEN NO_DATA_FOUND THEN RETURN 0; END;
 FUNCTION is_mime_allowed(p_mime_type VARCHAR2) RETURN NUMBER IS p file_policies%ROWTYPE; v VARCHAR2(255):=LOWER(TRIM(p_mime_type));
 BEGIN p:=active_policy; RETURN CASE WHEN INSTR(','||p.allowed_mime_types||',',','||v||',')>0 THEN 1 ELSE 0 END; EXCEPTION WHEN NO_DATA_FOUND THEN RETURN 0; END;
 FUNCTION is_size_allowed(p_size_bytes NUMBER) RETURN NUMBER IS p file_policies%ROWTYPE;
 BEGIN p:=active_policy; RETURN CASE WHEN p_size_bytes>0 AND p_size_bytes<=p.max_file_size_bytes THEN 1 ELSE 0 END; EXCEPTION WHEN NO_DATA_FOUND THEN RETURN 0; END;
 FUNCTION has_file_access(p_file_id NUMBER,p_user_id NUMBER,p_conversation_id NUMBER DEFAULT NULL) RETURN NUMBER IS n NUMBER;
 BEGIN
  SELECT COUNT(*) INTO n FROM files f WHERE f.file_id=p_file_id AND f.status='available' AND f.scan_status='clean'
  AND (f.owner_user_id=p_user_id OR EXISTS(SELECT 1 FROM v_authorized_file_shares s WHERE s.file_id=f.file_id AND
   (s.target_user_id=p_user_id OR (s.conversation_id=p_conversation_id AND EXISTS(SELECT 1 FROM v_active_participants ap WHERE ap.conversation_id=s.conversation_id AND ap.user_id=p_user_id)))));
  RETURN CASE WHEN n>0 THEN 1 ELSE 0 END;
 END;
END pkg_file_security;
/
INSERT INTO file_policies(policy_name,max_file_size_bytes,allowed_extensions,allowed_mime_types)
VALUES('default',52428800,'pdf,doc,docx,xls,xlsx,ppt,pptx,txt,csv,json,xml,jpg,jpeg,png,gif,zip,rar,7z',
'application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.ms-excel,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-powerpoint,application/vnd.openxmlformats-officedocument.presentationml.presentation,text/plain,text/csv,application/json,application/xml,text/xml,image/jpeg,image/png,image/gif,application/zip,application/vnd.rar,application/x-7z-compressed');
