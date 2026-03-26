-- NOVA GTM Agent System — Snowflake Schema Setup
-- Run this once to create all tables

CREATE DATABASE IF NOT EXISTS NOVA_DB;
USE DATABASE NOVA_DB;

-- Agent run audit log
CREATE TABLE IF NOT EXISTS nova_agent_runs (
    id NUMBER AUTOINCREMENT,
    agent_name VARCHAR(100),
    version VARCHAR(50),
    status VARCHAR(20),
    metrics VARIANT,
    duration_seconds FLOAT,
    run_at TIMESTAMP_TZ,
    PRIMARY KEY (id)
);

-- Content tracking
CREATE TABLE IF NOT EXISTS nova_content (
    content_id VARCHAR(200) PRIMARY KEY,
    content_text TEXT,
    platform VARCHAR(50),
    persona VARCHAR(50),
    content_type VARCHAR(50),
    created_by VARCHAR(100),
    status VARCHAR(50) DEFAULT 'draft',
    impressions NUMBER DEFAULT 0,
    clicks NUMBER DEFAULT 0,
    saves NUMBER DEFAULT 0,
    shares NUMBER DEFAULT 0,
    comments NUMBER DEFAULT 0,
    ctr FLOAT DEFAULT 0,
    save_rate FLOAT DEFAULT 0,
    share_rate FLOAT DEFAULT 0,
    created_at TIMESTAMP_TZ,
    updated_at TIMESTAMP_TZ,
    approved_at TIMESTAMP_TZ,
    approved_by VARCHAR(100)
);

-- Movement entries (#WhyNursingMoment)
CREATE TABLE IF NOT EXISTS nova_movement_entries (
    entry_id VARCHAR(200) PRIMARY KEY,
    nurse_id VARCHAR(200),
    platform VARCHAR(50),
    content_url TEXT,
    content_text TEXT,
    detected_by VARCHAR(100),
    is_organic BOOLEAN DEFAULT TRUE,
    share_count NUMBER DEFAULT 0,
    engagement_score FLOAT DEFAULT 0,
    scholarship_score FLOAT,
    detected_at TIMESTAMP_TZ
);

-- Nurse profiles (unified from HubSpot + social + product)
CREATE TABLE IF NOT EXISTS nova_nurse_profiles (
    nurse_id VARCHAR(200) PRIMARY KEY,
    hubspot_contact_id VARCHAR(100),
    email VARCHAR(200),
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    persona VARCHAR(50),
    platform_handles VARIANT,  -- {"tiktok": "@handle", "ig": "@handle"}
    propensity_score FLOAT DEFAULT 0,
    lookalike_seed BOOLEAN DEFAULT FALSE,
    movement_member BOOLEAN DEFAULT FALSE,
    total_entries NUMBER DEFAULT 0,
    total_engagement NUMBER DEFAULT 0,
    lifecycle_stage VARCHAR(50),
    created_at TIMESTAMP_TZ,
    updated_at TIMESTAMP_TZ
);

-- Ad performance tracking
CREATE TABLE IF NOT EXISTS nova_ad_performance (
    id NUMBER AUTOINCREMENT,
    ad_id VARCHAR(200),
    platform VARCHAR(50),
    creative_id VARCHAR(200),
    audience_pool VARCHAR(100),
    spend FLOAT,
    impressions NUMBER,
    clicks NUMBER,
    conversions NUMBER,
    cpl FLOAT,
    ctr FLOAT,
    roas FLOAT,
    recorded_at TIMESTAMP_TZ,
    PRIMARY KEY (id)
);

-- Scholarship tracking
CREATE TABLE IF NOT EXISTS nova_scholarship (
    id NUMBER AUTOINCREMENT,
    month VARCHAR(7),  -- YYYY-MM
    entry_id VARCHAR(200),
    nurse_id VARCHAR(200),
    score FLOAT,
    is_finalist BOOLEAN DEFAULT FALSE,
    is_winner BOOLEAN DEFAULT FALSE,
    prize_amount FLOAT,
    jumio_verified BOOLEAN DEFAULT FALSE,
    docusign_completed BOOLEAN DEFAULT FALSE,
    stripe_paid BOOLEAN DEFAULT FALSE,
    lifetime_activated BOOLEAN DEFAULT FALSE,
    concierge_activated BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP_TZ,
    PRIMARY KEY (id)
);

-- Brain learning log (versioned for W&B tracking)
CREATE TABLE IF NOT EXISTS nova_brain_learnings (
    id NUMBER AUTOINCREMENT,
    learning_type VARCHAR(100),
    content TEXT,
    source_agent VARCHAR(100),
    metadata VARIANT,
    version_hash VARCHAR(64),
    created_at TIMESTAMP_TZ,
    PRIMARY KEY (id)
);

-- Create warehouse and role
CREATE WAREHOUSE IF NOT EXISTS NOVA_WH
    WITH WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE;

CREATE ROLE IF NOT EXISTS NOVA_AGENT_ROLE;
GRANT USAGE ON DATABASE NOVA_DB TO ROLE NOVA_AGENT_ROLE;
GRANT USAGE ON SCHEMA NOVA_DB.PUBLIC TO ROLE NOVA_AGENT_ROLE;
GRANT ALL ON ALL TABLES IN SCHEMA NOVA_DB.PUBLIC TO ROLE NOVA_AGENT_ROLE;
GRANT USAGE ON WAREHOUSE NOVA_WH TO ROLE NOVA_AGENT_ROLE;
