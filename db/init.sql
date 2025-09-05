-- Database initialization script for AI Agent Reply service

CREATE DATABASE IF NOT EXISTS ai_agent_db;
USE ai_agent_db;

-- Brands table
CREATE TABLE IF NOT EXISTS brands (
    brand_id VARCHAR(50) PRIMARY KEY,
    brand_name VARCHAR(255) NOT NULL,
    budget_max DECIMAL(10,2),
    industry VARCHAR(100),
    preferred_creator_types JSON,
    collaboration_history JSON,
    brand_guidelines TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Creators table
CREATE TABLE IF NOT EXISTS creators (
    creator_id VARCHAR(50) PRIMARY KEY,
    creator_name VARCHAR(255) NOT NULL,
    profile_url VARCHAR(500),
    follower_count INT,
    engagement_rate DECIMAL(5,4),
    content_categories JSON,
    average_rates JSON,
    collaboration_history JSON,
    performance_metrics JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Campaigns table
CREATE TABLE IF NOT EXISTS campaigns (
    campaignkey VARCHAR(50) PRIMARY KEY,
    campaign_name VARCHAR(255) NOT NULL,
    brand_id VARCHAR(50),
    campaign_type VARCHAR(100),
    start_date DATE,
    end_date DATE,
    deliverables JSON,
    special_requirements TEXT,
    budget_allocated DECIMAL(10,2),
    status VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (brand_id) REFERENCES brands(brand_id)
);

-- Conversation history table
CREATE TABLE IF NOT EXISTS conversation_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id VARCHAR(50) NOT NULL,
    message_type VARCHAR(50),
    content TEXT,
    sender VARCHAR(50),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSON,
    INDEX idx_ticket_id (ticket_id),
    INDEX idx_timestamp (timestamp)
);

-- Agent interactions table for analytics
CREATE TABLE IF NOT EXISTS agent_interactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id VARCHAR(50),
    campaignkey VARCHAR(50) NOT NULL,
    creator_id VARCHAR(50) NOT NULL,
    input_data JSON,
    output_data JSON,
    processing_time DECIMAL(8,3),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_campaign (campaignkey),
    INDEX idx_creator (creator_id),
    INDEX idx_created_at (created_at)
);

-- Insert sample data
INSERT INTO brands (brand_id, brand_name, budget_max, industry, preferred_creator_types, brand_guidelines) VALUES
('brand_001', 'TechGadget Pro', 500.00, 'Technology', '["tech reviewers", "lifestyle"]', 'Professional, informative content focusing on product features'),
('brand_002', 'FashionForward', 800.00, 'Fashion', '["fashion", "lifestyle", "beauty"]', 'Trendy, aesthetic content with brand hashtags'),
('brand_003', 'HealthyLife', 300.00, 'Health & Wellness', '["fitness", "nutrition", "wellness"]', 'Authentic, educational content promoting healthy lifestyle');

INSERT INTO creators (creator_id, creator_name, profile_url, follower_count, engagement_rate, content_categories, average_rates) VALUES
('creator_001', 'TechReviewer123', 'https://tiktok.com/@techreviewer123', 150000, 0.0450, '["technology", "reviews"]', '{"tiktok_video": 350, "instagram_post": 200}'),
('creator_002', 'FashionistaDaily', 'https://instagram.com/fashionistadaily', 80000, 0.0380, '["fashion", "lifestyle"]', '{"instagram_post": 400, "instagram_story": 150}'),
('creator_003', 'FitnessGuru', 'https://tiktok.com/@fitnessguru', 200000, 0.0520, '["fitness", "wellness"]', '{"tiktok_video": 450, "youtube_short": 300}');

INSERT INTO campaigns (campaignkey, campaign_name, brand_id, campaign_type, start_date, end_date, deliverables, budget_allocated, status) VALUES
('camp_001', 'TechGadget Pro Q4 Launch', 'brand_001', 'Product Launch', '2024-01-15', '2024-02-15', '["1 TikTok video", "2 Instagram posts"]', 1500.00, 'active'),
('camp_002', 'FashionForward Spring Collection', 'brand_002', 'Brand Awareness', '2024-02-01', '2024-03-31', '["3 Instagram posts", "5 stories"]', 2400.00, 'active'),
('camp_003', 'HealthyLife New Year Campaign', 'brand_003', 'Seasonal Campaign', '2024-01-01', '2024-01-31', '["2 TikTok videos"]', 900.00, 'completed');
