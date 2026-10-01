CREATE DATABASE litellm;
CREATE DATABASE langfuse;   -- LiteLLM ile aynı DB'yi paylaşamaz: ikisi de Prisma göçü yapar
CREATE DATABASE owui_demo;
\c llmplat
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
