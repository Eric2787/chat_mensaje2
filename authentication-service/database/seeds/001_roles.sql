MERGE INTO app_roles d USING (SELECT 'USER' role_name,'Usuario de chat' description FROM dual) s ON(d.role_name=s.role_name) WHEN NOT MATCHED THEN INSERT(role_name,description) VALUES(s.role_name,s.description);
MERGE INTO app_roles d USING (SELECT 'ADMIN' role_name,'Administrador de aplicación' description FROM dual) s ON(d.role_name=s.role_name) WHEN NOT MATCHED THEN INSERT(role_name,description) VALUES(s.role_name,s.description);
COMMIT;
