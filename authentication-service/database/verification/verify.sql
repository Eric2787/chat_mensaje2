SELECT table_name FROM user_tables ORDER BY table_name;
SELECT constraint_name,constraint_type,table_name FROM user_constraints ORDER BY table_name,constraint_name;
SELECT index_name,table_name FROM user_indexes ORDER BY table_name,index_name;
SELECT grantee,privilege,table_name FROM user_tab_privs WHERE grantee='ROLE_AUTH_SERVICE' ORDER BY table_name,privilege;
