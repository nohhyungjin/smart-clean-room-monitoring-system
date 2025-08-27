// 전역 변수
const socket = io();
let realtimeMode = true;
let sensorChart;

// EWMA 설정 및 유틸리티
const EWMA_ALPHA = 0.3; // 0~1 사이, 클수록 최근값에 민감
function computeEwma(values, alpha) {
  const out = [];
  let prev;
  for (let i = 0; i < values.length; i++) {
    const x = values[i];
    if (prev === undefined) {
      prev = x;
    } else {
      prev = alpha * x + (1 - alpha) * prev;
    }
    out.push(prev);
  }
  return out;
}

// 차트 초기화
function initChart() {
  const ctx = document.getElementById("sensorChart").getContext("2d");

  if (sensorChart) {
    sensorChart.destroy();
  }

  sensorChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "CO₂ (ppm)",
          data: [],
          borderColor: "#ff6b6b",
          backgroundColor: "rgba(255, 107, 107, 0.1)",
          tension: 0.4,
          yAxisID: "y",
        },
        {
          label: "온도 (°C)",
          data: [],
          borderColor: "#4ecdc4",
          backgroundColor: "rgba(78, 205, 196, 0.1)",
          tension: 0.4,
          yAxisID: "y1",
        },
        {
          label: "습도 (%)",
          data: [],
          borderColor: "#45b7d1",
          backgroundColor: "rgba(69, 183, 209, 0.1)",
          tension: 0.4,
          yAxisID: "y1",
        },
        {
          label: "PM2.5 (μg/m³)",
          data: [],
          borderColor: "#96ceb4",
          backgroundColor: "rgba(150, 206, 180, 0.1)",
          tension: 0.4,
          yAxisID: "y2",
        },
        {
          label: "CO₂ EWMA (ppm)",
          data: [],
          borderColor: "#c44569",
          backgroundColor: "rgba(0,0,0,0)",
          borderDash: [6, 4],
          pointRadius: 0,
          tension: 0.2,
          yAxisID: "y",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: "index",
        intersect: false,
      },
      animation: {
        duration: 0,
      },
      scales: {
        x: {
          display: true,
          title: {
            display: true,
            text: "시간",
          },
        },
        y: {
          type: "linear",
          display: true,
          position: "left",
          title: {
            display: true,
            text: "CO₂ (ppm)",
          },
          min: 300,
          max: 700,
        },
        y1: {
          type: "linear",
          display: true,
          position: "right",
          title: {
            display: true,
            text: "온도/습도",
          },
          grid: {
            drawOnChartArea: false,
          },
          min: 0,
          max: 100,
        },
        y2: {
          type: "linear",
          display: false,
          position: "right",
          min: 0,
          max: 50,
        },
      },
      plugins: {
        legend: {
          display: true,
          position: "top",
        },
      },
    },
  });
}

// 센서 데이터 업데이트
function updateSensorDisplay(data) {
  // 센서 값 업데이트
  document.getElementById("co2Value").textContent = data.co2_ppm || '--';
  document.getElementById("tempValue").textContent = data.temperature || '--';
  document.getElementById("humidityValue").textContent = data.humidity || '--';
  document.getElementById("pm25Value").textContent = data.pm2_5 || '--';
  document.getElementById("pressureValue").textContent = data.pressure || '--';
  document.getElementById("altitudeValue").textContent = data.altitude || '--';

  // 상태 업데이트
  if (data.co2_ppm) updateSensorStatus("co2Status", data.co2_ppm, 500, "CO₂");
  if (data.temperature) updateSensorStatus("tempStatus", data.temperature, [20, 25], "온도");
  if (data.humidity) updateSensorStatus("humidityStatus", data.humidity, [40, 60], "습도");
  if (data.pm2_5) updateSensorStatus("pm25Status", data.pm2_5, 35, "PM2.5");
  if (data.pressure) updateSensorStatus("pressureStatus", data.pressure, [1000, 1030], "기압");

  // 시스템 상태 업데이트
  const statusDot = document.getElementById("statusDot");
  const systemStatus = document.getElementById("systemStatus");

  if (data.status === "normal") {
    statusDot.className = "status-dot status-normal";
    systemStatus.textContent = "시스템 상태: 정상";
  } else {
    statusDot.className = "status-dot status-warning";
    systemStatus.textContent = "시스템 상태: 경고";
  }

  // 마지막 업데이트 시간
  if (data.timestamp) {
    document.getElementById("lastUpdate").textContent = `마지막 업데이트: ${data.timestamp}`;
  }

  // 알림 업데이트
  updateAlerts(data.alerts || []);
}

function updateSensorStatus(elementId, value, threshold, name) {
  const element = document.getElementById(elementId);
  let status = "status-ok";
  let text = "정상";

  if (Array.isArray(threshold)) {
    if (value < threshold[0] || value > threshold[1]) {
      status = "status-warn";
      text = "범위 초과";
    }
  } else {
    if (value > threshold) {
      status = "status-warn";
      text = "기준 초과";
    }
  }

  element.className = `sensor-status ${status}`;
  element.textContent = text;
}

function updateAlerts(alerts) {
  const alertsList = document.getElementById("alertsList");

  // alerts가 없거나 배열이 아니거나 비어있으면
  if (!alerts || !Array.isArray(alerts) || alerts.length === 0) {
    alertsList.innerHTML =
      '<div style="text-align: center; color: #666; padding: 20px;">현재 알림이 없습니다</div>';
    return;
  }

  alertsList.innerHTML = alerts
    .map(
      (alert) => `
            <div class="alert-item">
                <div class="alert-icon">⚠️</div>
                <div class="alert-message">${alert}</div>
            </div>
        `
    )
    .join("");
}

function updateChart(data) {
  if (!sensorChart) {
    console.error("차트가 초기화되지 않았습니다");
    return;
  }

  if (!data.timestamp) return;

  const time = data.timestamp.split(" ")[1]?.substr(0, 5) || new Date().toTimeString().substr(0, 5);

  if (sensorChart.data.labels.length >= 20) {
    sensorChart.data.labels.shift();
    sensorChart.data.datasets.forEach((dataset) => {
      dataset.data.shift();
    });
  }

  sensorChart.data.labels.push(time);
  sensorChart.data.datasets[0].data.push(data.co2_ppm || 0);
  sensorChart.data.datasets[1].data.push(data.temperature || 0);
  sensorChart.data.datasets[2].data.push(data.humidity || 0);
  sensorChart.data.datasets[3].data.push(data.pm2_5 || 0);

  // EWMA 업데이트 (dataset[4])
  const co2Data = sensorChart.data.datasets[0].data;
  const ewmaData = sensorChart.data.datasets[4].data;
  const lastEwma = ewmaData.length > 0 ? ewmaData[ewmaData.length - 1] : undefined;
  const x = co2Data[co2Data.length - 1];
  const newEwma = lastEwma === undefined ? x : (EWMA_ALPHA * x + (1 - EWMA_ALPHA) * lastEwma);
  ewmaData.push(newEwma);

  sensorChart.update("none");
}

function updateDataTable(data) {
  const tableBody = document.getElementById("dataTableBody");
  const newRow = `
            <tr>
                <td>${data.timestamp || '--'}</td>
                <td>${data.co2_ppm || '--'}</td>
                <td>${data.temperature || '--'}</td>
                <td>${data.humidity || '--'}</td>
                <td>${data.pm2_5 || '--'}</td>
                <td>${data.pressure || '--'}</td>
                <td><span class="sensor-status ${
                  data.status === "normal" ? "status-ok" : "status-warn"
                }">${data.status === "normal" ? "정상" : "경고"}</span></td>
            </tr>
        `;

  tableBody.insertAdjacentHTML("afterbegin", newRow);

  const rows = tableBody.querySelectorAll("tr");
  if (rows.length > 10) {
    tableBody.removeChild(rows[rows.length - 1]);
  }
}

// API 함수들
async function fetchLatestData() {
  try {
    const response = await fetch("/api/latest");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    const data = await response.json();
    if (data) {
      updateSensorDisplay(data);
      updateChart(data);
      updateDataTable(data);
    }
  } catch (error) {
    console.error("데이터 가져오기 오류:", error);
    // 시스템 상태를 오류로 표시
    document.getElementById("systemStatus").textContent = "시스템 상태: 연결 오류";
    document.getElementById("statusDot").className = "status-dot status-error";
  }
}

async function fetchRecentData() {
  try {
    const response = await fetch("/api/recent?hours=2");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    const data = await response.json();
    if (data && Array.isArray(data) && data.length > 0) {
      sensorChart.data.labels = [];
      sensorChart.data.datasets.forEach((dataset) => {
        dataset.data = [];
      });

      const recentData = data.slice(0, 20).reverse();
      recentData.forEach((item) => {
        sensorChart.data.labels.push(item.timestamp || '');
        sensorChart.data.datasets[0].data.push(item.co2_ppm || 0);
        sensorChart.data.datasets[1].data.push(item.temperature || 0);
        sensorChart.data.datasets[2].data.push(item.humidity || 0);
        sensorChart.data.datasets[3].data.push(item.pm2_5 || 0);
      });

      // CO₂ EWMA 계산 및 반영
      const ewma = computeEwma(sensorChart.data.datasets[0].data, EWMA_ALPHA);
      sensorChart.data.datasets[4].data = ewma;

      sensorChart.update("none");

      const tableBody = document.getElementById("dataTableBody");
      tableBody.innerHTML = data
        .slice(0, 10)
        .map(
          (item) => `
                    <tr>
                        <td>${item.timestamp || '--'}</td>
                        <td>${item.co2_ppm || '--'}</td>
                        <td>${item.temperature || '--'}</td>
                        <td>${item.humidity || '--'}</td>
                        <td>${item.pm2_5 || '--'}</td>
                        <td>${item.pressure || '--'}</td>
                        <td><span class="sensor-status status-ok">정상</span></td>
                    </tr>
                `
        )
        .join("");
    }
  } catch (error) {
    console.error("최근 데이터 가져오기 오류:", error);
  }
}

// 컨트롤 함수들
function refreshData() {
  fetchLatestData();
  fetchRecentData();
}

function toggleRealtime() {
  realtimeMode = !realtimeMode;
  const button = document.getElementById("realtimeBtn");
  if (realtimeMode) {
    button.textContent = "⏸️ 실시간 모드";
    button.style.background =
      "linear-gradient(135deg, #667eea 0%, #764ba2 100%)";
  } else {
    button.textContent = "▶️ 일시 정지";
    button.style.background =
      "linear-gradient(135deg, #f093fb 0%, #f5576c 100%)";
  }
}

function exportData() {
  fetch("/api/recent?hours=24")
    .then((response) => response.json())
    .then((data) => {
      let csv =
        "Timestamp,CO2(ppm),Temperature(°C),Humidity(%),PM2.5(μg/m³),Pressure(hPa)\n";
      data.forEach((row) => {
        csv += `${row.timestamp},${row.co2_ppm},${row.temperature},${row.humidity},${row.pm2_5},${row.pressure}\n`;
      });

      const blob = new Blob([csv], { type: "text/csv" });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cleanroom_sensor_data_${
        new Date().toISOString().split("T")[0]
      }.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
    })
    .catch((error) => {
      console.error("데이터 내보내기 오류:", error);
      alert("데이터 내보내기에 실패했습니다.");
    });
}

// 기간별 조회 함수
async function loadRangeData() {
  const start = document.getElementById("startDate").value;
  const end = document.getElementById("endDate").value;

  if (!start || !end) {
    alert("시작과 종료 날짜를 모두 선택하세요.");
    return;
  }

  try {
    const response = await fetch(
      `/api/range?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`
    );
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    
    const result = await response.json();

    if (!result.success) {
      alert("데이터를 불러오지 못했습니다: " + (result.error || "알 수 없는 오류"));
      return;
    }

    if (!result.data || result.data.length === 0) {
      alert("해당 기간에 데이터가 없습니다.");
      return;
    }

    // 차트 업데이트
    sensorChart.data.labels = [];
    sensorChart.data.datasets.forEach((dataset) => {
      dataset.data = [];
    });

    result.data.forEach((item) => {
      const time = item.timestamp ? item.timestamp.split(" ")[1]?.substr(0, 5) : '';
      sensorChart.data.labels.push(time);
      sensorChart.data.datasets[0].data.push(item.co2_ppm || 0);
      sensorChart.data.datasets[1].data.push(item.temperature || 0);
      sensorChart.data.datasets[2].data.push(item.humidity || 0);
      sensorChart.data.datasets[3].data.push(item.pm2_5 || 0);
    });

    // CO₂ EWMA 계산 및 반영
    const ewma = computeEwma(sensorChart.data.datasets[0].data, EWMA_ALPHA);
    sensorChart.data.datasets[4].data = ewma;

    sensorChart.update();

    // 테이블 업데이트
    const tableBody = document.getElementById("dataTableBody");
    tableBody.innerHTML = result.data
      .slice(0, 20) // 최대 20개만 표시
      .map(
        (item) => `
            <tr>
                <td>${item.timestamp || '--'}</td>
                <td>${item.co2_ppm || '--'}</td>
                <td>${item.temperature || '--'}</td>
                <td>${item.humidity || '--'}</td>
                <td>${item.pm2_5 || '--'}</td>
                <td>${item.pressure || '--'}</td>
                <td><span class="sensor-status ${item.status === "normal" ? "status-ok" : "status-warn"}">${item.status === "normal" ? "정상" : "경고"}</span></td>
            </tr>
          `
      )
      .join("");

    alert(`기간별 데이터 로드 완료! ${result.data.length}개 레코드를 가져왔습니다.`);

  } catch (error) {
    console.error("기간별 데이터 로드 오류:", error);
    alert("데이터를 불러오는 중 오류가 발생했습니다: " + error.message);
  }
}

// 소켓 이벤트 핸들러
socket.on("connect", function () {
  console.log("서버에 연결됨");
  socket.emit("request_data");
});

socket.on("new_sensor_data", function (data) {
  if (realtimeMode && data) {
    updateSensorDisplay(data);
    updateChart(data);
    updateDataTable(data);
  }
});

socket.on("disconnect", function () {
  console.log("서버 연결 해제됨");
  document.getElementById("systemStatus").textContent = "시스템 상태: 연결 끊김";
  document.getElementById("statusDot").className = "status-dot status-error";
});

// 윈도우 리사이즈 처리
window.addEventListener("resize", function () {
  if (sensorChart) {
    sensorChart.resize();
  }
});

// 페이지 로드 시 초기화
window.addEventListener("load", function () {
  // 대시보드 로드 시간 표시
  document.getElementById("dashboardTimestamp").textContent = `대시보드 로드 시간: ${new Date().toLocaleString("ko-KR")}`;

  // 차트 초기화
  setTimeout(() => {
    initChart();
    
    // 초기 데이터 로드
    fetchLatestData();
    fetchRecentData();
  }, 100);

  // 주기적 데이터 업데이트 (30초마다)
  setInterval(() => {
    if (realtimeMode) {
      fetchLatestData();
    }
  }, 30000);
});

// 키보드 단축키
document.addEventListener("keydown", function (e) {
  if (e.ctrlKey || e.metaKey) {
    switch (e.key) {
      case "r":
        e.preventDefault();
        refreshData();
        break;
      case " ":
        e.preventDefault();
        toggleRealtime();
        break;
      case "s":
        e.preventDefault();
        exportData();
        break;
    }
  }
});