let currentDataset = null;
let conversationHistory = [];

document.addEventListener("DOMContentLoaded", () => {
    setupFileInputListeners();
    checkInitialAIStatus();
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

async function checkInitialAIStatus() {
    try {
        const response = await fetch("/api/status");
        const data = await response.json();
        if (data.success && data.status) {
            updateAIStatusUI(data.status);
        }
    } catch (e) {
        console.warn("Status check error:", e);
    }
}

function updateAIStatusUI(statusInfo) {
    const badge = document.getElementById("aiStatusBadge");
    const dot = document.getElementById("aiStatusDot");
    const text = document.getElementById("aiStatusText");

    if (!badge || !dot || !text) return;

    if (statusInfo.connected) {
        dot.className = "status-dot dot-gemini";
        text.textContent = "Gemini Connected";
    } else {
        dot.className = "status-dot dot-local";
        text.textContent = "Local Analytical Engine";
    }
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

    document.querySelectorAll(".sidebar-menu .nav-item").forEach(item => {
        item.classList.remove("active");
    });
    const activeNav = document.getElementById(`nav-${viewId}`);
    if (activeNav) activeNav.classList.add("active");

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

    // New-view side effects (Phase 2 analytics)
    if (!currentDataset) return;
    if (viewId === 'viewCorrelation') {
        setTimeout(initCorrelationView, 100);
    }
    if (viewId === 'viewHistory') {
        renderHistoryView();
    }
    if (viewId === 'viewComparison') {
        const nameEl = document.getElementById('compDSAName');
        if (nameEl) nameEl.textContent = `${currentDataset.filename} (${currentDataset.profile.rows.toLocaleString()} rows)`;
    }
    if (['viewAnomaly','viewTimeSeries','viewGeography'].includes(viewId)) {
        populateAnalyticsSelects(currentDataset);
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
        conversationHistory = []; // Reset conversation context for new dataset
        setSidebarDatasetActive(data.filename);

        if (data.ai_status) {
            updateAIStatusUI(data.ai_status);
        }

        // Render all 6 isolated view panels
        renderDashboardView(data);
        renderAIAnalystView(data);
        renderInsightsView(data);
        renderVisualizationsView(data);
        renderProfileView(data);
        renderQualityView(data);

        // Log upload to session history
        logAnalysisAction('Dataset Uploaded', `${data.filename} — ${data.profile.rows.toLocaleString()} rows, ${data.profile.columns} columns`);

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
   1. DASHBOARD VIEW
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

    const previewContainer = document.getElementById("dashboardPreviewTable");
    if (previewContainer) {
        previewContainer.innerHTML = renderPreviewTable(profile.column_names, profile.preview);
    }
}

/* ==========================================
   2. AI ANALYST VIEW
   ========================================== */

function renderAIAnalystView(data) {
    const chatLog = document.getElementById("chatLog");
    const pillsContainer = document.getElementById("suggestedQuestionPills");

    if (pillsContainer && data.suggested_questions && data.suggested_questions.length > 0) {
        pillsContainer.innerHTML = data.suggested_questions.map(q => 
            `<button class="sq-pill" onclick="useSuggestedQuestion(this)">${escapeHtml(q)}</button>`
        ).join('');
    }

    if (!chatLog) return;

    chatLog.innerHTML = `
        <div class="chat-message system">
            <div class="msg-avatar">🤖</div>
            <div class="msg-content">
                Dataset <strong>${escapeHtml(data.filename)}</strong> is active (${data.profile.rows.toLocaleString()} rows, ${data.profile.columns} columns). Ask me any question, and I will execute Pandas analytical tools to calculate exact answers!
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

    inputElem.value = "";

    // Append Pending AI Message
    const pendingMsgDiv = document.createElement("div");
    pendingMsgDiv.className = "chat-message system";
    pendingMsgDiv.innerHTML = `
        <div class="msg-avatar">🤖</div>
        <div class="msg-content">
            <em>Executing Pandas tools & reasoning...</em>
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
                question: question,
                history: conversationHistory
            })
        });

        const resData = await response.json();

        if (!response.ok || !resData.success) {
            pendingMsgDiv.querySelector(".msg-content").innerHTML = `⚠️ Error: ${escapeHtml(resData.error || "Failed to process question.")}`;
            return;
        }

        const aiResp = resData.ai_response;
        if (resData.ai_status) {
            updateAIStatusUI(resData.ai_status);
        }

        // Store in conversation history
        conversationHistory.push({
            question: question,
            answer_summary: aiResp.answer,
            tool_result: aiResp.tool_result
        });

        let formattedAnswer = formatMarkdownResponse(aiResp.answer);

        let toolBadge = "";
        if (aiResp.tool_used) {
            toolBadge = `<div class="msg-tool-badge">⚙️ Tool Executed: ${escapeHtml(aiResp.tool_used)}</div>`;
        }

        let chartContainerHTML = "";
        const chartId = `chat_chart_${Date.now()}`;
        if (aiResp.chart) {
            chartContainerHTML = `<div id="${chartId}" class="chart-container" style="height: 300px; margin-top: 14px;"></div>`;
        }

        pendingMsgDiv.querySelector(".msg-content").innerHTML = `
            ${formattedAnswer}
            ${chartContainerHTML}
            ${toolBadge}
        `;

        if (aiResp.chart && typeof Plotly !== "undefined") {
            setTimeout(() => {
                Plotly.newPlot(chartId, aiResp.chart.data, aiResp.chart.layout, { responsive: true, displayModeBar: false });
            }, 50);
        }

    } catch (err) {
        console.error("AI question error:", err);
        pendingMsgDiv.querySelector(".msg-content").innerHTML = `⚠️ Connection error while contacting AI Analyst.`;
    } finally {
        btnAsk.disabled = false;
        chatLog.scrollTop = chatLog.scrollHeight;
    }
}

function formatMarkdownResponse(text) {
    if (!text) return "";
    let html = escapeHtml(text);
    
    // Format headers ### 
    html = html.replace(/### (.*?)\n/g, '<h4 style="font-size: 1.02rem; font-weight: 700; color: #38bdf8; margin: 12px 0 6px 0;">$1</h4>');
    
    // Bold **text**
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Bullet items • or - 
    html = html.replace(/^[•\-]\s+(.*)$/gm, '<li style="margin-left: 18px;">$1</li>');
    html = html.replace(/\n\n/g, '<br><br>');
    
    return html;
}

/* ==========================================
   3. INSIGHTS VIEW
   ========================================== */

function renderInsightsView(data) {
    const summaryBox = document.getElementById("execSummaryContent");
    const grid = document.getElementById("insightsGrid");

    if (summaryBox && data.executive_summary) {
        const summaryText = data.executive_summary.summary || "Executive summary unavailable.";
        summaryBox.innerHTML = formatMarkdownResponse(summaryText);
    }

    if (!grid) return;
    grid.innerHTML = `
        <div class="content-card" style="grid-column: 1 / -1; text-align: center; padding: 45px 20px;">
            <div style="font-size: 2.5rem; margin-bottom: 12px;">💡</div>
            <h3 style="font-size: 1.2rem; font-weight: 600; margin-bottom: 6px; color: var(--text-primary);">Ready to Discover Data Patterns</h3>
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
                        <p class="subtitle">No specific data pattern insights detected for this dataset.</p>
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
   4. VISUALIZATIONS VIEW
   ========================================== */

function renderVisualizationsView(data) {
    const { profile, visualizations } = data;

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

        yAxisSelect.innerHTML = html;
    }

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

async function requestSmartChartRecommendation() {
    if (!currentDataset) return;
    const btnRec = document.getElementById("btnRecommendChart");
    const reasonText = document.getElementById("aiRecReason");

    btnRec.disabled = true;
    reasonText.textContent = "Evaluating dataset semantics for optimal chart recommendation...";

    try {
        const response = await fetch("/api/recommend-chart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ filename: currentDataset.filename })
        });

        const resData = await response.json();
        if (!response.ok || !resData.success) {
            alert(resData.error || "Failed to get chart recommendation.");
            return;
        }

        const rec = resData.recommendation;
        reasonText.textContent = `Recommendation: ${rec.recommendation_reason}`;

        if (rec.chart_spec) {
            const chart = rec.chart_spec;
            document.getElementById("customChartTitle").textContent = `✨ AI Recommended: ${chart.title}`;
            Plotly.newPlot("customChartCanvas", chart.data, chart.layout, { responsive: true, displayModeBar: true });

            // Update dropdown values
            document.getElementById("vsChartType").value = rec.chart_type;
            if (rec.x_axis) document.getElementById("vsXAxis").value = rec.x_axis;
            if (rec.y_axis) document.getElementById("vsYAxis").value = rec.y_axis;
        }

    } catch (e) {
        console.error("Recommend chart error:", e);
        alert("Connection error requesting chart recommendation.");
    } finally {
        btnRec.disabled = false;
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
   5. DATASET PROFILE VIEW
   ========================================== */

function renderProfileView(data) {
    const { profile } = data;

    const overviewContainer = document.getElementById("profOverviewCards");
    if (overviewContainer) {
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
                <div class="metric-label">Numeric Measures</div>
                <div class="metric-value highlight-cyan">${(profile.numeric_measures || []).length}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Categorical Fields</div>
                <div class="metric-value highlight-indigo">${(profile.categorical_columns || []).length}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Geographic Fields</div>
                <div class="metric-value highlight-emerald">${(profile.geographic_columns || []).length}</div>
            </div>
        `;
    }

    const schemaContainer = document.getElementById("profSchemaTable");
    if (schemaContainer) {
        const missingMap = profile.missing_analysis || {};
        const semMap = profile.semantic_map || {};
        let html = `
            <div class="schema-table-wrapper">
                <table class="schema-table">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Column Name</th>
                            <th>Dtype</th>
                            <th>Semantic Classification</th>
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
            const semType = semMap[col] || "categorical";
            html += `
                <tr>
                    <td>${idx + 1}</td>
                    <td><strong>${escapeHtml(col)}</strong></td>
                    <td>${typeName}</td>
                    <td><span class="badge badge-numeric">${escapeHtml(semType)}</span></td>
                    <td>${mInfo.non_null_count.toLocaleString()}</td>
                    <td>${mInfo.missing_count.toLocaleString()}</td>
                    <td>${mInfo.missing_percentage}%</td>
                </tr>
            `;
        });
        html += `</tbody></table></div>`;
        schemaContainer.innerHTML = html;
    }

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
   6. DATA QUALITY VIEW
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

    const compContainer = document.getElementById("qualityComponentMetrics");
    if (compContainer) {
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

/* ==========================================
   FORM INPUT STYLE HELPER
   ========================================== */

function styleFormInput(el) {
    if (!el) return;
    el.style.cssText = `
        background: #0f172a;
        border: 1px solid #334155;
        color: white;
        font-family: inherit;
        font-size: 0.9rem;
        padding: 9px 12px;
        border-radius: 8px;
        outline: none;
        width: 100%;
        box-sizing: border-box;
    `;
}

/* ==========================================
   ANALYTICS DATASET SYNC HELPER
   Populate selects when switching to analytics views
   ========================================== */

function populateAnalyticsSelects(data) {
    const profile = data.profile;
    const measures = profile.numeric_measures || [];
    const dateCols = profile.datetime_columns || [];
    const catCols = profile.categorical_columns || [];
    const allCols = profile.column_names || [];

    // Anomaly Column Select
    const anomalyCol = document.getElementById('anomalyColSelect');
    if (anomalyCol && measures.length > 0) {
        anomalyCol.innerHTML = measures.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    } else if (anomalyCol) {
        anomalyCol.innerHTML = `<option value="">No numeric measures available</option>`;
    }

    // Correlation X/Y Selects
    const corrX = document.getElementById('corrXSelect');
    const corrY = document.getElementById('corrYSelect');
    if (corrX && corrY) {
        const opts = measures.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
        corrX.innerHTML = opts;
        corrY.innerHTML = opts;
        if (measures.length > 1) corrY.selectedIndex = 1;
    }

    // Time Series Date Select
    const tsDate = document.getElementById('tsDateSelect');
    if (tsDate) {
        if (dateCols.length > 0) {
            tsDate.innerHTML = dateCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
        } else {
            tsDate.innerHTML = `<option value="">No datetime columns detected</option>`;
        }
    }

    // Time Series Measure Select
    const tsMeasure = document.getElementById('tsMeasureSelect');
    if (tsMeasure) {
        if (measures.length > 0) {
            tsMeasure.innerHTML = measures.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
        } else {
            tsMeasure.innerHTML = `<option value="">No numeric measures available</option>`;
        }
    }

    // Geography Group Select
    const geoGroup = document.getElementById('geoGroupSelect');
    if (geoGroup) {
        const geoCandidates = allCols.filter(c =>
            catCols.includes(c) ||
            ['country', 'state', 'city', 'region', 'province'].some(k => c.toLowerCase().includes(k))
        );
        const geoOpts = geoCandidates.length > 0 ? geoCandidates : catCols;
        if (geoOpts.length > 0) {
            geoGroup.innerHTML = geoOpts.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
        } else {
            geoGroup.innerHTML = `<option value="">No geographic columns detected</option>`;
        }
    }
}

/* ==========================================
   7. ANOMALY DETECTION
   ========================================== */

function handleAnomalyMethodChange() {
    const method = document.getElementById('anomalyMethodSelect').value;
    const threshInput = document.getElementById('anomalyThreshInput');
    if (threshInput) {
        threshInput.placeholder = method === 'zscore' ? 'Default threshold: 3.0 (Std Deviations)' : 'Default threshold: 1.5 (IQR Multiplier)';
    }
}

async function runAnomalyDetection() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }

    const col = document.getElementById('anomalyColSelect').value;
    const method = document.getElementById('anomalyMethodSelect').value;
    const threshRaw = document.getElementById('anomalyThreshInput').value;
    const threshold = threshRaw ? parseFloat(threshRaw) : null;
    const btn = document.getElementById('btnRunAnomaly');

    if (!col) { showToast('No numeric measure column available.', 'error'); return; }

    setButtonLoading(btn, true, 'Detecting Anomalies...');

    try {
        const res = await apiFetch('/api/analytics/anomalies', {
            filename: currentDataset.filename,
            column: col,
            method,
            threshold
        });

        if (!res.success) {
            document.getElementById('anomalyExplanationBox').innerHTML = `<p style="color: #f87171;">⚠️ ${escapeHtml(res.error)}</p>`;
            return;
        }

        // Update KPI cards
        setText('anomalyTotalRows', res.total_rows.toLocaleString());
        setText('anomalyCount', res.anomaly_count.toLocaleString());
        const pctEl = document.getElementById('anomalyPct');
        if (pctEl) {
            pctEl.textContent = `${res.anomaly_percentage}%`;
            pctEl.className = `kpi-value ${res.anomaly_percentage > 5 ? 'highlight-rose' : ''}`;
        }
        setText('anomalyLower', res.lower_bound !== null ? res.lower_bound.toLocaleString() : 'N/A');
        setText('anomalyUpper', res.upper_bound !== null ? res.upper_bound.toLocaleString() : 'N/A');

        // Explanation
        document.getElementById('anomalyExplanationBox').innerHTML =
            `<p>🔍 <strong>${res.explanation}</strong></p>` +
            `<p>Statistical bounds: [<strong>${res.lower_bound}</strong> — <strong>${res.upper_bound}</strong>] &nbsp;|&nbsp; Min observed: <strong>${res.min_value}</strong> &nbsp;|&nbsp; Max observed: <strong>${res.max_value}</strong></p>`;

        // Chart
        if (res.chart) renderChart('anomalyChartCanvas', res.chart);

        // Anomalous Records Table
        const tableEl = document.getElementById('anomalyTableContainer');
        if (tableEl) {
            if (res.anomalous_rows && res.anomalous_rows.length > 0) {
                const colNames = Object.keys(res.anomalous_rows[0]);
                tableEl.innerHTML = renderPreviewTable(colNames, res.anomalous_rows);
            } else {
                tableEl.innerHTML = `<p class="subtitle" style="padding: 20px; text-align: center;">No anomalous records detected within the selected thresholds.</p>`;
            }
        }

        logAnalysisAction('Anomaly Detection', `${res.column} — ${res.method} (${res.anomaly_count} outliers found)`);

    } catch (e) {
        console.error('Anomaly detection error:', e);
        showToast('Connection error running anomaly detection.', 'error');
    } finally {
        setButtonLoading(btn, false, '🚨 Detect Anomalies');
    }
}

/* ==========================================
   8. CORRELATION ANALYSIS
   ========================================== */

function initCorrelationView() {
    if (!currentDataset) return;
    runCorrelationHeatmap();
}

async function runCorrelationHeatmap() {
    if (!currentDataset) return;

    try {
        const res = await apiFetch('/api/analytics/correlation', { filename: currentDataset.filename });

        if (!res.success) {
            setHtml('corrHeatmapCanvas', `<p style="color:#f87171; padding: 30px;">${escapeHtml(res.error)}</p>`);
            setHtml('corrStrongestPosList', `<p class="subtitle">Not enough numeric measures.</p>`);
            setHtml('corrStrongestNegList', `<p class="subtitle">Not enough numeric measures.</p>`);
            return;
        }

        // Render heatmap
        if (res.heatmap_chart) renderChart('corrHeatmapCanvas', res.heatmap_chart);

        // Strongest positive pairs
        const posEl = document.getElementById('corrStrongestPosList');
        if (posEl) {
            const pairs = res.strongest_positive || [];
            if (pairs.length > 0) {
                posEl.innerHTML = pairs.slice(0, 5).map(p =>
                    `<div class="warning-item" style="display:flex;justify-content:space-between;">
                        <span>${escapeHtml(p.column_a)} ↔ ${escapeHtml(p.column_b)}</span>
                        <strong style="color:#10b981;">r = ${p.correlation}</strong>
                    </div>`
                ).join('');
            } else {
                posEl.innerHTML = `<p class="subtitle">No significant positive correlations found.</p>`;
            }
        }

        // Strongest negative pairs
        const negEl = document.getElementById('corrStrongestNegList');
        if (negEl) {
            const pairs = res.strongest_negative || [];
            if (pairs.length > 0) {
                negEl.innerHTML = pairs.slice(0, 5).map(p =>
                    `<div class="warning-item" style="display:flex;justify-content:space-between;">
                        <span>${escapeHtml(p.column_a)} ↔ ${escapeHtml(p.column_b)}</span>
                        <strong style="color:#f43f5e;">r = ${p.correlation}</strong>
                    </div>`
                ).join('');
            } else {
                negEl.innerHTML = `<p class="subtitle">No significant negative correlations found.</p>`;
            }
        }

        // Pre-populate scatter selects
        if (res.available_columns && res.available_columns.length >= 2) {
            const corrX = document.getElementById('corrXSelect');
            const corrY = document.getElementById('corrYSelect');
            if (corrX) corrX.value = res.selected_x || res.available_columns[0];
            if (corrY) corrY.value = res.selected_y || res.available_columns[1];
        }

        // Auto-render default scatter
        if (res.scatter_chart) {
            renderChart('corrScatterCanvas', res.scatter_chart);
            setHtml('corrAIExplanationBox', `<p>${formatMarkdownResponse(res.ai_explanation || '')}</p>`);
        }

    } catch (e) {
        console.error('Correlation error:', e);
        setHtml('corrHeatmapCanvas', `<p style="color:#f87171; padding: 30px;">Failed to compute correlation matrix.</p>`);
    }
}

async function runCorrelationScatter() {
    if (!currentDataset) return;
    const xAxis = document.getElementById('corrXSelect').value;
    const yAxis = document.getElementById('corrYSelect').value;
    const btn = document.getElementById('btnRunCorrScatter');

    if (xAxis === yAxis) {
        showToast('Please select different columns for X and Y axes.', 'error');
        return;
    }

    setButtonLoading(btn, true, 'Calculating...');

    try {
        const res = await apiFetch('/api/analytics/correlation', {
            filename: currentDataset.filename,
            x_axis: xAxis,
            y_axis: yAxis
        });

        if (!res.success) {
            showToast(res.error, 'error');
            return;
        }

        if (res.scatter_chart) renderChart('corrScatterCanvas', res.scatter_chart);
        if (res.ai_explanation) setHtml('corrAIExplanationBox', `<p>${formatMarkdownResponse(res.ai_explanation)}</p>`);

        logAnalysisAction('Correlation Analysis', `${xAxis} vs ${yAxis} (r = ${res.correlation_r})`);

    } catch (e) {
        console.error('Scatter error:', e);
        showToast('Failed to generate scatter plot.', 'error');
    } finally {
        setButtonLoading(btn, false, '📈 Plot Trendline');
    }
}

/* ==========================================
   9. TIME SERIES ANALYSIS
   ========================================== */

async function runTimeSeriesAnalysis() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }

    const dateCol = document.getElementById('tsDateSelect').value;
    const measureCol = document.getElementById('tsMeasureSelect').value;
    const agg = document.getElementById('tsAggSelect').value;
    const gran = document.getElementById('tsGranSelect').value;
    const btn = document.getElementById('btnRunTS');
    const fallbackEl = document.getElementById('tsFallbackMessage');

    setButtonLoading(btn, true, 'Analyzing Trend...');
    hideEl(fallbackEl);
    hideEl(document.getElementById('tsMetricsGrid'));
    hideEl(document.getElementById('tsChartCard'));
    hideEl(document.getElementById('tsSummaryCard'));

    try {
        const res = await apiFetch('/api/analytics/timeseries', {
            filename: currentDataset.filename,
            date_col: dateCol,
            measure_col: measureCol,
            aggregation: agg,
            granularity: gran
        });

        if (!res.success) {
            showEl(fallbackEl);
            fallbackEl.textContent = `⚠️ ${res.error}`;
            return;
        }

        // KPI Metrics
        const pctClass = res.percentage_change > 0 ? 'highlight-emerald' : (res.percentage_change < 0 ? 'highlight-rose' : '');
        setText('tsTrendDir', res.trend_direction ? res.trend_direction.charAt(0).toUpperCase() + res.trend_direction.slice(1) : '-');
        const pctEl = document.getElementById('tsPctChange');
        if (pctEl) {
            pctEl.textContent = `${res.percentage_change > 0 ? '+' : ''}${res.percentage_change}%`;
            pctEl.className = `kpi-value ${pctClass}`;
        }
        setText('tsFirstVal', res.first_value !== undefined ? res.first_value.toLocaleString() : '-');
        setText('tsLastVal', res.last_value !== undefined ? res.last_value.toLocaleString() : '-');
        setText('tsPeakVal', res.max_value !== undefined ? `${res.max_value.toLocaleString()} (${res.max_date})` : '-');

        showEl(document.getElementById('tsMetricsGrid'));

        // Chart
        if (res.chart) {
            const chartTitle = document.getElementById('tsChartTitle');
            if (chartTitle) chartTitle.textContent = res.chart.title || 'Time Series Trend Line';
            renderChart('tsChartCanvas', res.chart);
            showEl(document.getElementById('tsChartCard'));
            setTimeout(handleWindowResize, 100);
        }

        // Summary Text
        const summaryBox = document.getElementById('tsSummaryBox');
        const summaryCard = document.getElementById('tsSummaryCard');
        if (summaryBox && res.trend_summary) {
            let html = `<p><strong>📈 Trend:</strong> ${escapeHtml(res.trend_summary)}</p>`;
            html += `<p><strong>📊 Period Range:</strong> ${res.periods_count} ${gran} periods analyzed</p>`;
            html += `<p><strong>📉 Lowest Point:</strong> ${res.min_value.toLocaleString()} on ${res.min_date}</p>`;
            html += `<p><strong>📈 Highest Point:</strong> ${res.max_value.toLocaleString()} on ${res.max_date}</p>`;
            html += `<p><strong>📐 Period Average:</strong> ${res.average_value.toLocaleString()}</p>`;
            if (res.peaks && res.peaks.length > 0) {
                html += `<p><strong>⛰️ Notable Peaks:</strong> ${res.peaks.map(p => `${p.value.toLocaleString()} on ${p.date}`).join(', ')}</p>`;
            }
            summaryBox.innerHTML = html;
            showEl(summaryCard);
        }

        logAnalysisAction('Time Series', `${measureCol} over ${dateCol} (${gran} / ${agg}) — ${res.trend_direction}`);

    } catch (e) {
        console.error('Time series error:', e);
        showEl(fallbackEl);
        fallbackEl.textContent = '⚠️ Connection error running time-series analysis. Please try again.';
    } finally {
        setButtonLoading(btn, false, '📅 Analyze Trend');
    }
}

/* ==========================================
   10. GEOGRAPHIC ANALYSIS
   ========================================== */

async function runGeographicAnalysis() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }

    const groupCol = document.getElementById('geoGroupSelect').value;
    const btn = document.getElementById('btnRunGeo');
    const fallbackEl = document.getElementById('geoFallbackMessage');

    setButtonLoading(btn, true, 'Mapping Locations...');
    hideEl(fallbackEl);
    hideEl(document.getElementById('geoMetricsGrid'));
    hideEl(document.getElementById('geoMapCard'));
    hideEl(document.getElementById('geoTableCard'));

    try {
        const res = await apiFetch('/api/analytics/geography', {
            filename: currentDataset.filename,
            group_col: groupCol
        });

        if (!res.success) {
            showEl(fallbackEl);
            fallbackEl.textContent = `⚠️ ${res.error}`;
            return;
        }

        const metrics = res.metrics || {};

        setText('geoTotalLocs', (metrics.total_records || 0).toLocaleString());
        setText('geoCountries', (metrics.distinct_countries || '-').toLocaleString());
        setText('geoCities', (metrics.distinct_cities || metrics.distinct_states || '-').toLocaleString());
        const topRegionEl = document.getElementById('geoTopRegion');
        if (topRegionEl) {
            topRegionEl.textContent = metrics.top_region || '-';
            topRegionEl.style.fontSize = '1.1rem';
        }

        showEl(document.getElementById('geoMetricsGrid'));

        // Map chart
        if (res.chart) {
            renderChart('geoMapCanvas', res.chart);
            showEl(document.getElementById('geoMapCard'));
            setTimeout(handleWindowResize, 100);
        }

        // Distribution table
        const tableEl = document.getElementById('geoTableContainer');
        if (tableEl && metrics.group_breakdown) {
            let html = `<div class="schema-table-wrapper"><table class="schema-table">
                <thead><tr><th>#</th><th>${escapeHtml(metrics.active_group_column || 'Region')}</th><th>Location Count</th><th>% Share</th></tr></thead>
                <tbody>`;
            metrics.group_breakdown.forEach((row, i) => {
                html += `<tr>
                    <td>${i + 1}</td>
                    <td><strong>${escapeHtml(row.region)}</strong></td>
                    <td>${row.count.toLocaleString()}</td>
                    <td>${row.percentage}%</td>
                </tr>`;
            });
            html += `</tbody></table></div>`;
            tableEl.innerHTML = html;
            showEl(document.getElementById('geoTableCard'));
        }

        logAnalysisAction('Geographic Analysis', res.summary || `Grouped by ${groupCol}`);

    } catch (e) {
        console.error('Geographic error:', e);
        showEl(fallbackEl);
        fallbackEl.textContent = '⚠️ Connection error running geographic analysis.';
    } finally {
        setButtonLoading(btn, false, '📍 Analyze Geography');
    }
}

/* ==========================================
   11. REPORTS — PDF & CLEANED DATASET
   ========================================== */

let cleanedFilename = null;

async function executeDatasetCleaning() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }

    const btn = document.getElementById('btnExecuteClean');
    const auditBox = document.getElementById('cleanAuditBox');

    const operations = {
        remove_duplicates: document.getElementById('cleanRemoveDupes').checked,
        drop_empty_columns: document.getElementById('cleanDropEmptyCols').checked,
        normalize_column_names: document.getElementById('cleanNormNames').checked,
        handle_missing: document.getElementById('cleanMissingSelect').value
    };

    setButtonLoading(btn, true, 'Cleaning Dataset...');

    try {
        const res = await apiFetch('/api/clean', { filename: currentDataset.filename, operations });

        if (!res.success) {
            auditBox.innerHTML = `<p style="color:#f87171;">⚠️ ${escapeHtml(res.error)}</p>`;
            showEl(auditBox);
            return;
        }

        cleanedFilename = res.cleaned_filename;

        let auditHtml = `
            <p><strong>✅ Cleaned Dataset Generated Successfully</strong></p>
            <p>📊 Original: <strong>${res.initial_rows.toLocaleString()} rows, ${res.initial_cols} columns</strong>
               → Cleaned: <strong>${res.final_rows.toLocaleString()} rows, ${res.final_cols} columns</strong></p>
        `;
        if (res.audit_summary && res.audit_summary.length > 0) {
            auditHtml += `<hr style="border-color:#334155; margin: 12px 0;">`;
            res.audit_summary.forEach(step => {
                auditHtml += `<p>• ${escapeHtml(step)}</p>`;
            });
        }
        auditBox.innerHTML = auditHtml;
        showEl(auditBox);

        // Show download buttons
        showEl(document.getElementById('btnDownloadCleanCSV'));
        showEl(document.getElementById('btnDownloadCleanXLSX'));

        logAnalysisAction('Dataset Cleaning', `${res.removed_rows} rows removed, ${res.removed_cols} cols removed`);
        showToast('Cleaned dataset ready for download!', 'success');

    } catch (e) {
        console.error('Clean error:', e);
        showToast('Failed to clean dataset. Please try again.', 'error');
    } finally {
        setButtonLoading(btn, false, '🧹 Generate Cleaned Copy');
    }
}

function downloadCleanedFile(fmt) {
    if (!cleanedFilename) {
        showToast('Please run cleaning first to generate the cleaned dataset.', 'error');
        return;
    }
    const link = document.createElement('a');
    link.href = `/download/cleaned/${fmt}/${cleanedFilename}`;
    link.download = `cleaned_${currentDataset.filename}.${fmt}`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    logAnalysisAction('Download Cleaned Dataset', `Format: ${fmt.toUpperCase()}`);
}

async function downloadPDFReport() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }

    // Support being called from either the Reports page or Dashboard quick buttons
    const btn = document.getElementById('btnDownloadPDF') || document.getElementById('dashBtnPDF');
    const dashBtn = document.getElementById('dashBtnPDF');
    if (btn) setButtonLoading(btn, true, 'Generating...');
    if (dashBtn && dashBtn !== btn) setButtonLoading(dashBtn, true, 'Generating...');

    try {
        const link = document.createElement('a');
        link.href = `/download/pdf/${currentDataset.filename}`;
        link.download = `${currentDataset.filename.replace(/\.[^.]+$/, '')}_report.pdf`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        logAnalysisAction('PDF Report Generated', `Dataset: ${currentDataset.filename}`);
        showToast('PDF report download started!', 'success');
    } catch (e) {
        showToast('Failed to generate PDF report.', 'error');
    } finally {
        setTimeout(() => {
            if (btn) setButtonLoading(btn, false, '📥 Download PDF Report');
            if (dashBtn && dashBtn !== btn) setButtonLoading(dashBtn, false, '📄');
        }, 2000);
    }
}

/**
 * Dashboard Quick Download: auto-generate cleaned copy then download as CSV.
 * Uses safe defaults (drop duplicates only, no aggressive row removal).
 */
async function dashboardDownloadCSV() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }
    const btn = document.getElementById('dashBtnCSV');
    setButtonLoading(btn, true, 'Preparing...');
    try {
        const res = await apiFetch('/api/clean', {
            method: 'POST',
            body: JSON.stringify({
                filename: currentDataset.filename,
                operations: { drop_duplicates: true, normalize_names: false, fill_missing: 'none' }
            })
        });
        if (!res.success) { showToast(res.error || 'Failed to prepare CSV.', 'error'); return; }
        const link = document.createElement('a');
        link.href = `/download/cleaned/csv/${res.cleaned_filename}`;
        link.download = `${currentDataset.filename.replace(/\.[^.]+$/, '')}_clean.csv`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        logAnalysisAction('Download CSV', `Dataset: ${currentDataset.filename}`);
        showToast('CSV download started!', 'success');
    } catch (e) {
        showToast('CSV download failed. Please try again.', 'error');
    } finally {
        setTimeout(() => setButtonLoading(btn, false, '📊'), 2000);
    }
}

/**
 * Dashboard Quick Download: auto-generate cleaned copy then download as XLSX.
 */
async function dashboardDownloadXLSX() {
    if (!currentDataset) { showToast('Please upload a dataset first.', 'error'); return; }
    const btn = document.getElementById('dashBtnXLSX');
    setButtonLoading(btn, true, 'Preparing...');
    try {
        const res = await apiFetch('/api/clean', {
            method: 'POST',
            body: JSON.stringify({
                filename: currentDataset.filename,
                operations: { drop_duplicates: true, normalize_names: false, fill_missing: 'none' }
            })
        });
        if (!res.success) { showToast(res.error || 'Failed to prepare XLSX.', 'error'); return; }
        const link = document.createElement('a');
        link.href = `/download/cleaned/xlsx/${res.cleaned_filename}`;
        link.download = `${currentDataset.filename.replace(/\.[^.]+$/, '')}_clean.xlsx`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        logAnalysisAction('Download XLSX', `Dataset: ${currentDataset.filename}`);
        showToast('Excel download started!', 'success');
    } catch (e) {
        showToast('Excel download failed. Please try again.', 'error');
    } finally {
        setTimeout(() => setButtonLoading(btn, false, '📗'), 2000);
    }
}


/* ==========================================
   12. ANALYSIS HISTORY
   ========================================== */

let analysisHistory = [];

function logAnalysisAction(type, summary) {
    const now = new Date();
    const timeStr = now.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
    analysisHistory.unshift({ type, summary, time: timeStr, timestamp: now.getTime() });
    if (analysisHistory.length > 50) analysisHistory = analysisHistory.slice(0, 50);
    renderHistoryView();
}

function renderHistoryView() {
    const container = document.getElementById('historyTimelineList');
    if (!container) return;

    if (analysisHistory.length === 0) {
        container.innerHTML = `<p class="subtitle" style="text-align: center; padding: 40px;">No analysis actions logged yet in this session.</p>`;
        return;
    }

    container.innerHTML = analysisHistory.map(item => `
        <div class="history-item">
            <span class="history-time">${escapeHtml(item.time)}</span>
            <div class="history-action">
                <strong>${escapeHtml(item.type)}</strong><br>
                <span style="font-size: 0.85rem; color: var(--text-secondary);">${escapeHtml(item.summary)}</span>
            </div>
            <span class="history-badge">${escapeHtml(item.type.split(' ')[0])}</span>
        </div>
    `).join('');
}

function clearAnalysisHistory() {
    analysisHistory = [];
    renderHistoryView();
    showToast('Analysis history cleared.', 'success');
}

/* ==========================================
   13. DATASET COMPARISON
   ========================================== */

let secondaryDatasetFilename = null;

async function handleSecondaryFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    const nameEl = document.getElementById('compDSBName');
    if (nameEl) nameEl.textContent = `Uploading ${file.name}...`;

    try {
        const response = await fetch('/upload/secondary', { method: 'POST', body: formData });
        const res = await response.json();

        if (!res.success) {
            if (nameEl) nameEl.textContent = `❌ Failed to load: ${res.error}`;
            showToast(res.error, 'error');
            return;
        }

        secondaryDatasetFilename = res.filename;
        if (nameEl) nameEl.textContent = `✅ ${res.original_name} (${res.rows.toLocaleString()} rows, ${res.columns} cols)`;

        const compareBtn = document.getElementById('btnRunCompare');
        if (compareBtn && currentDataset) compareBtn.disabled = false;
        showToast(`Dataset B loaded: ${res.original_name}`, 'success');

    } catch (e) {
        console.error('Secondary upload error:', e);
        if (nameEl) nameEl.textContent = `❌ Upload failed.`;
        showToast('Connection error uploading secondary dataset.', 'error');
    }
}

async function runDatasetComparison() {
    if (!currentDataset || !secondaryDatasetFilename) {
        showToast('Please load both datasets before comparing.', 'error');
        return;
    }

    const btn = document.getElementById('btnRunCompare');
    setButtonLoading(btn, true, 'Comparing Datasets...');
    hideEl(document.getElementById('compareResultsCard'));
    hideEl(document.getElementById('compareChartCard'));

    try {
        const res = await apiFetch('/api/compare', {
            filename_a: currentDataset.filename,
            filename_b: secondaryDatasetFilename
        });

        if (!res.success) {
            showToast(res.error, 'error');
            return;
        }

        // Render Structure Comparison
        const struct = res.structure;
        const qual = res.quality;
        let html = `
            <h4 style="font-size: 1rem; font-weight: 600; color: #38bdf8; margin-bottom: 12px;">📐 Structure Comparison</h4>
            <div class="schema-table-wrapper" style="margin-bottom: 20px;">
                <table class="schema-table">
                    <thead><tr><th>Metric</th><th style="color:#06b6d4;">${escapeHtml(res.dataset_a_name)}</th><th style="color:#a855f7;">${escapeHtml(res.dataset_b_name)}</th><th>Difference</th></tr></thead>
                    <tbody>
                        <tr><td>Total Rows</td><td>${struct.dataset_a.rows.toLocaleString()}</td><td>${struct.dataset_b.rows.toLocaleString()}</td>
                            <td style="color:${struct.rows_difference >= 0 ? '#10b981':'#f43f5e'}">${struct.rows_difference >= 0 ? '+' : ''}${struct.rows_difference.toLocaleString()}</td></tr>
                        <tr><td>Total Columns</td><td>${struct.dataset_a.columns}</td><td>${struct.dataset_b.columns}</td>
                            <td style="color:${struct.columns_difference >= 0 ? '#10b981':'#f43f5e'}">${struct.columns_difference >= 0 ? '+' : ''}${struct.columns_difference}</td></tr>
                        <tr><td>Missing Cells</td><td>${qual.dataset_a.missing_cells.toLocaleString()} (${qual.dataset_a.missing_pct}%)</td>
                            <td>${qual.dataset_b.missing_cells.toLocaleString()} (${qual.dataset_b.missing_pct}%)</td><td>-</td></tr>
                        <tr><td>Duplicate Rows</td><td>${qual.dataset_a.duplicates.toLocaleString()}</td><td>${qual.dataset_b.duplicates.toLocaleString()}</td><td>-</td></tr>
                        <tr><td><strong>Quality Score</strong></td><td><strong>${qual.dataset_a.health_score}% (${qual.dataset_a.grade})</strong></td>
                            <td><strong>${qual.dataset_b.health_score}% (${qual.dataset_b.grade})</strong></td>
                            <td style="color:${qual.score_difference >= 0 ? '#10b981':'#f43f5e'}">${qual.score_difference >= 0 ? '+' : ''}${qual.score_difference}%</td></tr>
                    </tbody>
                </table>
            </div>`;

        // Common Columns
        if (struct.common_columns.length > 0) {
            html += `<p style="margin-bottom: 8px; font-size: 0.88rem; color: var(--text-secondary);">
                <strong>Common Columns:</strong> ${struct.common_columns.map(c => `<span class="badge badge-all">${escapeHtml(c)}</span>`).join(' ')}
            </p>`;
        }
        if (struct.unique_to_a.length > 0) {
            html += `<p style="margin-bottom: 8px; font-size: 0.88rem; color: #06b6d4;">
                <strong>Unique to Dataset A:</strong> ${struct.unique_to_a.map(c => `<span class="badge badge-numeric">${escapeHtml(c)}</span>`).join(' ')}
            </p>`;
        }
        if (struct.unique_to_b.length > 0) {
            html += `<p style="margin-bottom: 8px; font-size: 0.88rem; color: #a855f7;">
                <strong>Unique to Dataset B:</strong> ${struct.unique_to_b.map(c => `<span class="badge badge-categorical">${escapeHtml(c)}</span>`).join(' ')}
            </p>`;
        }

        // Numeric Comparison Table
        const numComp = res.numeric_comparison || [];
        if (numComp.length > 0) {
            html += `<h4 style="font-size: 1rem; font-weight: 600; color: #38bdf8; margin: 20px 0 12px;">📊 Numeric Measures Comparison</h4>
            <div class="schema-table-wrapper">
                <table class="schema-table">
                    <thead><tr>
                        <th>Metric</th>
                        <th style="color:#06b6d4;">Mean A</th><th style="color:#a855f7;">Mean B</th>
                        <th>Δ Mean</th>
                        <th style="color:#06b6d4;">Median A</th><th style="color:#a855f7;">Median B</th>
                        <th style="color:#06b6d4;">Std A</th><th style="color:#a855f7;">Std B</th>
                    </tr></thead>
                    <tbody>`;
            numComp.forEach(row => {
                const diffClass = row.mean_diff >= 0 ? '#10b981' : '#f43f5e';
                html += `<tr>
                    <td><strong>${escapeHtml(row.column)}</strong></td>
                    <td>${row.mean_a.toLocaleString()}</td><td>${row.mean_b.toLocaleString()}</td>
                    <td style="color:${diffClass}">${row.mean_diff >= 0 ? '+' : ''}${row.mean_diff.toLocaleString()}</td>
                    <td>${row.median_a.toLocaleString()}</td><td>${row.median_b.toLocaleString()}</td>
                    <td>${row.std_a.toLocaleString()}</td><td>${row.std_b.toLocaleString()}</td>
                </tr>`;
            });
            html += `</tbody></table></div>`;
        }

        document.getElementById('compareTablesContainer').innerHTML = html;
        showEl(document.getElementById('compareResultsCard'));

        // Comparison Chart
        if (res.chart) {
            renderChart('compareChartCanvas', res.chart);
            showEl(document.getElementById('compareChartCard'));
            setTimeout(handleWindowResize, 100);
        }

        logAnalysisAction('Dataset Comparison', `${res.dataset_a_name} vs ${res.dataset_b_name}`);

    } catch (e) {
        console.error('Compare error:', e);
        showToast('Connection error running dataset comparison.', 'error');
    } finally {
        setButtonLoading(btn, false, '⚖️ Compare Datasets');
    }
}

/* ==========================================
   UTILITY FUNCTIONS
   ========================================== */

async function apiFetch(url, body) {
    const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    });
    return await res.json();
}

function renderChart(containerId, chart) {
    if (typeof Plotly === 'undefined') return;
    const el = document.getElementById(containerId);
    if (!el) return;
    Plotly.newPlot(containerId, chart.data, chart.layout, { responsive: true, displayModeBar: true });
}

function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function setHtml(id, html) {
    const el = document.getElementById(id);
    if (el) el.innerHTML = html;
}

function showEl(el) {
    if (el) el.style.display = '';
}

function hideEl(el) {
    if (el) el.style.display = 'none';
}

function setButtonLoading(btn, isLoading, label) {
    if (!btn) return;
    btn.disabled = isLoading;
    const textNode = btn.querySelector('.btn-text') || btn;
    if (textNode === btn) {
        btn.textContent = label;
    } else {
        textNode.textContent = label;
    }
}

let toastTimeout = null;
function showToast(message, type = 'info') {
    let toast = document.getElementById('globalToast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'globalToast';
        toast.style.cssText = `
            position: fixed; bottom: 24px; right: 24px; z-index: 9999;
            padding: 14px 20px; border-radius: 10px; font-size: 0.9rem; font-weight: 600;
            font-family: Inter, sans-serif; max-width: 360px;
            box-shadow: 0 8px 30px rgba(0,0,0,0.4);
            transition: opacity 0.3s ease; opacity: 0;
        `;
        document.body.appendChild(toast);
    }
    toast.style.background = type === 'error' ? 'rgba(239,68,68,0.15)' : 'rgba(16,185,129,0.15)';
    toast.style.border = `1px solid ${type === 'error' ? 'rgba(239,68,68,0.4)' : 'rgba(16,185,129,0.4)'}`;
    toast.style.color = type === 'error' ? '#fca5a5' : '#6ee7b7';
    toast.textContent = (type === 'error' ? '⚠️ ' : '✅ ') + message;
    toast.style.opacity = '1';
    if (toastTimeout) clearTimeout(toastTimeout);
    toastTimeout = setTimeout(() => { toast.style.opacity = '0'; }, 3500);
}

/* ==========================================
   END OF PHASE 2 & 4 ADDITIONS
   ========================================== */