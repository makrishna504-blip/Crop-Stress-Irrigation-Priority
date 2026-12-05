# Crop Stress and Irrigation Priority – FastAPI setup

This version keeps your existing HTML/CSS dashboard and trained Random Forest model and connects them through FastAPI.

## 1. Project files
- `index.html`, `style.css`, `script.js`: frontend
- `main.py`: FastAPI backend, weather lookup, prediction, MySQL save and history
- `crop_stress_model.pkl`: your existing trained model
- `final_crop_stress_dataset.csv`: used to create default values for model features not entered in the form
- `schema.sql`: MySQL database/table setup

## 2. Install Python packages
Open Command Prompt in this project folder:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

The model was saved with scikit-learn 1.9.1, so keep that version to avoid model compatibility warnings.

## 3. Configure MySQL
Start MySQL Server, then run `schema.sql` in MySQL Workbench or the MySQL command line.

Set environment variables in the same Command Prompt (replace the password):

```bat
set DB_HOST=localhost
set DB_PORT=3306
set DB_USER=root
set DB_PASSWORD=your_mysql_password
set DB_NAME=crop_stress_db
```

The API also tries to create the `prediction_records` table automatically. The database itself must already exist.

## 4. Start the application
From the project folder:

```bash
uvicorn main:app --reload
```

Open:

- Frontend: http://127.0.0.1:8000/
- API health: http://127.0.0.1:8000/health
- API documentation: http://127.0.0.1:8000/docs

Do not double-click `index.html`; open it through the FastAPI URL so the frontend and backend share the same origin.

## 5. How prediction works
1. Enter village, district, state, crop and season.
2. FastAPI finds the village using Open-Meteo geocoding.
3. FastAPI retrieves recent weather and forecast data.
4. The backend builds the 55 model features in the exact order saved with your model. Crop/season and weather values are updated; other fields use representative dataset medians because the current form does not collect them.
5. The Random Forest predicts one of the model's original classes: `Diseased`, `Healthy`, `Pests`, or `Stressed`.
6. Risk score is calculated as `100 - Healthy probability`. Irrigation priority uses stressed probability and soil moisture.
7. The result is returned to the frontend. If MySQL is available, it is saved and shown in History.

## Important model limitation
Your trained model was built with farm-management variables as well as weather variables. Your current form does not ask for every one of those variables. This implementation fills unavailable variables using dataset medians and updates crop, season and weather values. Therefore, it is a working integration approach, but predictions should be treated as preliminary decision support—not a verified insurance claim assessment. For stronger predictions, add the missing farm inputs or retrain the model using the fields your application actually collects.

The weather summary is based on the recent 7 days plus one forecast day. It is a recent-weather proxy for the model's seasonal weather features, not a complete crop-season history.

## 6. Test the API
Check `GET /health`, then use `POST /predict` in `/docs` with:

```json
{
  "village": "Medak",
  "district": "Medak",
  "state": "Telangana",
  "field_id": "FIELD-001",
  "crop": "Rice",
  "growth_stage": "Vegetative",
  "season": "Rabi",
  "soil_moisture": null
}
```

Weather lookup requires internet access. MySQL history requires MySQL Server to be running and the environment variables to be correct.


## Additional model inputs
The prediction API now passes Previous Crop (`CLast`), Next Crop (`CNext`), Irrigation Type (`IrriType`), Irrigation Source (`IrriSource`), Number of Irrigations (`IrriCount`), and Water Coverage (`WaterCov`) into the existing trained Random Forest model using the training feature names. The dropdown values are aligned with the categories in `final_crop_stress_dataset.csv`. Farm Area is collected and saved in MySQL, but is not a model feature because the training script excludes `CropCoveredArea`.
