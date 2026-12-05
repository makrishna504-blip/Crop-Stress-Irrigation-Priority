
import json
import os
from pathlib import Path
from typing import Any

import joblib
import mysql.connector
import numpy as np
import pandas as pd
import requests

import time
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from datetime import datetime, timezone
from fastapi.middleware.cors import CORSMiddleware


BASE_DIR = Path(__file__).resolve().parent

env_path = BASE_DIR / "direct.env"
load_dotenv(dotenv_path=env_path, override=True)

print("DB HOST:", os.getenv("DB_HOST"))
print("DB USER:", os.getenv("DB_USER"))
print("DB PASSWORD LOADED:", bool(os.getenv("DB_PASSWORD")))
print("DB NAME:", os.getenv("DB_NAME"))


MODEL_PATH = BASE_DIR / "crop_stress_model.pkl"
DATASET_PATH = BASE_DIR / "final_crop_stress_dataset.csv"


# Load trained ML model and exact feature order.
model_data = joblib.load(MODEL_PATH)
model = model_data["model"]
FEATURES = model_data["features"]


app = FastAPI(
    title="Crop Stress and Irrigation Priority API",
    description="API for crop condition prediction and insurance risk monitoring",
    version="2.0"
)


# CORS configuration for deployed frontend and local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "https://crop-stress-irrigation-priority-1.onrender.com"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Create default model input using training dataset.
def make_default_model_input() -> pd.DataFrame:

    df = pd.read_csv(DATASET_PATH)
    df.columns = df.columns.str.strip()

    df["SDate"] = pd.to_datetime(
        df["SDate"], errors="coerce", dayfirst=True
    )

    df["HDate"] = pd.to_datetime(
        df["HDate"], errors="coerce", dayfirst=True
    )

    df["crop_duration_days"] = (
        df["HDate"] - df["SDate"]
    ).dt.days

    x = df.drop(
        columns=[
            "category", "FarmID", "SDate", "HDate", "State",
            "District", "Sub-District", "CropCoveredArea",
            "CHeight", "ExpYield", "longitude", "latitude",
            "season_weather_days"
        ],
        errors="ignore"
    )

    x = pd.get_dummies(x)
    x = x.reindex(columns=FEATURES, fill_value=0)
    x = x.apply(pd.to_numeric, errors="coerce")
    x = x.fillna(x.median()).fillna(0)

    return pd.DataFrame(
        [x.median()],
        columns=FEATURES
    )


DEFAULT_INPUT = make_default_model_input()


# MySQL database connection.
def db_connection():

    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        connection_timeout=10
    )

    return connection


# Create prediction history table if it does not exist.
def ensure_database_table():

    connection = db_connection()
    cursor = connection.cursor()

    cursor.execute("""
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
            visit_status VARCHAR(30) NOT NULL DEFAULT 'Pending',
            insurance_risk_score FLOAT,
            class_probabilities LONGTEXT,
            recommendation TEXT
        )
    """)

    new_columns = {
        "previous_crop": "VARCHAR(100) NULL",
        "next_crop": "VARCHAR(100) NULL",
        "irrigation_type": "VARCHAR(50) NULL",
        "irrigation_source": "VARCHAR(50) NULL",
        "irrigation_count": "INT NULL",
        "water_coverage": "FLOAT NULL",
        "farm_area": "FLOAT NULL",
        "visit_status": "VARCHAR(30) NOT NULL DEFAULT 'Pending'"
    }

    for column_name, column_type in new_columns.items():

        try:
            cursor.execute(
                f"ALTER TABLE prediction_records ADD COLUMN {column_name} {column_type}"
            )

        except mysql.connector.Error as error:

            if error.errno != 1060:
                raise

    connection.commit()
    cursor.close()
    connection.close()


# Application startup.
@app.on_event("startup")
def startup():

    try:
        ensure_database_table()
        print("MySQL connected; prediction_records table is ready.")

    except Exception as exc:

        print(
            "MySQL is not ready. Predictions will work, "
            "but history will not save:",
            exc
        )


# Backend root endpoint.
# Frontend is hosted separately on Render.
@app.get("/", include_in_schema=False)
def home():

    return {
        "message": "Crop Stress API is running successfully"
    }


# Health check endpoint.
@app.get("/health")
def health():

    return {
        "status": "healthy",
        "model_loaded": model is not None,
        "feature_count": len(FEATURES)
    }


# ======================================================
# WEATHER CACHE AND OPEN-METEO HANDLING
# ======================================================

WEATHER_CACHE = {}
GEOCODE_CACHE = {}

WEATHER_CACHE_TTL = 6 * 60 * 60
GEOCODE_CACHE_TTL = 30 * 24 * 60 * 60

WEATHER_TIMEOUT = 20

OPEN_METEO_HEADERS = {
    "User-Agent": "CropStressIrrigationPriority/2.0"
}


def get_weather_for_village(
    village: str,
    district: str = "",
    state: str = ""
) -> dict[str, Any]:

    cache_key = (
        village.strip().lower(),
        district.strip().lower(),
        state.strip().lower()
    )

    current_time = time.time()

    # --------------------------------------------------
    # 1. CHECK WEATHER CACHE
    # --------------------------------------------------

    cached_entry = WEATHER_CACHE.get(cache_key)

    if cached_entry:

        cached_time, cached_weather = cached_entry

        if current_time - cached_time < WEATHER_CACHE_TTL:

            print("Using cached weather:", village)

            result = cached_weather.copy()
            result["cache_status"] = "fresh_cache"

            return result

    # --------------------------------------------------
    # 2. CHECK LOCATION CACHE
    # --------------------------------------------------

    place = None

    cached_location = GEOCODE_CACHE.get(cache_key)

    if cached_location:

        location_time, location_data = cached_location

        if current_time - location_time < GEOCODE_CACHE_TTL:

            place = location_data

            print("Using cached coordinates:", village)

    try:

        # --------------------------------------------------
        # 3. GEOCODING
        # --------------------------------------------------

        if place is None:

            search_name = ", ".join(
                part for part in [
                    village,
                    district,
                    state,
                    "India"
                ] if part
            )

            geo_response = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={
                    "name": search_name,
                    "count": 10,
                    "language": "en",
                    "format": "json"
                },
                headers=OPEN_METEO_HEADERS,
                timeout=WEATHER_TIMEOUT
            )

            geo_response.raise_for_status()

            results = geo_response.json().get("results", [])

            if not results:

                geo_response = requests.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={
                        "name": village,
                        "count": 10,
                        "language": "en",
                        "format": "json"
                    },
                    headers=OPEN_METEO_HEADERS,
                    timeout=WEATHER_TIMEOUT
                )

                geo_response.raise_for_status()

                results = geo_response.json().get("results", [])

            indian_results = [
                item for item in results
                if item.get("country_code") == "IN"
            ]

            candidates = indian_results or results

            if state:

                state_matches = [
                    item for item in candidates
                    if state.lower() in str(
                        item.get("admin1", "")
                    ).lower()
                ]

                if state_matches:
                    candidates = state_matches

            if district:

                district_matches = [
                    item for item in candidates
                    if district.lower() in str(
                        item.get("admin2", "")
                    ).lower()
                ]

                if district_matches:
                    candidates = district_matches

            if not candidates:

                raise HTTPException(
                    status_code=404,
                    detail=(
                        "Village not found. "
                        "Check village, district and state."
                    )
                )

            place = candidates[0]

            GEOCODE_CACHE[cache_key] = (
                current_time,
                place
            )

        # --------------------------------------------------
        # 4. REQUEST WEATHER
        # --------------------------------------------------

        weather_response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "daily": [
                    "temperature_2m_mean",
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "relative_humidity_2m_mean",
                    "precipitation_sum",
                    "soil_moisture_0_to_7cm_mean",
                    "soil_moisture_7_to_28cm_mean",
                    "et0_fao_evapotranspiration"
                ],
                "past_days": 7,
                "forecast_days": 1,
                "timezone": "auto"
            },
            headers=OPEN_METEO_HEADERS,
            timeout=WEATHER_TIMEOUT
        )

        weather_response.raise_for_status()

        weather = weather_response.json()

        daily = weather.get("daily", {})

        def average(key):

            values = [
                float(value)
                for value in daily.get(key, [])
                if value is not None
            ]

            return float(np.mean(values)) if values else None

        def total(key):

            values = [
                float(value)
                for value in daily.get(key, [])
                if value is not None
            ]

            return float(np.sum(values)) if values else None

        result = {

            "location": {
                "name": place.get("name", village),
                "district": place.get("admin2", district),
                "state": place.get("admin1", state),
                "country": place.get("country", "India"),
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "timezone": weather.get("timezone")
            },

            "daily": daily,

            "summary": {

                "temperature_mean": average(
                    "temperature_2m_mean"
                ),

                "temperature_max": max(
                    [
                        value for value in daily.get(
                            "temperature_2m_max", []
                        )
                        if value is not None
                    ],
                    default=None
                ),

                "temperature_min": min(
                    [
                        value for value in daily.get(
                            "temperature_2m_min", []
                        )
                        if value is not None
                    ],
                    default=None
                ),

                "humidity_mean": average(
                    "relative_humidity_2m_mean"
                ),

                "rainfall_total": total(
                    "precipitation_sum"
                ),

                "soil_moisture_top": average(
                    "soil_moisture_0_to_7cm_mean"
                ),

                "soil_moisture_deep": average(
                    "soil_moisture_7_to_28cm_mean"
                ),

                "et0_total": total(
                    "et0_fao_evapotranspiration"
                )
            },

            "source": "Open-Meteo",

            "cache_status": "live",

            "period_note": (
                "Weather summary uses the recent 7 days "
                "plus the available forecast day. "
                "It is a recent-weather proxy, not "
                "a full-season observation."
            )
        }

        # --------------------------------------------------
        # 5. SAVE WEATHER IN CACHE
        # --------------------------------------------------

        WEATHER_CACHE[cache_key] = (
            time.time(),
            result
        )

        print("New weather fetched and cached:", village)

        return result

    except HTTPException:
        raise

    except requests.RequestException as exc:

        # --------------------------------------------------
        # 6. USE OLD WEATHER IF API FAILS
        # --------------------------------------------------

        if cached_entry:

            print(
                "Open-Meteo unavailable. "
                "Using previously cached weather:",
                village
            )

            old_weather = cached_entry[1].copy()

            old_weather["cache_status"] = "stale_cache"

            old_weather["cache_warning"] = (
                "Live weather service was unavailable. "
                "Previously fetched weather data is being used."
            )

            return old_weather

        status_code = getattr(
            getattr(exc, "response", None),
            "status_code",
            None
        )

        if status_code == 429:

            raise HTTPException(
                status_code=503,
                detail=(
                    "Weather service rate limit reached. "
                    "No previously cached weather is available "
                    "for this location. Please try again later."
                )
            )

        raise HTTPException(
            status_code=502,
            detail=(
                "Weather service is temporarily unavailable. "
                "Please try again later."
            )
        )

    except (ValueError, KeyError, TypeError) as exc:

        print("Weather processing error:", exc)

        if cached_entry:

            old_weather = cached_entry[1].copy()
            old_weather["cache_status"] = "stale_cache"

            return old_weather

        raise HTTPException(
            status_code=502,
            detail="Unable to process weather information."
        )


# WEATHER ENDPOINT
@app.get("/weather/{village}")
def weather_endpoint(
    village: str,
    district: str = "",
    state: str = ""
):

    return get_weather_for_village(
        village,
        district,
        state
    )


# Set one-hot encoded feature values.
def set_one_hot_value(
    row: pd.DataFrame,
    column_prefix: str,
    value: Any
) -> None:

    if value is None or str(value).strip() == "":
        return

    selected = str(value).strip()

    matching_features = [
        f for f in FEATURES
        if f.startswith(column_prefix + "_")
    ]

    if not matching_features:
        return

    for feature in matching_features:

        row.loc[0, feature] = (
            1 if feature == f"{column_prefix}_{selected}" else 0
        )


# Prepare model input.
def make_model_input(
    data: dict,
    weather: dict
) -> pd.DataFrame:

    row = DEFAULT_INPUT.copy()
    summary = weather["summary"]

    crop = str(data.get("crop", "")).strip()

    crop_aliases = {
        "rice": "Paddy",
        "paddy": "Paddy"
    }

    model_crop = crop_aliases.get(
        crop.lower(),
        crop
    )

    set_one_hot_value(row, "Crop", model_crop)

    set_one_hot_value(
        row,
        "Season",
        data.get("season")
    )

    previous_crop = data.get("previous_crop")
    next_crop = data.get("next_crop")
    irrigation_type = data.get("irrigation_type")
    irrigation_source = data.get("irrigation_source")

    set_one_hot_value(row, "CLast", previous_crop)
    set_one_hot_value(row, "CNext", next_crop)
    set_one_hot_value(row, "IrriType", irrigation_type)
    set_one_hot_value(row, "IrriSource", irrigation_source)

    numeric_inputs = {
        "IrriCount": data.get("irrigation_count"),
        "WaterCov": data.get("water_coverage")
    }

    for feature, value in numeric_inputs.items():

        if feature in FEATURES and value not in (None, ""):

            row.loc[0, feature] = float(value)

    weather_map = {

        "season_avg_temperature_c":
            summary.get("temperature_mean"),

        "season_max_temperature_c":
            summary.get("temperature_max"),

        "season_min_temperature_c":
            summary.get("temperature_min"),

        "season_avg_humidity_percent":
            summary.get("humidity_mean"),

        "season_total_rainfall_mm":
            summary.get("rainfall_total"),

        "season_avg_soil_moisture_0_7cm":
            summary.get("soil_moisture_top"),

        "season_avg_soil_moisture_7_28cm":
            summary.get("soil_moisture_deep"),

        "season_total_et0_mm":
            summary.get("et0_total")
    }

    for feature, value in weather_map.items():

        if feature in FEATURES and value is not None:

            row.loc[0, feature] = value

    entered_moisture = data.get("soil_moisture")

    if entered_moisture not in (None, ""):

        moisture_fraction = float(entered_moisture) / 100.0

        for feature in [
            "season_avg_soil_moisture_0_7cm",
            "season_avg_soil_moisture_7_28cm"
        ]:

            if feature in FEATURES:

                row.loc[0, feature] = moisture_fraction

    row = row.reindex(columns=FEATURES)
    row = row.apply(pd.to_numeric, errors="coerce")
    row = row.fillna(DEFAULT_INPUT).fillna(0)

    return row


# Calculate risk level.
def risk_level(score: float) -> str:

    if score <= 25:
        return "Low"

    if score <= 50:
        return "Moderate"

    if score <= 75:
        return "High"

    return "Critical"


# Save prediction to MySQL.
def save_prediction(
    data,
    weather,
    model_input,
    prediction,
    confidence,
    risk_score,
    level,
    priority,
    recommendation,
    probabilities
):

    connection = db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO prediction_records (
            village, district, state, field_id, crop, growth_stage,
            season, soil_moisture, previous_crop, next_crop,
            irrigation_type, irrigation_source, irrigation_count,
            water_coverage, farm_area, model_inputs, weather_data,
            crop_condition, confidence_percent, risk_score,
            risk_level, irrigation_priority, insurance_risk_score,
            class_probabilities, recommendation
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
    """, (

        data.get("village"),
        data.get("district"),
        data.get("state"),
        data.get("field_id"),
        data.get("crop"),
        data.get("growth_stage"),
        data.get("season"),
        data.get("soil_moisture"),
        data.get("previous_crop"),
        data.get("next_crop"),
        data.get("irrigation_type"),
        data.get("irrigation_source"),
        data.get("irrigation_count"),
        data.get("water_coverage"),
        data.get("farm_area"),

        json.dumps({
            "form_inputs": data,
            "model_features": model_input.iloc[0].to_dict()
        }, default=str),

        json.dumps(weather, default=str),

        str(prediction),
        confidence,
        risk_score,
        level,
        priority,
        risk_score,
        json.dumps(probabilities),
        recommendation
    ))

    connection.commit()

    record_id = cursor.lastrowid

    cursor.close()
    connection.close()

    return record_id


# Crop prediction endpoint.
@app.post("/predict")
def predict(data: dict):

    required = [
        "village",
        "crop",
        "season"
    ]

    missing = [
        key for key in required
        if not data.get(key)
    ]

    if missing:

        raise HTTPException(
            status_code=422,
            detail={
                "message": "Required fields are missing",
                "missing_fields": missing
            }
        )

    try:

        weather = get_weather_for_village(
            str(data["village"]),
            str(data.get("district", "")),
            str(data.get("state", ""))
        )

        model_input = make_model_input(
            data,
            weather
        )

        predicted = model.predict(model_input)[0]

        raw_probabilities = model.predict_proba(
            model_input
        )[0]

        probabilities = {

            str(label): round(
                float(probability) * 100,
                2
            )

            for label, probability in zip(
                model.classes_,
                raw_probabilities
            )
        }

        confidence = round(
            float(max(raw_probabilities)) * 100,
            2
        )

        healthy_probability = probabilities.get(
            "Healthy",
            0.0
        )

        risk_score = round(
            100.0 - healthy_probability,
            2
        )

        level = risk_level(risk_score)

        stress_probability = probabilities.get(
            "Stressed",
            0.0
        )

        moisture = data.get("soil_moisture")

        if moisture is not None:

            moisture_fraction = float(moisture) / 100.0

        else:

            moisture_fraction = weather[
                "summary"
            ].get("soil_moisture_top")

        if (
            stress_probability >= 50
            or (
                moisture_fraction is not None
                and moisture_fraction < 0.15
            )
        ):

            priority = "High"

            irrigation_recommendation = (
                "Give this field irrigation priority "
                "and arrange a field inspection."
            )

        elif (
            stress_probability >= 25
            or (
                moisture_fraction is not None
                and moisture_fraction < 0.25
            )
        ):

            priority = "Medium"

            irrigation_recommendation = (
                "Monitor soil moisture and plan irrigation "
                "if the soil continues to dry."
            )

        else:

            priority = "Low"

            irrigation_recommendation = (
                "No immediate irrigation priority; "
                "continue regular monitoring."
            )

        recommendation = {

            "Low": "Continue regular crop monitoring.",

            "Moderate": (
                "Monitor the field and review weather "
                "and soil conditions."
            ),

            "High": (
                "Prioritize field inspection and assess "
                "possible crop damage."
            ),

            "Critical": (
                "Urgent field inspection is recommended "
                "for insurance risk assessment."
            )

        }[level] + " " + irrigation_recommendation

        record_id = None
        database_saved = False

        database_message = (
            "MySQL is not configured or unavailable; "
            "prediction was not saved."
        )

        try:

            record_id = save_prediction(
                data,
                weather,
                model_input,
                predicted,
                confidence,
                risk_score,
                level,
                priority,
                recommendation,
                probabilities
            )

            database_saved = True
            database_message = "Prediction saved to MySQL."

        except Exception as db_error:

            database_message = (
                f"Prediction completed, but MySQL save failed: {db_error}"
            )

        return {

            "record_id": record_id,

            "predicted_crop_condition": str(predicted),

            "confidence_percent": confidence,

            "class_probabilities": probabilities,

            "risk_score": risk_score,

            "risk_level": level,

            "irrigation_priority": priority,

            "insurance_risk_score": risk_score,

            "model_features_used": {

                name: (
                    model_input.iloc[0][name].item()
                    if hasattr(
                        model_input.iloc[0][name],
                        "item"
                    )
                    else model_input.iloc[0][name]
                )

                for name in ["IrriCount", "WaterCov"]

                if name in model_input.columns

            } | {

                "previous_crop": data.get("previous_crop"),

                "next_crop": data.get("next_crop"),

                "irrigation_type": data.get("irrigation_type"),

                "irrigation_source": data.get("irrigation_source"),

                "farm_area_saved_only": data.get("farm_area")
            },

            "recommendation": recommendation,

            "weather": weather,

            "database_saved": database_saved,

            "database_message": database_message
        }

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Prediction failed: {exc}"
        )


# Prediction history endpoint.
@app.get("/api/history")
def get_history():

    try:

        connection = db_connection()

        cursor = connection.cursor(
            dictionary=True
        )

        cursor.execute("""
            SELECT
                id,
                created_at,
                village,
                district,
                state,
                field_id,
                crop,
                growth_stage,
                season,
                crop_condition,
                confidence_percent,
                risk_score,
                risk_level,
                irrigation_priority,
                visit_status,
                insurance_risk_score,
                recommendation
            FROM prediction_records
            ORDER BY created_at DESC
            LIMIT 200
        """)

        records = cursor.fetchall()

        cursor.close()
        connection.close()

        for record in records:

            if record.get("created_at"):

                record["created_at"] = (
                    record["created_at"].isoformat()
                )

        return {
            "records": records
        }

    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail=f"MySQL history is unavailable: {exc}"
        )


# Insurance Officer visit-status endpoint.
@app.patch("/api/history/{record_id}/visit-status")
def update_visit_status(
    record_id: int,
    data: dict
):

    status = data.get("visit_status")

    allowed_statuses = [
        "Pending",
        "Scheduled",
        "Visited"
    ]

    if status not in allowed_statuses:

        raise HTTPException(
            status_code=400,
            detail="Invalid visit status."
        )

    try:

        connection = db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE prediction_records
            SET visit_status = %s
            WHERE id = %s
        """, (status, record_id))

        if cursor.rowcount == 0:

            cursor.execute(
                "SELECT id FROM prediction_records WHERE id = %s",
                (record_id,)
            )

            if not cursor.fetchone():

                raise HTTPException(
                    status_code=404,
                    detail="Prediction record not found."
                )

        connection.commit()

        cursor.close()
        connection.close()

        return {

            "message": "Visit status updated successfully.",

            "record_id": record_id,

            "visit_status": status
        }

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc)
        )
