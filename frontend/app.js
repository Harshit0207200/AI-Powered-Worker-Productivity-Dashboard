// Configuration
const API_BASE_URL = 'https://ai-powered-worker-productivity-dashboard-cmov.onrender.com/api/v1';

// State
let currentData = {
    workers: [],
    workstations: [],
    factory: null
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    loadData();

    // Auto-refresh every 30 seconds
    setInterval(loadData, 30000);
});

// Event Listeners
function setupEventListeners() {
    document.getElementById('refresh-btn').addEventListener('click', loadData);
    document.getElementById('worker-filter').addEventListener('change', renderWorkers);
    document.getElementById('confidence-filter').addEventListener('change', loadData);
}

// Load all data from API
async function loadData() {
    try {
        const now = new Date();
        const endTime = now.toISOString();
        const startTime = new Date(now - 7 * 24 * 60 * 60 * 1000).toISOString(); // Last 7 days

        const minConfidence = parseFloat(document.getElementById('confidence-filter').value) || 0;

        // Parallel API calls
        const [workersRes, workstationsRes, factoryRes] = await Promise.all([
            fetch(`${API_BASE_URL}/metrics/workers?start_time=${startTime}&end_time=${endTime}&min_confidence=${minConfidence}`),
            fetch(`${API_BASE_URL}/metrics/workstations?start_time=${startTime}&end_time=${endTime}&min_confidence=${minConfidence}`),
            fetch(`${API_BASE_URL}/metrics/factory?start_time=${startTime}&end_time=${endTime}&min_confidence=${minConfidence}`)
        ]);

        if (!workersRes.ok || !workstationsRes.ok || !factoryRes.ok) {
            throw new Error('API request failed');
        }

        currentData.workers = await workersRes.json();
        currentData.workstations = await workstationsRes.json();
        currentData.factory = await factoryRes.json();

        renderAll();
        updateLastRefresh();
    } catch (error) {
        console.error('Failed to load data:', error);
        showError('Failed to load data. Make sure backend is running at http://localhost:8000');
    }
}

// Render all sections
function renderAll() {
    renderFactory();
    renderWorkers();
    renderWorkstations();
    populateWorkerFilter();
}

// Render factory overview
function renderFactory() {
    const factory = currentData.factory;
    if (!factory) return;

    document.getElementById('factory-productive-time').textContent =
        factory.total_productive_time_hours.toFixed(1);
    document.getElementById('factory-units').textContent =
        factory.total_units_produced.toLocaleString();
    document.getElementById('factory-utilization').textContent =
        factory.avg_worker_utilization_percent.toFixed(1);
    document.getElementById('factory-throughput').textContent =
        factory.avg_throughput_rate.toFixed(2);
}

// Render workers table
function renderWorkers() {
    const filter = document.getElementById('worker-filter').value;
    const workers = filter ?
        currentData.workers.filter(w => w.worker_id === filter) :
        currentData.workers;

    const tbody = document.querySelector('#workers-table tbody');

    if (workers.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="loading">No data available</td></tr>';
        return;
    }

    tbody.innerHTML = workers.map(worker => `
        <tr>
            <td><strong>${worker.worker_id}</strong></td>
            <td>${worker.worker_name}</td>
            <td>${(worker.active_time_seconds / 3600).toFixed(1)}</td>
            <td>${(worker.idle_time_seconds / 3600).toFixed(1)}</td>
            <td><span class="${getUtilizationClass(worker.utilization_percent)}">
                ${worker.utilization_percent.toFixed(1)}%
            </span></td>
            <td>${worker.units_produced}</td>
            <td>${worker.units_per_hour.toFixed(2)}</td>
        </tr>
    `).join('');
}

// Render workstations table
function renderWorkstations() {
    const workstations = currentData.workstations;
    const tbody = document.querySelector('#workstations-table tbody');

    if (workstations.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="loading">No data available</td></tr>';
        return;
    }

    tbody.innerHTML = workstations.map(station => `
        <tr>
            <td><strong>${station.workstation_id}</strong></td>
            <td>${station.workstation_name}</td>
            <td>${(station.occupancy_seconds / 3600).toFixed(1)}</td>
            <td><span class="${getUtilizationClass(station.utilization_percent)}">
                ${station.utilization_percent.toFixed(1)}%
            </span></td>
            <td>${station.throughput}</td>
            <td>${station.throughput_rate.toFixed(2)}</td>
        </tr>
    `).join('');
}

// Populate worker filter dropdown
function populateWorkerFilter() {
    const select = document.getElementById('worker-filter');
    const currentValue = select.value;

    const options = ['<option value="">All Workers</option>'];
    currentData.workers.forEach(worker => {
        options.push(`<option value="${worker.worker_id}">${worker.worker_id} - ${worker.worker_name}</option>`);
    });

    select.innerHTML = options.join('');
    select.value = currentValue;
}

// Utility: Get utilization class for color coding
function getUtilizationClass(percent) {
    if (percent >= 70) return 'util-high';
    if (percent >= 40) return 'util-medium';
    return 'util-low';
}

// Update last refresh timestamp
function updateLastRefresh() {
    const now = new Date();
    document.getElementById('last-update').textContent =
        `Last updated: ${now.toLocaleTimeString()}`;
}

// Show error message
function showError(message) {
    alert(message); // Simple error handling for demo
}
