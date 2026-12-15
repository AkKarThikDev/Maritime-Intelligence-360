-- ============================================================
-- MARITIME INTELLIGENCE DATABASE
-- DATABASE CREATION
-- ============================================================

CREATE DATABASE IF NOT EXISTS maritime_intelligence
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE maritime_intelligence;

SELECT
    DATABASE() AS current_database;