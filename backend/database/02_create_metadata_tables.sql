
-- =====================================================
-- Project: Chat With Your Data
-- Phase 3: MySQL Database Integration
-- File: 02_create_metadata_tables.sql
-- Purpose: Create application metadata tables
-- =====================================================

USE chat_with_your_data;


-- =====================================================
-- 1. USERS TABLE
-- Stores registered user information
-- =====================================================

CREATE TABLE IF NOT EXISTS users (

    user_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    username VARCHAR(100) NOT NULL,

    email VARCHAR(255) NOT NULL UNIQUE,

    password_hash VARCHAR(255) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =====================================================
-- 2. DATASETS TABLE
-- Stores uploaded dataset information
-- =====================================================

CREATE TABLE IF NOT EXISTS datasets (

    dataset_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    user_id BIGINT NOT NULL,

    dataset_name VARCHAR(255) NOT NULL,

    original_filename VARCHAR(255) NOT NULL,

    table_name VARCHAR(64) NOT NULL UNIQUE,

    file_type VARCHAR(20) NOT NULL,

    total_rows BIGINT DEFAULT 0,

    total_columns INT DEFAULT 0,

    file_size_bytes BIGINT DEFAULT 0,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =====================================================
-- 3. DATASET_COLUMNS TABLE
-- Stores information about dataset columns
-- =====================================================

CREATE TABLE IF NOT EXISTS dataset_columns (

    column_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    dataset_id BIGINT NOT NULL,

    column_name VARCHAR(255) NOT NULL,

    data_type VARCHAR(100),

    column_position INT NOT NULL,

    missing_values BIGINT DEFAULT 0,

    unique_values BIGINT DEFAULT 0,

    FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id)
        ON DELETE CASCADE,

    UNIQUE (dataset_id, column_position),

    UNIQUE (dataset_id, column_name)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =====================================================
-- 4. CONVERSATIONS TABLE
-- Stores chatbot conversation information
-- =====================================================

CREATE TABLE IF NOT EXISTS conversations (

    conversation_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    user_id BIGINT NOT NULL,

    dataset_id BIGINT NOT NULL,

    conversation_title VARCHAR(255),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id)
        ON DELETE CASCADE

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =====================================================
-- 5. MESSAGES TABLE
-- Stores user questions and AI responses
-- =====================================================

CREATE TABLE IF NOT EXISTS messages (

    message_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    conversation_id BIGINT NOT NULL,

    role VARCHAR(20) NOT NULL,

    message_content LONGTEXT NOT NULL,

    generated_sql LONGTEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (conversation_id)
        REFERENCES conversations(conversation_id)
        ON DELETE CASCADE

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =====================================================
-- 6. USER_SESSIONS TABLE
-- Stores persistent authentication sessions
-- =====================================================

CREATE TABLE IF NOT EXISTS user_sessions (

    session_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    user_id BIGINT NOT NULL,

    token_hash CHAR(64) NOT NULL UNIQUE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    expires_at DATETIME NOT NULL,

    last_used_at DATETIME,

    revoked_at DATETIME NULL,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    INDEX idx_user_sessions_user_id (user_id),

    INDEX idx_user_sessions_expires_at (expires_at)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =====================================================
-- VERIFY TABLE CREATION
-- =====================================================

SHOW TABLES;
