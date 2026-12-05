// Render backend API
const API_URL = "https://crop-stress-irrigation-priority.onrender.com";

// ======================================================
// SMARTFARM PRO - COMPLETE FRONTEND SCRIPT
// ======================================================


// -------------------- PAGE NAVIGATION --------------------

function showPage(pageName) {
    document.querySelectorAll(".page").forEach(page => {
        page.classList.remove("active");
    });

    const selectedPage =
        document.getElementById(pageName) ||
        document.getElementById(pageName + "-page");

    if (selectedPage) {
        selectedPage.classList.add("active");
    }

    document.querySelectorAll(".nav-link").forEach(link => {
        link.classList.remove("active");
    });

    const activeLink = document.querySelector(
        `[data-page="${pageName}"]`
    );

    if (activeLink) {
        activeLink.classList.add("active");
    }

    if (
        pageName.toLowerCase().includes("history") ||
        pageName.toLowerCase().includes("record")
    ) {
        loadHistory();
    }

    if (pageName.toLowerCase().includes("dashboard")) {
        loadHistory();
    }

    const pageTitles = {
        dashboard: "Dashboard",
        prediction: "Crop Prediction",
        history: "Prediction History",
        analysis: "Analysis",
        officer: "Insurance Officer",
        weather: "Weather"
    };

    const pageDescriptions = {
        dashboard: "Monitor crop conditions and irrigation priorities",
        prediction: "Analyze crop stress and field conditions",
        history: "Review previous crop assessments",
        analysis: "Visualize crop stress and irrigation statistics",
        officer: "Provide agricultural guidance to farmers",
        weather: "Monitor weather conditions affecting crops"
    };

    setText("page-title", pageTitles[pageName] || "Crop Monitor");
    setText("page-description", pageDescriptions[pageName] || "");
}


// Navigation links
document.querySelectorAll(".nav-link").forEach(link => {
    link.addEventListener("click", function (event) {
        event.preventDefault();

        const pageName =
            this.dataset.page ||
            this.getAttribute("data-target") ||
            this.getAttribute("href");

        if (pageName) {
            showPage(pageName.replace("#", ""));
        }
    });
});


// -------------------- DATE AND TIME --------------------

function updateDateTime() {
    const dateElement = document.getElementById("currentDate");
    const timeElement = document.getElementById("currentTime");

    const now = new Date();

    if (dateElement) {
        dateElement.textContent = now.toLocaleDateString(
            "en-IN",
            {
                day: "2-digit",
                month: "short",
                year: "numeric"
            }
        );
    }

    if (timeElement) {
        timeElement.textContent = now.toLocaleTimeString(
            "en-IN",
            {
                hour: "2-digit",
                minute: "2-digit"
            }
        );
    }
}

updateDateTime();


// -------------------- GENERAL HELPERS --------------------

function getElementValue(id) {
    const element = document.getElementById(id);

    if (!element) {
        return "";
    }

    if (element.value === undefined) {
        console.warn("Element is not an input field:", id);
        return "";
    }

    return String(element.value).trim();
}


function setText(id, value) {
    const element = document.getElementById(id);

    if (element) {
        element.textContent = value;
    }
}


function showMessage(message, type = "info") {
    let messageBox = document.getElementById("messageBox");

    if (!messageBox) {
        messageBox = document.createElement("div");
        messageBox.id = "messageBox";

        messageBox.style.position = "fixed";
        messageBox.style.top = "20px";
        messageBox.style.right = "20px";
        messageBox.style.padding = "15px 20px";
        messageBox.style.borderRadius = "10px";
        messageBox.style.zIndex = "9999";
        messageBox.style.maxWidth = "350px";
        messageBox.style.fontSize = "14px";
        messageBox.style.boxShadow = "0 4px 15px rgba(0,0,0,0.15)";

        document.body.appendChild(messageBox);
    }

    messageBox.textContent = message;

    if (type === "success") {
        messageBox.style.background = "#dcfce7";
        messageBox.style.color = "#166534";
    } else if (type === "error") {
        messageBox.style.background = "#fee2e2";
        messageBox.style.color = "#991b1b";
    } else {
        messageBox.style.background = "#dbeafe";
        messageBox.style.color = "#1e40af";
    }

    messageBox.style.display = "block";

    setTimeout(function () {
        messageBox.style.display = "none";
    }, 5000);
}


// -------------------- API CONNECTION TEST --------------------

async function checkAPIConnection() {
    const statusElement = document.getElementById("apiStatus");

    if (statusElement) {
        statusElement.textContent = "Checking connection...";
    }

    try {
        const response = await fetch(API_URL + "/");

        if (response.ok) {
            if (statusElement) {
                statusElement.textContent = "Backend Connected";
                statusElement.style.color = "green";
            }
        } else {
            if (statusElement) {
                statusElement.textContent = "Backend Responded";
            }
        }

    } catch (error) {
        console.error("API connection error:", error);

        if (statusElement) {
            statusElement.textContent = "Backend Unavailable";
            statusElement.style.color = "red";
        }
    }
}


// -------------------- CROP PREDICTION --------------------

// Build prediction input from frontend form
function collectPredictionData() {

    const inputData = {
        village: getElementValue("village"),
        district: getElementValue("district"),
        state: getElementValue("state"),
        field_id: getElementValue("field-id"),
        crop: getElementValue("crop"),
        growth_stage: getElementValue("growth-stage"),
        season: getElementValue("season"),
        soil_moisture: getElementValue("soil-moisture") === ""
            ? null
            : Number(getElementValue("soil-moisture")),
        previous_crop: getElementValue("previous-crop"),
        next_crop: getElementValue("next-crop"),
        irrigation_type: getElementValue("irrigation-type"),
        irrigation_source: getElementValue("irrigation-source"),
        irrigation_count: getElementValue("irrigation-count") === ""
            ? null : Number(getElementValue("irrigation-count")),
        water_coverage: getElementValue("water-coverage") === ""
            ? null : Number(getElementValue("water-coverage")),
        farm_area: getElementValue("farm-area") === ""
            ? null : Number(getElementValue("farm-area"))
    };

    return inputData;
}


// Show loading state
function showPredictionLoading(isLoading) {
    const button = document.getElementById("predict-button");

    if (button) {
        button.disabled = isLoading;
        button.textContent = isLoading
            ? "Analyzing Crop..."
            : "Predict Crop Condition";
    }

    const loadingElement = document.getElementById("loading");

    if (loadingElement) {
        loadingElement.style.display = isLoading
            ? "block"
            : "none";
    }
}


// Send prediction request
async function predictCrop(event) {

    if (event) {
        event.preventDefault();
    }

    const inputData = collectPredictionData();

    if (!inputData.crop) {
        showMessage("Please select a crop.", "error");
        return;
    }

    if (!inputData.season) {
        showMessage("Please select a season.", "error");
        return;
    }

    showPredictionLoading(true);

    try {

        const response = await fetch(API_URL + "/predict", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(inputData)
        });

        let result;

        try {
            result = await response.json();
        } catch {
            result = {};
        }

        if (!response.ok) {

            const errorMessage =
                result.detail ||
                result.error ||
                "Prediction request failed.";

            throw new Error(
                typeof errorMessage === "string"
                    ? errorMessage
                    : JSON.stringify(errorMessage)
            );
        }

        displayPrediction(result);

        showMessage(
            "Crop prediction completed successfully!",
            "success"
        );

        // Refresh prediction history after successful prediction
        await loadHistory();
        await loadDashboardStats();

    
} catch (error) {

    console.error("Prediction error:", error);

    let message = error.message || "Unknown error.";

    if (
        message.toLowerCase().includes("rate limit") ||
        message.includes("503")
    ) {
        message =
            "Weather service is temporarily busy. " +
            "Please wait a few minutes and try again. " +
            "Your prediction has not been completed.";
    }

    else if (
        message.toLowerCase().includes("weather service")
    ) {
        message =
            "Weather information is temporarily unavailable. " +
            "Please try again later.";
    }

    showMessage(
        "Prediction failed: " + message,
        "error"
    );

} finally {
    showPredictionLoading(false);
}
}


// -------------------- DISPLAY PREDICTION --------------------

function displayPrediction(result) {

    // Crop Condition and Risk Score are intentionally
    // not displayed in the prediction result section.

    const riskLevel =
        result.risk_level ??
        "--";

    const irrigationPriority =
        result.irrigation_priority ??
        "--";

    const insuranceRisk =
        result.insurance_risk_score ??
        "--";

    const recommendation =
        result.recommendation ||
        result.irrigation_recommendation ||
        "No recommendation provided by the backend.";

    // Display only the required prediction results.
    setText("result-risk", riskLevel);
    setText("result-priority", irrigationPriority);
    setText("insurance-risk-score", insuranceRisk);
    setText("result-recommendation", recommendation);

    // Update probabilities
    displayClassProbabilities(
        result.class_probabilities ||
        result.probabilities ||
        {}
    );


    // Update weather values on Prediction page and Weather page
    if (result.weather && result.weather.summary) {
        const w = result.weather.summary;

        const temperature =
            w.temperature_mean == null
                ? "-- °C"
                : Number(w.temperature_mean).toFixed(1) + " °C";

        const humidity =
            w.humidity_mean == null
                ? "-- %"
                : Number(w.humidity_mean).toFixed(1) + " %";

        const rainfall =
            w.rainfall_total == null
                ? "-- mm"
                : Number(w.rainfall_total).toFixed(1) + " mm";

        // Existing Prediction page
        setText("temperature", temperature);
        setText("humidity", humidity);
        setText("rainfall", rainfall);

        // New Weather page
        setText("weather-page-temperature", temperature);
        setText("weather-page-humidity", humidity);
        setText("weather-page-rainfall", rainfall);

        const location = result.weather.location || {};

const cacheStatus = result.weather.cache_status;

let weatherMessage = "Weather loaded for " +
    (location.name || "selected village");

if (cacheStatus === "fresh_cache") {
    weatherMessage += " using cached weather data.";
}
else if (cacheStatus === "stale_cache") {
    weatherMessage += " using previously saved weather data.";
}
else {
    weatherMessage += " using live Open-Meteo data.";
}

const weatherSource = result.weather?.source || "Estimated";

setText("weather-status", "Weather Source: " + weatherSource);


setText("weather-status", weatherMessage);
    }




    // Display result section
    const resultSection = document.getElementById("result-section");

    if (resultSection) {
        resultSection.classList.remove("hidden");
        resultSection.style.display = "block";
    }

    // Scroll to result
    if (resultSection) {
        resultSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }
}


// -------------------- CLASS PROBABILITIES --------------------

function displayClassProbabilities(probabilities) {

    const container =
        document.getElementById("classProbabilities");

    if (!container) {
        return;
    }

    container.innerHTML = "";

    const classes = Object.keys(probabilities);

    if (classes.length === 0) {
        container.textContent =
            "Class probability data is not available.";
        return;
    }

    classes.forEach(className => {

        const probability = Number(
            probabilities[className]
        );

        const safeProbability =
            Number.isFinite(probability)
                ? probability
                : 0;

        const row = document.createElement("div");
        row.className = "probability-row";

        const label = document.createElement("span");
        label.textContent = className;

        const value = document.createElement("span");
        value.textContent = safeProbability + "%";

        const progress = document.createElement("div");
        progress.className = "probability-bar";

        const progressFill = document.createElement("div");
        progressFill.className = "probability-fill";

        progressFill.style.width =
            Math.max(0, Math.min(100, safeProbability)) + "%";

        progress.appendChild(progressFill);

        row.appendChild(label);
        row.appendChild(value);
        row.appendChild(progress);

        container.appendChild(row);
    });
}


// -------------------- PREDICTION HISTORY --------------------

async function loadHistory() {

    const historyContainer =
        document.getElementById("history-table");

    if (!historyContainer) {
        return;
    }

    historyContainer.innerHTML = `
        <tr>
            <td colspan="6">Loading prediction history...</td>
        </tr>
    `;

    try {

        const response = await fetch(
            API_URL + "/api/history"
        );

        if (!response.ok) {
            throw new Error(
                "History endpoint is not available."
            );
        }

        const data = await response.json();

        let records = data;

        if (data.records) {
            records = data.records;
        }

        if (data.history) {
            records = data.history;
        }

        if (!Array.isArray(records)) {
            records = [];
        }

        displayHistory(records);
        renderCropAnalysis(records);

    } catch (error) {

        console.warn("History loading error:", error);

        historyContainer.innerHTML = `
            <tr>
                <td colspan="6">
                    History is unavailable.
                    The backend may not have an /api/history endpoint yet.
                </td>
            </tr>
        `;
    }
}


// Display history records
function displayHistory(records) {
    const historyContainer = document.getElementById("history-table");
    if (!historyContainer) return;

    historyContainer.innerHTML = "";

    if (!records || records.length === 0) {
        historyContainer.innerHTML = '<tr><td colspan="6">No prediction records found.</td></tr>';
    } else {
        records.forEach(record => {
            const row = document.createElement("tr");
            const date = record.created_at
                ? new Date(record.created_at).toLocaleString("en-IN")
                : "--";

            const cells = [
                date,
                record.village || "--",
                record.crop || "--",
                record.crop_condition || "--",
                (record.risk_level || "--") +
                    (record.risk_score != null
                        ? " (" + record.risk_score + "%)"
                        : ""),
                record.irrigation_priority || "--"
            ];

            cells.forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = String(value);
                row.appendChild(cell);
            });

            historyContainer.appendChild(row);
        });
    }

    const dashboardBody = document.getElementById("dashboard-history");

    if (dashboardBody) {
        dashboardBody.innerHTML = "";

        if (!records || records.length === 0) {
            dashboardBody.innerHTML = '<tr><td colspan="5">No predictions recorded yet.</td></tr>';
        } else {
            records.slice(0, 5).forEach(record => {
                const row = document.createElement("tr");

                [
                    record.village || "--",
                    record.crop || "--",
                    record.crop_condition || "--",
                    record.risk_level || "--",
                    record.irrigation_priority || "--"
                ].forEach(value => {
                    const cell = document.createElement("td");
                    cell.textContent = String(value);
                    row.appendChild(cell);
                });

                dashboardBody.appendChild(row);
            });
        }
    }
}


// Prevent HTML injection in history data
function escapeHTML(value) {

    const element = document.createElement("div");

    element.textContent = String(value);

    return element.innerHTML;
}


// -------------------- DASHBOARD STATISTICS --------------------

async function loadDashboardStats() {
    try {
        const response = await fetch(API_URL + "/api/history");

        if (!response.ok) return;

        const data = await response.json();
        const records = data.records || [];

        const highRisk = records.filter(r =>
            ["high", "critical"].includes(
                String(r.risk_level || "").toLowerCase()
            )
        ).length;

        const irrigation = records.filter(r =>
            ["high", "medium"].includes(
                String(r.irrigation_priority || "").toLowerCase()
            )
        ).length;

        setText("total-predictions", records.length);
        setText("high-risk-count", highRisk);
        setText("irrigation-count-total", irrigation);

    } catch (error) {
        console.warn("Dashboard statistics unavailable:", error);
    }
}


// -------------------- CLEAR FORM --------------------

function clearPredictionForm() {

    const form =
        document.getElementById("prediction-form") ||
        null;

    if (form) {
        form.reset();
    }

    const resultSection =
        document.getElementById("result-section");

    if (resultSection) {
        resultSection.style.display = "none";
        resultSection.classList.add("hidden");
    }

    showMessage("Prediction form cleared.", "info");
}


// -------------------- BUTTON CONNECTIONS --------------------

document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById("prediction-form");

    if (form) {
        form.addEventListener("submit", predictCrop);
    }

    checkAPIConnection();
    loadHistory();
    loadDashboardStats();
    updateDateTime();

    console.log("Crop Stress frontend loaded.");
});


// -------------------- GLOBAL FUNCTIONS --------------------

window.showPage = showPage;
window.predictCrop = predictCrop;
window.loadHistory = loadHistory;
window.loadDashboardStats = loadDashboardStats;
window.clearPredictionForm = clearPredictionForm;
window.checkAPIConnection = checkAPIConnection;


// -------------------- CROP ANALYSIS --------------------

function renderCropAnalysis(records) {

    const totalElement = document.getElementById("analysis-total");
    const highElement = document.getElementById("analysis-high");
    const irrigationElement = document.getElementById("analysis-irrigation");
    const cropTable = document.getElementById("crop-analysis-table");

    if (!totalElement || !highElement || !irrigationElement || !cropTable) {
        return;
    }

    const cropStats = {};
    let highRiskCount = 0;
    let irrigationCount = 0;

    records.forEach(record => {

        const cropName = record.crop || "Unknown Crop";

        const risk = String(record.risk_level || "")
            .toLowerCase();

        const priority = String(
            record.irrigation_priority || record.priority || ""
        ).toLowerCase();

        if (!cropStats[cropName]) {
            cropStats[cropName] = {
                total: 0,
                highRisk: 0,
                maxRiskScore: 0
            };
        }

        cropStats[cropName].total++;

        const riskScore = Number(record.risk_score) || 0;

        cropStats[cropName].maxRiskScore = Math.max(
            cropStats[cropName].maxRiskScore,
            riskScore
        );

        if (risk === "high" || risk === "critical") {
            cropStats[cropName].highRisk++;
            highRiskCount++;
        }

        if (
            priority === "high" ||
            priority === "urgent" ||
            priority === "immediate" ||
            priority === "medium"
        ) {
            irrigationCount++;
        }
    });

    // Overall statistics
    totalElement.textContent = records.length;
    highElement.textContent = highRiskCount;
    irrigationElement.textContent = irrigationCount;

    // Location-wise inspection priority
    cropTable.innerHTML = "";

    if (records.length === 0) {
        cropTable.innerHTML = `
            <tr>
                <td colspan="5" class="empty-message">
                    No prediction records available.
                </td>
            </tr>
        `;

        drawRiskChart(records);
        return;
    }

    const sortedRecords = [...records].sort((a, b) => {

        const riskA = parseFloat(
            String(a.risk_score ?? 0).replace("%", "")
        ) || 0;

        const riskB = parseFloat(
            String(b.risk_score ?? 0).replace("%", "")
        ) || 0;

        return riskB - riskA;
    });

    sortedRecords.forEach((record, index) => {

        const village = record.village || "Unknown";
        const crop = record.crop || "Unknown";

        const riskScore = parseFloat(
            String(record.risk_score ?? 0).replace("%", "")
        ) || 0;

        const row = document.createElement("tr");

        const visitStatus = record.visit_status || "Pending";

        row.innerHTML = `
            <td>${index + 1}</td>
            <td>${escapeHTML(village)}</td>
            <td>${escapeHTML(crop)}</td>
            <td>${riskScore}%</td>
            <td>
                <select class="visit-status-select"
                    onchange="updateVisitStatus(${Number(record.id)}, this.value)">

                    <option value="Pending" ${visitStatus === "Pending" ? "selected" : ""}>Pending</option>

                    <option value="Scheduled" ${visitStatus === "Scheduled" ? "selected" : ""}>Scheduled</option>

                    <option value="Visited" ${visitStatus === "Visited" ? "selected" : ""}>Visited</option>

                </select>
            </td>
        `;

        cropTable.appendChild(row);
    });

    drawRiskChart(records);
}


// -------------------- RISK CHART --------------------

function drawRiskChart(records) {

    const canvas = document.getElementById("risk-chart");

    if (!canvas) {
        return;
    }

    const ctx = canvas.getContext("2d");

    const riskCounts = {
        Low: 0,
        Medium: 0,
        High: 0,
        Critical: 0
    };

    records.forEach(record => {

        const risk = String(record.risk_level || "")
            .toLowerCase();

        if (risk === "low") {
            riskCounts.Low++;
        } else if (risk === "medium" || risk === "moderate") {
            riskCounts.Medium++;
        } else if (risk === "high") {
            riskCounts.High++;
        } else if (risk === "critical") {
            riskCounts.Critical++;
        }

    });

    const labels = Object.keys(riskCounts);
    const values = Object.values(riskCounts);

    const width = canvas.clientWidth || 600;
    const height = 300;

    canvas.width = width;
    canvas.height = height;

    ctx.clearRect(0, 0, width, height);

    const maxValue = Math.max(...values, 1);
    const barWidth = width / labels.length * 0.5;
    const gap = width / labels.length;

    labels.forEach((label, index) => {

        const barHeight = (values[index] / maxValue) * 200;
        const x = gap * index + gap * 0.25;
        const y = height - barHeight - 40;

        ctx.fillStyle = "#26734d";
        ctx.fillRect(x, y, barWidth, barHeight);

        ctx.fillStyle = "#263b30";
        ctx.font = "14px Arial";
        ctx.textAlign = "center";

        ctx.fillText(
            label + " (" + values[index] + ")",
            x + barWidth / 2,
            height - 15
        );
    });
}


// -------------------- UPDATE VISIT STATUS --------------------

async function updateVisitStatus(recordId, status) {

    try {

        const response = await fetch(
            API_URL + "/api/history/" + recordId + "/visit-status",
            {
                method: "PATCH",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    visit_status: status
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Status update failed");
        }

        showMessage("Visit status updated successfully!", "success");

        await loadHistory();

    } catch (error) {

        console.error(error);

        showMessage(
            "Unable to update visit status: " + error.message,
            "error"
        );

        await loadHistory();
    }
}

window.updateVisitStatus = updateVisitStatus;