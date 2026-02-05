 /*
 * file: create_schema.sql
 * description: Create schemas for the database.
 * This script creates the necessary schemas.
 * It includes schemas for authentication, metadata, raw data, 
 * clean data, reference data, and analytics.
 * Date: 26-06-2025
*/

-- 1. 首先确保postgres角色存在并设置正确的密码
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'postgres') THEN
        CREATE ROLE postgres WITH LOGIN SUPERUSER CREATEDB CREATEROLE PASSWORD 'password123';
        RAISE NOTICE '✅ Created postgres user with superuser privileges';
    ELSE
        -- 更新现有postgres角色的密码和权限
        ALTER ROLE postgres WITH LOGIN SUPERUSER CREATEDB CREATEROLE PASSWORD 'password123';
        RAISE NOTICE '✅ Updated postgres user attributes and password';
    END IF;
END $$;

-- 2. 启用必要的扩展
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- 3. 创建所有必要的schemas
CREATE SCHEMA IF NOT EXISTS auth;
CREATE SCHEMA IF NOT EXISTS metadata;
CREATE SCHEMA IF NOT EXISTS raw_data;
CREATE SCHEMA IF NOT EXISTS clean_data;
CREATE SCHEMA IF NOT EXISTS reference;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS payments;
