CREATE TABLE schema_migrations (
 version VARCHAR2(100 CHAR) PRIMARY KEY,
 description VARCHAR2(500 CHAR) NOT NULL,
 checksum CHAR(64 CHAR) NOT NULL,
 state VARCHAR2(20 CHAR) NOT NULL CHECK (state IN ('pending','applied','failed')),
 applied_at TIMESTAMP(6) WITH TIME ZONE,
 CONSTRAINT ck_schema_migration_sha CHECK (REGEXP_LIKE(checksum,'^[0-9a-f]{64}$'))
);
/

CREATE TABLE roles (
 role_id NUMBER(19) NOT NULL, role_code VARCHAR2(50 CHAR) NOT NULL,
 role_name VARCHAR2(100 CHAR) NOT NULL, description VARCHAR2(500 CHAR),
 is_system NUMBER(1) DEFAULT 0 NOT NULL, created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_roles PRIMARY KEY(role_id), CONSTRAINT uq_roles_code UNIQUE(role_code),
 CONSTRAINT ck_roles_system CHECK(is_system IN(0,1))
);
/
CREATE SEQUENCE seq_roles START WITH 1 INCREMENT BY 1 CACHE 100 NOCYCLE;
/

CREATE TABLE permissions (
 permission_id NUMBER(19) NOT NULL, permission_code VARCHAR2(100 CHAR) NOT NULL,
 description VARCHAR2(500 CHAR), created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_permissions PRIMARY KEY(permission_id), CONSTRAINT uq_permissions_code UNIQUE(permission_code)
);
/
CREATE SEQUENCE seq_permissions START WITH 1 INCREMENT BY 1 CACHE 100 NOCYCLE;
/

CREATE TABLE users (
 user_id NUMBER(19) NOT NULL, username VARCHAR2(100 CHAR) NOT NULL, email VARCHAR2(320 CHAR) NOT NULL,
 password_hash VARCHAR2(255 CHAR) NOT NULL, display_name VARCHAR2(150 CHAR) NOT NULL,
 status VARCHAR2(20 CHAR) DEFAULT 'active' NOT NULL, token_version NUMBER(10) DEFAULT 0 NOT NULL,
 failed_login_count NUMBER(5) DEFAULT 0 NOT NULL, locked_until TIMESTAMP(6) WITH TIME ZONE,
 last_login_at TIMESTAMP(6) WITH TIME ZONE, created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 updated_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_users PRIMARY KEY(user_id), CONSTRAINT uq_users_username UNIQUE(username),
 CONSTRAINT uq_users_email UNIQUE(email), CONSTRAINT ck_users_status CHECK(status IN('active','inactive','locked','deleted')),
 CONSTRAINT ck_users_failed CHECK(failed_login_count>=0)
);
/
CREATE SEQUENCE seq_users START WITH 1 INCREMENT BY 1 CACHE 1000 NOCYCLE;
/

CREATE TABLE user_roles (
 user_id NUMBER(19) NOT NULL, role_id NUMBER(19) NOT NULL,
 granted_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL, granted_by NUMBER(19),
 CONSTRAINT pk_user_roles PRIMARY KEY(user_id,role_id),
 CONSTRAINT fk_ur_user FOREIGN KEY(user_id) REFERENCES users(user_id),
 CONSTRAINT fk_ur_role FOREIGN KEY(role_id) REFERENCES roles(role_id),
 CONSTRAINT fk_ur_granter FOREIGN KEY(granted_by) REFERENCES users(user_id)
);
/
CREATE TABLE role_permissions (
 role_id NUMBER(19) NOT NULL, permission_id NUMBER(19) NOT NULL,
 CONSTRAINT pk_role_permissions PRIMARY KEY(role_id,permission_id),
 CONSTRAINT fk_rp_role FOREIGN KEY(role_id) REFERENCES roles(role_id),
 CONSTRAINT fk_rp_permission FOREIGN KEY(permission_id) REFERENCES permissions(permission_id)
);
/

CREATE TABLE conversations (
 conversation_id NUMBER(19) NOT NULL, conversation_type VARCHAR2(20 CHAR) NOT NULL,
 title VARCHAR2(200 CHAR), created_by NUMBER(19) NOT NULL,
 status VARCHAR2(20 CHAR) DEFAULT 'active' NOT NULL,
 created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 updated_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_conversations PRIMARY KEY(conversation_id),
 CONSTRAINT fk_conv_creator FOREIGN KEY(created_by) REFERENCES users(user_id),
 CONSTRAINT ck_conv_type CHECK(conversation_type IN('direct','group')),
 CONSTRAINT ck_conv_status CHECK(status IN('active','archived','deleted'))
);
/
CREATE SEQUENCE seq_conversations START WITH 1 INCREMENT BY 1 CACHE 1000 NOCYCLE;
/

CREATE TABLE participants (
 conversation_id NUMBER(19) NOT NULL, user_id NUMBER(19) NOT NULL,
 participant_role VARCHAR2(20 CHAR) DEFAULT 'member' NOT NULL,
 joined_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 left_at TIMESTAMP(6) WITH TIME ZONE, last_read_message_id NUMBER(19),
 CONSTRAINT pk_participants PRIMARY KEY(conversation_id,user_id),
 CONSTRAINT fk_part_conv FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id),
 CONSTRAINT fk_part_user FOREIGN KEY(user_id) REFERENCES users(user_id),
 CONSTRAINT ck_part_role CHECK(participant_role IN('owner','admin','member')),
 CONSTRAINT ck_part_dates CHECK(left_at IS NULL OR left_at>=joined_at)
);
/

CREATE TABLE messages (
 message_id NUMBER(19) NOT NULL, conversation_id NUMBER(19) NOT NULL, sender_id NUMBER(19) NOT NULL,
 client_message_id VARCHAR2(64 CHAR) NOT NULL, message_type VARCHAR2(20 CHAR) DEFAULT 'text' NOT NULL,
 encrypted_content CLOB, encryption_key_ref VARCHAR2(200 CHAR), reply_to_message_id NUMBER(19),
 status VARCHAR2(20 CHAR) DEFAULT 'sent' NOT NULL,
 created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 edited_at TIMESTAMP(6) WITH TIME ZONE, deleted_at TIMESTAMP(6) WITH TIME ZONE,
 CONSTRAINT pk_messages PRIMARY KEY(message_id),
 CONSTRAINT uq_msg_client UNIQUE(sender_id,client_message_id),
 CONSTRAINT fk_msg_conv FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id),
 CONSTRAINT fk_msg_sender FOREIGN KEY(sender_id) REFERENCES users(user_id),
 CONSTRAINT fk_msg_reply FOREIGN KEY(reply_to_message_id) REFERENCES messages(message_id),
 CONSTRAINT ck_msg_type CHECK(message_type IN('text','file','system')),
 CONSTRAINT ck_msg_status CHECK(status IN('sent','delivered','read','deleted'))
) LOB(encrypted_content) STORE AS SECUREFILE (COMPRESS MEDIUM);
/
CREATE SEQUENCE seq_messages START WITH 1 INCREMENT BY 1 CACHE 5000 NOCYCLE;
/
ALTER TABLE participants ADD CONSTRAINT fk_part_last_msg FOREIGN KEY(last_read_message_id) REFERENCES messages(message_id);
/

CREATE TABLE message_history (
 history_id NUMBER(19) NOT NULL, message_id NUMBER(19) NOT NULL, version_no NUMBER(10) NOT NULL,
 encrypted_content CLOB, encryption_key_ref VARCHAR2(200 CHAR), change_type VARCHAR2(20 CHAR) NOT NULL,
 changed_by NUMBER(19) NOT NULL, changed_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_message_history PRIMARY KEY(history_id), CONSTRAINT uq_msg_hist_ver UNIQUE(message_id,version_no),
 CONSTRAINT fk_mh_msg FOREIGN KEY(message_id) REFERENCES messages(message_id),
 CONSTRAINT fk_mh_user FOREIGN KEY(changed_by) REFERENCES users(user_id),
 CONSTRAINT ck_mh_type CHECK(change_type IN('created','edited','deleted'))
) LOB(encrypted_content) STORE AS SECUREFILE (COMPRESS MEDIUM);
/
CREATE SEQUENCE seq_message_history START WITH 1 INCREMENT BY 1 CACHE 2000 NOCYCLE;
/

CREATE TABLE chat_sessions (
 session_id NUMBER(19) NOT NULL, user_id NUMBER(19) NOT NULL,
 session_token_hash CHAR(64 CHAR) NOT NULL, client_ip VARCHAR2(45 CHAR), user_agent VARCHAR2(500 CHAR),
 connected_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 disconnected_at TIMESTAMP(6) WITH TIME ZONE, last_heartbeat_at TIMESTAMP(6) WITH TIME ZONE,
 status VARCHAR2(20 CHAR) DEFAULT 'connected' NOT NULL,
 CONSTRAINT pk_chat_sessions PRIMARY KEY(session_id), CONSTRAINT uq_session_hash UNIQUE(session_token_hash),
 CONSTRAINT fk_session_user FOREIGN KEY(user_id) REFERENCES users(user_id),
 CONSTRAINT ck_session_sha CHECK(REGEXP_LIKE(session_token_hash,'^[0-9a-f]{64}$')),
 CONSTRAINT ck_session_status CHECK(status IN('connected','disconnected','expired'))
);
/
CREATE SEQUENCE seq_chat_sessions START WITH 1 INCREMENT BY 1 CACHE 1000 NOCYCLE;
/

CREATE TABLE audit_log (
 audit_id NUMBER(19) NOT NULL, event_type VARCHAR2(100 CHAR) NOT NULL,
 actor_user_id NUMBER(19), service_name VARCHAR2(50 CHAR) NOT NULL,
 resource_type VARCHAR2(50 CHAR), resource_id VARCHAR2(100 CHAR), action VARCHAR2(50 CHAR) NOT NULL,
 outcome VARCHAR2(20 CHAR) NOT NULL, client_ip VARCHAR2(45 CHAR), correlation_id VARCHAR2(64 CHAR),
 details_json CLOB, occurred_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_audit_log PRIMARY KEY(audit_id), CONSTRAINT fk_audit_actor FOREIGN KEY(actor_user_id) REFERENCES users(user_id),
 CONSTRAINT ck_audit_outcome CHECK(outcome IN('success','failure','denied')),
 CONSTRAINT ck_audit_json CHECK(details_json IS JSON)
) LOB(details_json) STORE AS SECUREFILE (COMPRESS MEDIUM);
/
CREATE SEQUENCE seq_audit_log START WITH 1 INCREMENT BY 1 CACHE 5000 NOCYCLE;
/

CREATE TABLE monitoring_events (
 event_id NUMBER(19) NOT NULL, service_name VARCHAR2(50 CHAR) NOT NULL,
 severity VARCHAR2(20 CHAR) NOT NULL, event_name VARCHAR2(100 CHAR) NOT NULL,
 correlation_id VARCHAR2(64 CHAR), metrics_json CLOB, occurred_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_monitoring_events PRIMARY KEY(event_id),
 CONSTRAINT ck_monitor_severity CHECK(severity IN('debug','info','warning','error','critical')),
 CONSTRAINT ck_monitor_json CHECK(metrics_json IS JSON)
) LOB(metrics_json) STORE AS SECUREFILE (COMPRESS MEDIUM);
/
CREATE SEQUENCE seq_monitoring_events START WITH 1 INCREMENT BY 1 CACHE 5000 NOCYCLE;
/

CREATE TABLE file_policies (
 policy_id NUMBER(19) NOT NULL, policy_name VARCHAR2(100 CHAR) NOT NULL,
 max_file_size_bytes NUMBER(19) DEFAULT 52428800 NOT NULL, allowed_extensions VARCHAR2(1000 CHAR) NOT NULL,
 allowed_mime_types VARCHAR2(2000 CHAR) NOT NULL, is_active NUMBER(1) DEFAULT 1 NOT NULL,
 updated_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_file_policies PRIMARY KEY(policy_id), CONSTRAINT uq_file_policy_name UNIQUE(policy_name),
 CONSTRAINT ck_policy_size CHECK(max_file_size_bytes>0), CONSTRAINT ck_policy_active CHECK(is_active IN(0,1))
);
/
CREATE SEQUENCE seq_file_policies START WITH 1 INCREMENT BY 1 CACHE 20 NOCYCLE;
/

CREATE TABLE files (
 file_id NUMBER(19) NOT NULL, owner_user_id NUMBER(19) NOT NULL,
 original_name VARCHAR2(255 CHAR) NOT NULL, storage_object_key VARCHAR2(500 CHAR) NOT NULL,
 extension VARCHAR2(20 CHAR) NOT NULL, mime_type VARCHAR2(255 CHAR) NOT NULL,
 size_bytes NUMBER(19) NOT NULL, sha256_hash CHAR(64 CHAR) NOT NULL,
 status VARCHAR2(20 CHAR) DEFAULT 'pending' NOT NULL, scan_status VARCHAR2(20 CHAR) DEFAULT 'pending' NOT NULL,
 encryption_key_ref VARCHAR2(200 CHAR), created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 deleted_at TIMESTAMP(6) WITH TIME ZONE,
 CONSTRAINT pk_files PRIMARY KEY(file_id), CONSTRAINT uq_file_object_key UNIQUE(storage_object_key),
 CONSTRAINT fk_file_owner FOREIGN KEY(owner_user_id) REFERENCES users(user_id),
 CONSTRAINT ck_file_size CHECK(size_bytes>0),
 CONSTRAINT ck_file_sha CHECK(REGEXP_LIKE(sha256_hash,'^[0-9a-f]{64}$')),
 CONSTRAINT ck_file_ext CHECK(NOT REGEXP_LIKE(extension,'[/\\]') AND extension=LOWER(extension)),
 CONSTRAINT ck_file_key CHECK(NOT REGEXP_LIKE(storage_object_key,'(^|/)[.][.](/|$)|\\')),
 CONSTRAINT ck_file_status CHECK(status IN('pending','available','quarantined','deleted')),
 CONSTRAINT ck_file_scan CHECK(scan_status IN('pending','clean','infected','failed'))
);
/
CREATE SEQUENCE seq_files START WITH 1 INCREMENT BY 1 CACHE 1000 NOCYCLE;
/

CREATE TABLE file_shares (
 share_id NUMBER(19) NOT NULL, file_id NUMBER(19) NOT NULL, shared_by NUMBER(19) NOT NULL,
 target_user_id NUMBER(19), conversation_id NUMBER(19), permission_level VARCHAR2(20 CHAR) DEFAULT 'download' NOT NULL,
 expires_at TIMESTAMP(6) WITH TIME ZONE, revoked_at TIMESTAMP(6) WITH TIME ZONE,
 created_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_file_shares PRIMARY KEY(share_id),
 CONSTRAINT fk_fs_file FOREIGN KEY(file_id) REFERENCES files(file_id),
 CONSTRAINT fk_fs_sharer FOREIGN KEY(shared_by) REFERENCES users(user_id),
 CONSTRAINT fk_fs_target FOREIGN KEY(target_user_id) REFERENCES users(user_id),
 CONSTRAINT fk_fs_conv FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id),
 CONSTRAINT ck_fs_target CHECK((target_user_id IS NOT NULL AND conversation_id IS NULL) OR
                               (target_user_id IS NULL AND conversation_id IS NOT NULL)),
 CONSTRAINT ck_fs_perm CHECK(permission_level IN('view','download')),
 CONSTRAINT ck_fs_exp CHECK(expires_at IS NULL OR expires_at>created_at)
);
/
CREATE SEQUENCE seq_file_shares START WITH 1 INCREMENT BY 1 CACHE 1000 NOCYCLE;
/

CREATE TABLE file_download_log (
 download_id NUMBER(19) NOT NULL, file_id NUMBER(19) NOT NULL, user_id NUMBER(19) NOT NULL,
 share_id NUMBER(19), outcome VARCHAR2(20 CHAR) NOT NULL, client_ip VARCHAR2(45 CHAR),
 correlation_id VARCHAR2(64 CHAR), downloaded_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_file_download_log PRIMARY KEY(download_id),
 CONSTRAINT fk_fdl_file FOREIGN KEY(file_id) REFERENCES files(file_id),
 CONSTRAINT fk_fdl_user FOREIGN KEY(user_id) REFERENCES users(user_id),
 CONSTRAINT fk_fdl_share FOREIGN KEY(share_id) REFERENCES file_shares(share_id),
 CONSTRAINT ck_fdl_outcome CHECK(outcome IN('success','denied','failed'))
);
/
CREATE SEQUENCE seq_file_download_log START WITH 1 INCREMENT BY 1 CACHE 2000 NOCYCLE;
/

CREATE TABLE message_files (
 message_id NUMBER(19) NOT NULL, file_id NUMBER(19) NOT NULL,
 attached_at TIMESTAMP(6) WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
 CONSTRAINT pk_message_files PRIMARY KEY(message_id,file_id),
 CONSTRAINT fk_mf_message FOREIGN KEY(message_id) REFERENCES messages(message_id),
 CONSTRAINT fk_mf_file FOREIGN KEY(file_id) REFERENCES files(file_id),
 CONSTRAINT uq_mf_file UNIQUE(file_id)
);
/
