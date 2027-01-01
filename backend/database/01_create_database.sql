
-- =====================================================
-- Project: Chat With Your Data
-- Purpose: Create the application database
-- =====================================================

CREATE DATABASE IF NOT EXISTS chat_with_your_data
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE chat_with_your_data;

-- Verify database creation
SELECT DATABASE() AS active_database;
