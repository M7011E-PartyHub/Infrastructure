-- One Postgres instance, one database per service (own data store per service).
-- "keycloak" is created by POSTGRES_DB.
CREATE DATABASE userdb;
CREATE DATABASE contentdb;
CREATE DATABASE statsdb;
