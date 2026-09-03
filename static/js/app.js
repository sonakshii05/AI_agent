let currentDataset = null;

document.addEventListener("DOMContentLoaded", () => {
    setupFileInputListeners();
    window.addEventListener("resize", handleWindowResize);
});

function handleWindowResize() {
    const chartContainers = document.querySelectorAll(".chart-container");
    chartContainers.forEach(container => {
        if (container.id && typeof Plotly !== "undefined") {
            try { Plotly.Plots.resize(container.id); } catch(e) {}
        }
    });
}

function setupFileInputListeners() {
    const fileInput = document.getElementById("fileInput");
    const dropZone = document.getElementById("dropZone");
    const fileNameDisplay = document.getElementById("fileNameDisplay");

    if (fileInput) {
        fileInput.addEventListener("change", (e) => {
            if (e.target.files.length > 0) {
                const file = e.target.files[0];
                fileNameDisplay.textContent = `Selected: ${file.name} (${formatFileSize(file.size)})`;
                hideAlert();
            } else {
                fileNameDisplay.textContent = "";
            }
        });
    }

    if (dropZone) {
        ["dragenter", "dragover"].forEach(eventName => {
            dropZone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropZone.classList.add("drag-over");
            }, false);
        });

        ["dragleave", "drop"].forEach(eventName => {
            dropZone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropZone.classList.remove("drag-over");
            }, false);
        });

        dropZone.addEventListener("drop", (e) => {
            const dt = e.dataTransfer;
            const files = dt.files;
            if (files && files.length > 0) {
                fileInput.files = files;
                fileNameDisplay.textContent = `Selected: ${files[0].name} (${formatFileSize(files[0].size)})`;
                hideAlert();
            }
        });
    }
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function showAlert(message) {
    const alertBox = document.getElementById("statusAlert");
    if (alertBox) {
        alertBox.className = "alert-box alert-error";
        alertBox.innerHTML = `⚠️ ${escapeHtml(message)}`;
        alertBox.style.display = "block";
    }
}

function hideAlert() {
    const alertBox = document.getElementById("statusAlert");
    if (alertBox) {
        alertBox.style.display = "none";
        alertBox.innerHTML = "";
    }
}

/* ==========================================
   MULTI-VIEW SPA ROUTER
   ========================================== */

function switchView(e, viewId) {
    if (e && e.preventDefault) e.preventDefault();

    // Update sidebar navigation link highlight
    document.querySelectorAll(".sidebar-menu .nav-item").forEach(item => {
        item.classList.remove("active");
    });
    const activeNav = document.getElementById(`nav-${viewId}`);
    if (activeNav) activeNav.classList.add("active");

    // Hide all view panels and show target panel
    document.querySelectorAll(".view-panel").forEach(panel => {
        panel.classList.remove("active");
        panel.style.display = "none";
    });

    const targetPanel = document.getElementById(viewId);
    if (targetPanel) {
        targetPanel.classList.add("active");
        targetPanel.style.display = "block";
    }

    if (viewId === "viewVisualizations") {
        setTimeout(handleWindowResize, 100);
    }
}

function showUploadView() {
    document.querySelectorAll(".sidebar-menu .nav-item").forEach(item => {
        item.classList.remove("active");
    });

    document.querySelectorAll(".view-panel").forEach(panel => {
        panel.classList.remove("active");
        panel.style.display = "none";
    });

    document.getElementById("uploadView").classList.add("active");
    document.getElementById("uploadView").style.display = "block";

    const sbStatusDot = document.getElementById("sbStatusDot");
    const sbStatusText = document.getElementById("sbStatusText");
    if (sbStatusDot) sbStatusDot.className = "status-indicator inactive";
    if (sbStatusText) sbStatusText.textContent = "Idle";
}

function setSidebarDatasetActive(filename) {
    const sbFilename = document.getElementById("sbFilename");
    const sbStatusDot = document.getElementById("sbStatusDot");
    const sbStatusText = document.getElementById("sbStatusText");

    if (sbFilename) sbFilename.textContent = filename;
    if (sbStatusDot) sbStatusDot.className = "status-indicator active";
    if (sbStatusText) sbStatusText.textContent = "Active";
}

/* ==========================================
   DATASET UPLOAD CONTROLLER
   ========================================== */

async function uploadFile() {
    const fileInput = document.getElementById("fileInput");
    const uploadBtn = document.getElementById("uploadBtn");
    const btnSpinner = document.getElementById("btnSpinner");
    const btnText = uploadBtn.querySelector(".btn-text");

    hideAlert();

    if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
        showAlert("Please select a CSV or XLSX file first.");
        return;
    }

    const file = fileInput.files[0];
    const fileName = file.name.toLowerCase();

    if (!fileName.endsWith('.csv') && !fileName.endsWith('.xlsx') && !fileName.endsWith('.xls')) {
        showAlert("Upload failed: Unsupported file type. Please select a valid CSV or XLSX file.");
        return;
    }

    uploadBtn.disabled = true;
    btnSpinner.style.display = "inline-block";
    btnText.textContent = "Analyzing Dataset...";

    const formData = new FormData();
    formData.append("file", file);

    try {
        const response = await fetch("/upload", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            const errorMsg = data.error || "Upload failed: Unable to read this file. Please check that it is a valid CSV or Excel file.";
            showAlert(errorMsg);
            return;
        }

        currentDataset = data;
        setSidebarDatasetActive(data.filename);

        // Render all 6 isolated view panels
        renderDashboardView(data);
        renderAIAnalystView(data);
        renderInsightsView(data);
        renderVisualizationsView(data);
        renderProfileView(data);
        renderQualityView(data);

        // Switch to Dashboard View
        switchView(null, "viewDashboard");

    } catch (err) {
        console.error("Upload error:", err);
        showAlert("Upload failed: Connection error or server returned an unexpected error. Please check your file and try again.");
    } finally {
        uploadBtn.disabled = false;
        btnSpinner.style.display = "none";
        btnText.textContent = "Upload & Analyze Dataset";
    }
}

/* ==========================================
   1. DASHBOARD VIEW (ONLY OVERVIEW & PREVIEW)
   ========================================== */

function renderDashboardView(data) {
    const { profile, quality } = data;

    document.getElementById("kpiRows").textContent = profile.rows.toLocaleString();
    document.getElementById("kpiCols").textContent = profile.columns.toLocaleString();
    document.getElementById("kpiNumCols").textContent = profile.numeric_columns.length.toLocaleString();

    const missingElem = document.getElementById("kpiMissing");
    missingElem.textContent = quality.missing_values.toLocaleString();
    missingElem.className = quality.missing_values > 0 ? "kpi-value highlight-rose" : "kpi-value";

    const dupElem = document.getElementById("kpiDuplicates");
    dupElem.textContent = quality.duplicate_rows.toLocaleString();
    dupElem.className = quality.duplicate_rows > 0 ? "kpi-value highlight-rose" : "kpi-value";

    // 10-row Preview Table
    const previewContainer = document.getElementById("dashboardPreviewTable");
    if (previewContainer) {
        previewContainer.innerHTML = renderPreviewTable(profile.column_names, profile.preview);
    }
}

/* ==========================================
   2. AI ANALYST VIEW (ONLY AI CHAT)
   ========================================== */

function renderAIAnalystView(data) {
    const chatLog = document.getElementById("chatLog");
    if (!chatLog) return;

    chatLog.innerHTML = `
        <div class="chat-message system">
            <div class="msg-avatar">🤖</div>
            <div class="msg-content">
                Dataset <strong>${escapeHtml(data.filename)}</strong> is active (${data.profile.rows.toLocaleString()} rows, ${data.profile.columns} columns). Ask me any question, and I will execute Pandas analytical tools to answer you!
            </div>
        </div>
    `;
}

function useSuggestedQuestion(btnElem) {
    const questionText = btnElem.textContent.trim();
    const inputElem = document.getElementById("aiQuestionInput");
    if (inputElem) {
        inputElem.value = questionText;
        submitAIQuestion();
    }
}

function handleChatKeyPress(e) {
    if (e.key === "Enter") {
        submitAIQuestion();
    }
}

async function submitAIQuestion() {
    const inputElem = document.getElementById("aiQuestionInput");
    const btnAsk = document.getElementById("btnAskAI");
    const chatLog = document.getElementById("chatLog");

    if (!inputElem || !currentDataset) return;
    const question = inputElem.value.trim();
    if (!question) return;

    // Append User Message
    const userMsgDiv = document.createElement("div");
    userMsgDiv.className = "chat-message user";
    userMsgDiv.innerHTML = `
        <div class="msg-avatar">👤</div>
        <div class="msg-content">${escapeHtml(question)}</div>
    `;
    chatLog.appendChild(userMsgDiv);

    // Clear input
    inputElem.value = "";

    // Append Pending AI Message
    const pendingMsgDiv = document.createElement("div");
    pendingMsgDiv.className = "chat-message system";
    pendingMsgDiv.innerHTML = `
        <div class="msg-avatar">🤖</div>
        <div class="msg-content">
            <em>Analyzing dataset with Pandas analytical tools...</em>
        </div>
    `;
    chatLog.appendChild(pendingMsgDiv);
    chatLog.scrollTop = chatLog.scrollHeight;

    btnAsk.disabled = true;

    try {
        const response = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                filename: currentDataset.filename,
                question: question
            })
        });

        const resData = await response.json();

        if (!response.ok || !resData.success) {
            pendingMsgDiv.querySelector(".msg-content").innerHTML = `⚠️ Error: ${escapeHtml(resData.error || "Failed to process question.")}`;
            return;
        }

        const aiResp = resData.ai_response;
        let formattedAnswer = escapeHtml(aiResp.answer).replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');

        let toolBadge = "";
        if (aiResp.tool_used) {
            toolBadge = `<div class="msg-tool-badge">⚙️ Tool Executed: ${escapeHtml(aiResp.tool_used)}</div>`;
        }

        pendingMsgDiv.querySelector(".msg-content").innerHTML = `
            ${formattedAnswer}
            ${toolBadge}
        `;

    } catch (err) {
        console.error("AI question error:", err);
        pendingMsgDiv.querySelector(".msg-content").innerHTML = `⚠️ Connection error while contacting AI Analyst.`;
    } finally {
        btnAsk.disabled = false;
        chatLog.scrollTop = chatLog.scrollHeight;
    }
}

/* ==========================================
   3. INSIGHTS VIEW (ON-DEMAND AUTOMATED INSIGHTS)
   ========================================== */

function renderInsightsView(data) {
    const grid = document.getElementById("insightsGrid");
    const btnGen = document.getElementById("btnGenerateInsights");
    const spinner = document.getElementById("btnInsightsSpinner");

    if (btnGen) {
        btnGen.disabled = false;
        const btnText = btnGen.querySelector(".btn-text");
        if (btnText) btnText.textContent = "💡 Generate Insights";
    }
    if (spinner) spinner.style.display = "none";

    if (!grid) return;

    // Show initial prompt card before user clicks "Generate Insights"
    grid.innerHTML = `
        <div class="content-card" style="grid-column: 1 / -1; text-align: center; padding: 45px 20px;">
            <div style="font-size: 2.5rem; margin-bottom: 12px;">💡</div>
            <h3 style="font-size: 1.2rem; font-weight: 600; margin-bottom: 6px; color: var(--text-primary);">Ready to Discover Data Insights</h3>
            <p class="subtitle" style="max-width: 520px; margin: 0 auto;">Click <strong>"Generate Insights"</strong> above to run automated Pandas algorithms and detect performance drivers, correlations, distribution skewness, and anomalies.</p>
        </div>
    `;
}

function generateInsightsOnDemand() {
    if (!currentDataset) {
        alert("Please upload a dataset first.");
        return;
    }

    const grid = document.getElementById("insightsGrid");
    const btnGen = document.getElementById("btnGenerateInsights");
    const spinner = document.getElementById("btnInsightsSpinner");

    if (btnGen) {
        btnGen.disabled = true;
        const btnText = btnGen.querySelector(".btn-text");
        if (btnText) btnText.textContent = "Scanning Dataset...";
    }
    if (spinner) spinner.style.display = "inline-block";

    setTimeout(() => {
        const insights = currentDataset.insights || [];

        if (grid) {
            if (insights.length === 0) {
                grid.innerHTML = `
                    <div class="content-card" style="grid-column: 1 / -1; text-align: center; padding: 40px 20px;">
                        <p class="subtitle">No specific insights detected for this dataset format.</p>
                    </div>
                `;
            } else {
                grid.innerHTML = insights.map(ins => {
                    const severityClass = `severity-${ins.severity || 'info'}`;
                    const colsBadge = ins.relevant_columns && ins.relevant_columns.length > 0 
                        ? `<div style="margin-top: 10px;">${ins.relevant_columns.map(c => `<span class="badge badge-all">${escapeHtml(c)}</span>`).join(' ')}</div>`
                        : '';

                    return `
                        <div class="insight-card ${severityClass}">
                            <div class="insight-header">
                                <span class="insight-type">${escapeHtml(ins.type || 'Insight')}</span>
                                ${ins.supporting_value ? `<span class="insight-val-badge">${escapeHtml(ins.supporting_value)}</span>` : ''}
                            </div>
                            <div class="insight-title">${escapeHtml(ins.title)}</div>
                            <div class="insight-desc">${escapeHtml(ins.description)}</div>
                            ${colsBadge}
                        </div>
                    `;
                }).join('');
            }
        }

        if (btnGen) {
            btnGen.disabled = false;
            const btnText = btnGen.querySelector(".btn-text");
            if (btnText) btnText.textContent = "🔄 Refresh Insights";
        }
        if (spinner) spinner.style.display = "none";
    }, 300);
}


/* ==========================================
   4. VISUALIZATIONS VIEW (ONLY PLOTLY STUDIO)
   ========================================== */

function renderVisualizationsView(data) {
    const { profile, visualizations } = data;

    // Populate Dynamic Dropdowns with Optgroups
    const xAxisSelect = document.getElementById("vsXAxis");
    const yAxisSelect = document.getElementById("vsYAxis");

    if (xAxisSelect) {
        xAxisSelect.innerHTML = profile.column_names.map(col => `<option value="${escapeHtml(col)}">${escapeHtml(col)}</option>`).join('');
    }

    if (yAxisSelect) {
        const measures = profile.numeric_measures || [];
        const geoCols = profile.geographic_columns || [];
        const idCols = profile.identifier_columns || [];

        let html = '<option value="">-- None (Count/Dist) --</option>';

        if (measures.length > 0) {
            html += `<optgroup label="📈 Numeric Measures">${measures.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('')}</optgroup>`;
        }

        if (geoCols.length > 0) {
            html += `<optgroup label="📍 Geographic Coordinates">${geoCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('')}</optgroup>`;
        }

        if (idCols.length > 0) {
            html += `<optgroup label="🔑 Identifier Columns">${idCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('')}</optgroup>`;
        }

        const remaining = (profile.numeric_columns || []).filter(c => !measures.includes(c) && !geoCols.includes(c) && !idCols.includes(c));
        if (remaining.length > 0) {
            html += `<optgroup label="Other Numeric Columns">${remaining.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('')}</optgroup>`;
        }

        yAxisSelect.innerHTML = html;
    }

    // Render Automated Charts Grid
    renderVisualizationsGrid(visualizations);
}


function handleChartTypeChange() {
    const chartType = document.getElementById("vsChartType").value;
    const yAxisSelect = document.getElementById("vsYAxis");
    const aggSelect = document.getElementById("vsAggregation");

    if (chartType === "histogram") {
        if (yAxisSelect) yAxisSelect.disabled = true;
        if (aggSelect) aggSelect.disabled = true;
    } else {
        if (yAxisSelect) yAxisSelect.disabled = false;
        if (aggSelect) aggSelect.disabled = false;
    }
}

async function generateCustomChart() {
    if (!currentDataset) return;

    const chartType = document.getElementById("vsChartType").value;
    const xAxis = document.getElementById("vsXAxis").value;
    const yAxis = document.getElementById("vsYAxis").value;
    const aggregation = document.getElementById("vsAggregation").value;
    const btnGen = document.getElementById("btnGenerateChart");

    if (!xAxis) {
        alert("Please select an X Axis column.");
        return;
    }

    btnGen.disabled = true;

    try {
        const response = await fetch("/api/visualize", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                filename: currentDataset.filename,
                chart_type: chartType,
                x_axis: xAxis,
                y_axis: yAxis,
                aggregation: aggregation
            })
        });

        const resData = await response.json();

        if (!response.ok || !resData.success) {
            alert(resData.error || "Failed to generate custom chart.");
            return;
        }

        const chart = resData.chart;
        document.getElementById("customChartTitle").textContent = chart.title;

        Plotly.newPlot("customChartCanvas", chart.data, chart.layout, {
            responsive: true,
            displayModeBar: true
        });

    } catch (err) {
        console.error("Custom chart error:", err);
        alert("Connection error while generating custom chart.");
    } finally {
        btnGen.disabled = false;
    }
}

function renderVisualizationsGrid(visualizations) {
    const grid = document.getElementById("autoChartsGrid");
    if (!grid) return;

    if (!visualizations || visualizations.length === 0) {
        grid.innerHTML = '<p class="subtitle">No default automated charts available.</p>';
        return;
    }

    grid.innerHTML = "";

    visualizations.forEach(chart => {
        const card = document.createElement("div");
        card.className = "chart-card";

        const titleDiv = document.createElement("div");
        titleDiv.className = "chart-card-title";
        titleDiv.innerHTML = `<span>${escapeHtml(chart.title)}</span> <span class="badge badge-all">${chart.type}</span>`;

        const chartContainer = document.createElement("div");
        chartContainer.id = chart.id;
        chartContainer.className = "chart-container";

        card.appendChild(titleDiv);
        card.appendChild(chartContainer);
        grid.appendChild(card);

        setTimeout(() => {
            if (typeof Plotly !== "undefined") {
                Plotly.newPlot(chart.id, chart.data, chart.layout, {
                    responsive: true,
                    displayModeBar: false
                });
            }
        }, 50);
    });
}

/* ==========================================
   5. DATASET PROFILE VIEW (ONLY STATISTICAL PROFILING)
   ========================================== */

function renderProfileView(data) {
    const { profile } = data;

    // Overview Cards
    const overviewContainer = document.getElementById("profOverviewCards");
    if (overviewContainer) {
        const ov = profile.overview || {};
        overviewContainer.innerHTML = `
            <div class="metric-card">
                <div class="metric-label">Rows</div>
                <div class="metric-value">${profile.rows.toLocaleString()}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Columns</div>
                <div class="metric-value">${profile.columns.toLocaleString()}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Memory Footprint</div>
                <div class="metric-value" style="font-size: 1.1rem; padding-top: 4px;">${profile.memory_str}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Numeric Columns</div>
                <div class="metric-value highlight-cyan">${profile.numeric_columns.length}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Categorical Columns</div>
                <div class="metric-value highlight-indigo">${profile.categorical_columns.length}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Datetime Columns</div>
                <div class="metric-value highlight-emerald">${profile.date_columns ? profile.date_columns.length : 0}</div>
            </div>
        `;
    }

    // Column Schema Table
    const schemaContainer = document.getElementById("profSchemaTable");
    if (schemaContainer) {
        const missingMap = profile.missing_analysis || {};
        let html = `
            <div class="schema-table-wrapper">
                <table class="schema-table">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Column Name</th>
                            <th>Data Type</th>
                            <th>Non-Null</th>
                            <th>Missing Count</th>
                            <th>Missing %</th>
                        </tr>
                    </thead>
                    <tbody>
        `;
        profile.column_names.forEach((col, idx) => {
            const mInfo = missingMap[col] || { missing_count: 0, missing_percentage: 0, non_null_count: profile.rows };
            const typeName = profile.column_types[col] || "Object";
            html += `
                <tr>
                    <td>${idx + 1}</td>
                    <td><strong>${escapeHtml(col)}</strong></td>
                    <td>${typeName}</td>
                    <td>${mInfo.non_null_count.toLocaleString()}</td>
                    <td>${mInfo.missing_count.toLocaleString()}</td>
                    <td>${mInfo.missing_percentage}%</td>
                </tr>
            `;
        });
        html += `</tbody></table></div>`;
        schemaContainer.innerHTML = html;
    }

    // Numeric Statistics Matrix Table
    const numStatsContainer = document.getElementById("profNumericStatsTable");
    if (numStatsContainer) {
        const numStats = profile.numeric_stats || {};
        const cols = Object.keys(numStats);
        if (cols.length === 0) {
            numStatsContainer.innerHTML = '<p class="subtitle">No numeric columns found in dataset.</p>';
        } else {
            let html = `
                <div class="schema-table-wrapper">
                    <table class="schema-table">
                        <thead>
                            <tr>
                                <th>Column</th>
                                <th>Mean</th>
                                <th>Median</th>
                                <th>Std Dev</th>
                                <th>Min</th>
                                <th>Q1</th>
                                <th>Q3</th>
                                <th>Max</th>
                                <th>IQR</th>
                                <th>Skewness</th>
                                <th>Kurtosis</th>
                            </tr>
                        </thead>
                        <tbody>
            `;
            cols.forEach(col => {
                const st = numStats[col];
                html += `
                    <tr>
                        <td><strong>${escapeHtml(col)}</strong></td>
                        <td>${st.mean}</td>
                        <td>${st.median}</td>
                        <td>${st.std}</td>
                        <td>${st.min}</td>
                        <td>${st.q1}</td>
                        <td>${st.q3}</td>
                        <td>${st.max}</td>
                        <td>${st.iqr}</td>
                        <td>${st.skewness}</td>
                        <td>${st.kurtosis}</td>
                    </tr>
                `;
            });
            html += `</tbody></table></div>`;
            numStatsContainer.innerHTML = html;
        }
    }

    // Categorical Statistics Table
    const catStatsContainer = document.getElementById("profCategoricalStatsTable");
    if (catStatsContainer) {
        const catStats = profile.categorical_stats || {};
        const cols = Object.keys(catStats);
        if (cols.length === 0) {
            catStatsContainer.innerHTML = '<p class="subtitle">No categorical columns found in dataset.</p>';
        } else {
            let html = `
                <div class="schema-table-wrapper">
                    <table class="schema-table">
                        <thead>
                            <tr>
                                <th>Column</th>
                                <th>Unique Values</th>
                                <th>Most Frequent Value</th>
                                <th>Frequency</th>
                                <th>Frequency %</th>
                                <th>Cardinality Ratio</th>
                            </tr>
                        </thead>
                        <tbody>
            `;
            cols.forEach(col => {
                const st = catStats[col];
                html += `
                    <tr>
                        <td><strong>${escapeHtml(col)}</strong></td>
                        <td>${st.unique_count.toLocaleString()}</td>
                        <td>${escapeHtml(st.most_frequent_value)}</td>
                        <td>${st.most_frequent_count.toLocaleString()}</td>
                        <td>${st.most_frequent_percentage}%</td>
                        <td>${st.cardinality_ratio}</td>
                    </tr>
                `;
            });
            html += `</tbody></table></div>`;
            catStatsContainer.innerHTML = html;
        }
    }
}

/* ==========================================
   6. DATA QUALITY VIEW (ONLY HEALTH AUDIT)
   ========================================== */

function renderQualityView(data) {
    const { profile, quality } = data;

    const healthValElem = document.getElementById("healthScoreValue");
    const healthRatingElem = document.getElementById("healthRatingLabel");
    const healthGradeElem = document.getElementById("healthGradeBadge");
    const healthCircle = document.getElementById("healthCircle");

    if (healthValElem) healthValElem.textContent = `${quality.health_score}%`;
    if (healthRatingElem) healthRatingElem.textContent = quality.health_rating;
    if (healthGradeElem) healthGradeElem.textContent = `Grade: ${quality.quality_grade}`;

    if (healthCircle) {
        if (quality.health_score >= 90) {
            healthCircle.style.borderColor = "#10b981";
            healthCircle.style.boxShadow = "0 0 20px rgba(16, 185, 129, 0.3)";
            healthRatingElem.style.color = "#10b981";
        } else if (quality.health_score >= 75) {
            healthCircle.style.borderColor = "#06b6d4";
            healthCircle.style.boxShadow = "0 0 20px rgba(6, 182, 212, 0.3)";
            healthRatingElem.style.color = "#06b6d4";
        } else if (quality.health_score >= 60) {
            healthCircle.style.borderColor = "#f59e0b";
            healthCircle.style.boxShadow = "0 0 20px rgba(245, 158, 11, 0.3)";
            healthRatingElem.style.color = "#f59e0b";
        } else {
            healthCircle.style.borderColor = "#f43f5e";
            healthCircle.style.boxShadow = "0 0 20px rgba(244, 63, 94, 0.3)";
            healthRatingElem.style.color = "#f43f5e";
        }
    }

    // Component Metrics Grid
    const compContainer = document.getElementById("qualityComponentMetrics");
    if (compContainer) {
        const comps = quality.component_scores || {};
        compContainer.innerHTML = `
            <div class="h-metric">
                <span class="h-icon icon-green">✓</span>
                <div>
                    <strong>${quality.missing_values.toLocaleString()}</strong>
                    <span>Missing Cells (${quality.missing_percentage}%)</span>
                </div>
            </div>
            <div class="h-metric">
                <span class="h-icon icon-yellow">⚠</span>
                <div>
                    <strong>${quality.duplicate_rows.toLocaleString()}</strong>
                    <span>Duplicate Rows (${quality.duplicate_percentage}%)</span>
                </div>
            </div>
            <div class="h-metric">
                <span class="h-icon icon-red">⚠</span>
                <div>
                    <strong>${quality.outliers_count || 0}</strong>
                    <span>IQR Outliers</span>
                </div>
            </div>
            <div class="h-metric">
                <span class="h-icon icon-blue">💾</span>
                <div>
                    <strong>${quality.clean_columns_count} / ${profile.columns}</strong>
                    <span>Clean Columns</span>
                </div>
            </div>
        `;
    }

    // Recommendations List
    const recContainer = document.getElementById("healthRecommendationsList");
    if (recContainer) {
        const items = quality.recommendations || quality.warnings || [];
        recContainer.innerHTML = items.map(w => `<div class="warning-item">${escapeHtml(w)}</div>`).join('');
    }
}

/* ==========================================
   COMMON HELPER UTILITIES
   ========================================== */

function renderPreviewTable(columnNames, records) {
    if (!records || records.length === 0) {
        return '<p class="subtitle">No preview rows available.</p>';
    }

    let html = `
        <div class="table-wrapper">
            <table class="preview-table">
                <thead>
                    <tr>
                        <th>#</th>
                        ${columnNames.map(col => `<th>${escapeHtml(col)}</th>`).join('')}
                    </tr>
                </thead>
                <tbody>
    `;

    records.forEach((row, idx) => {
        html += `<tr><td>${idx + 1}</td>`;
        columnNames.forEach(col => {
            const val = row[col];
            let displayVal;
            if (val === null || val === undefined) {
                displayVal = '<span class="null-val">null</span>';
            } else if (typeof val === 'number') {
                displayVal = Number.isInteger(val) ? val.toLocaleString() : val.toFixed(2);
            } else {
                displayVal = escapeHtml(String(val));
            }
            html += `<td>${displayVal}</td>`;
        });
        html += `</tr>`;
    });

    html += `
                </tbody>
            </table>
        </div>
    `;

    return html;
}

function escapeHtml(str) {
    if (typeof str !== 'string') return str;
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}