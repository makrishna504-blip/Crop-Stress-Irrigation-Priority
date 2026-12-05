
USE crop_stress_db;



CREATE TABLE IF NOT EXISTS prediction_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    village VARCHAR(150),
    district VARCHAR(150),
    state VARCHAR(150),
    field_id VARCHAR(100),
    crop VARCHAR(100),
    growth_stage VARCHAR(100),
    season VARCHAR(50),
    soil_moisture FLOAT NULL,
    previous_crop VARCHAR(100),
    next_crop VARCHAR(100),
    irrigation_type VARCHAR(50),
    irrigation_source VARCHAR(50),
    irrigation_count INT NULL,
    water_coverage FLOAT NULL,
    farm_area FLOAT NULL,
    model_inputs LONGTEXT,
    weather_data LONGTEXT,
    crop_condition VARCHAR(50),
    confidence_percent FLOAT,
    risk_score FLOAT,
    risk_level VARCHAR(30),
    irrigation_priority VARCHAR(30),
    insurance_risk_score FLOAT,
    class_probabilities LONGTEXT,
    recommendation TEXT
);

select * from prediction_records;
truncate table prediction_records;