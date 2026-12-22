-- Se ejecuta una sola vez, al crear el volumen de datos, como superusuario.
\set ON_ERROR_STOP on
\getenv owner_password DB_OWNER_PASSWORD
\getenv app_password DB_APP_PASSWORD
\getenv backup_password DB_BACKUP_PASSWORD

CREATE ROLE inventario_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE inventario_app LOGIN PASSWORD :'app_password' CONNECTION LIMIT 50;
CREATE ROLE inventario_backup LOGIN PASSWORD :'backup_password' CONNECTION LIMIT 3;

ALTER ROLE inventario_app SET statement_timeout = '10s';
ALTER ROLE inventario_app SET lock_timeout = '5s';
ALTER ROLE inventario_app SET idle_in_transaction_session_timeout = '15s';
GRANT pg_read_all_data TO inventario_backup;

ALTER DATABASE :"DBNAME" OWNER TO inventario_owner;
REVOKE ALL ON DATABASE :"DBNAME" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"DBNAME" TO inventario_app, inventario_backup;
