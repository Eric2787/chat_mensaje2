CREATE INDEX ix_users_status ON users(status);
/
CREATE INDEX ix_participants_user ON participants(user_id,left_at);
/
CREATE INDEX ix_messages_conv_time ON messages(conversation_id,created_at DESC);
/
CREATE INDEX ix_messages_sender_time ON messages(sender_id,created_at DESC);
/
CREATE INDEX ix_message_history_msg ON message_history(message_id,changed_at DESC);
/
CREATE INDEX ix_chat_sessions_user ON chat_sessions(user_id,status);
/
CREATE INDEX ix_audit_time ON audit_log(occurred_at DESC);
/
CREATE INDEX ix_audit_actor ON audit_log(actor_user_id,occurred_at DESC);
/
CREATE INDEX ix_audit_correlation ON audit_log(correlation_id);
/
CREATE INDEX ix_monitor_service_time ON monitoring_events(service_name,occurred_at DESC);
/
CREATE INDEX ix_files_owner_time ON files(owner_user_id,created_at DESC);
/
CREATE INDEX ix_files_sha ON files(sha256_hash);
/
CREATE INDEX ix_file_shares_file ON file_shares(file_id,revoked_at,expires_at);
/
CREATE INDEX ix_file_shares_user ON file_shares(target_user_id,revoked_at);
/
CREATE INDEX ix_file_shares_conv ON file_shares(conversation_id,revoked_at);
/
CREATE INDEX ix_download_file_time ON file_download_log(file_id,downloaded_at DESC);
/
CREATE INDEX ix_download_user_time ON file_download_log(user_id,downloaded_at DESC);
/

CREATE OR REPLACE VIEW v_active_participants AS
SELECT p.conversation_id,p.user_id,p.participant_role,p.joined_at,p.last_read_message_id
FROM participants p WHERE p.left_at IS NULL;
/
CREATE OR REPLACE VIEW v_conversation_messages AS
SELECT m.message_id,m.conversation_id,m.sender_id,m.message_type,m.encrypted_content,
       m.encryption_key_ref,m.reply_to_message_id,m.status,m.created_at,m.edited_at
FROM messages m WHERE m.deleted_at IS NULL;
/
CREATE OR REPLACE VIEW v_authorized_file_shares AS
SELECT fs.share_id,fs.file_id,fs.target_user_id,fs.conversation_id,fs.permission_level,fs.expires_at
FROM file_shares fs JOIN files f ON f.file_id=fs.file_id
WHERE fs.revoked_at IS NULL AND (fs.expires_at IS NULL OR fs.expires_at>SYSTIMESTAMP)
AND f.status='available' AND f.scan_status='clean';
/
CREATE OR REPLACE VIEW v_file_integrity AS
SELECT file_id,original_name,size_bytes,sha256_hash,status,scan_status,created_at
FROM files WHERE status<>'deleted';
/
CREATE OR REPLACE VIEW v_service_health_events AS
SELECT event_id,service_name,severity,event_name,correlation_id,metrics_json,occurred_at
FROM monitoring_events WHERE occurred_at>=SYSTIMESTAMP-INTERVAL '24' HOUR;
/
