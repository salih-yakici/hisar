CREATE DATABASE litellm;
CREATE DATABASE langfuse;
CREATE DATABASE keycloak;   -- LiteLLM ile aynı DB'yi paylaşamaz: ikisi de Prisma göçü yapar
CREATE DATABASE owui_demo;
\c hisar
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
