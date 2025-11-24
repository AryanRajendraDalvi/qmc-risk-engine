document.getElementById('addTickerBtn').addEventListener('click', function () {
    const container = document.getElementById('tickers-container');
    const div = document.createElement('div');
    div.className = 'ticker-row';
    div.innerHTML = `
                <input type="text" placeholder="Ticker (e.g. AAPL)" class="ticker-input" required>
                <input type="number" placeholder="Quantity" class="quantity-input" value="10" step="1" required>
                <button type="button" class="remove-ticker" onclick="removeTicker(this)">×</button>
            `;
    container.appendChild(div);
});

function removeTicker(btn) {
    const row = btn.parentElement;
    if (document.querySelectorAll('.ticker-row').length > 1) {
        row.remove();
    }
}

document.getElementById('simulationForm').addEventListener('submit', async function (e) {
    e.preventDefault();
    alert('Form submitted!'); // Debug

    const loading = document.getElementById('loading');
    const results = document.getElementById('resultsSection');

    loading.classList.remove('hidden');
    results.classList.add('hidden');

    // Gather data
    const horizon = document.getElementById('horizon').value;

    const tickers = [];
    const quantities = [];

    document.querySelectorAll('.ticker-row').forEach(row => {
        const ticker = row.querySelector('.ticker-input').value.toUpperCase();
        const quantity = parseFloat(row.querySelector('.quantity-input').value);
        if (ticker && !isNaN(quantity)) {
            tickers.push(ticker);
            quantities.push(quantity);
        }
    });

    try {
        alert('Sending request...'); // Debug
        const response = await fetch('/api/simulate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                tickers: tickers,
                quantities: quantities,
                horizon: horizon
            })
        });

        const data = await response.json();
        alert('Data received!'); // Debug

        if (data.error) {
            alert('Error: ' + data.error);
            return;
        }

        displayResults(data);

    } catch (error) {
        console.error('Error:', error);
        alert('An error occurred: ' + error.message);
    } finally {
        loading.classList.add('hidden');
    }
});

let pnlChartInstance = null;
let pathsChartInstance = null;
let allocationChartInstance = null;

function displayResults(data) {
    const results = document.getElementById('resultsSection');
    results.classList.remove('hidden');

    const currency = document.getElementById('currency').value;
    const currencyMap = {
        'USD': 'USD', 'EUR': 'EUR', 'GBP': 'GBP', 'JPY': 'JPY', 'INR': 'INR'
    };
    const currencyCode = currencyMap[currency] || 'USD';

    // Format currency
    const formatter = new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: currencyCode,
        maximumFractionDigits: 0
    });

    document.getElementById('varValue').textContent = formatter.format(data.var_95);
    document.getElementById('cvarValue').textContent = formatter.format(data.cvar_95);

    // --- P&L Histogram ---
    const ctxPnl = document.getElementById('pnlChart').getContext('2d');
    if (pnlChartInstance) pnlChartInstance.destroy();

    const pnl = data.pnl_data;
    const binCount = 50;
    const min = Math.min(...pnl);
    const max = Math.max(...pnl);
    const step = (max - min) / binCount;

    const bins = new Array(binCount).fill(0);
    const labels = new Array(binCount).fill(0);

    pnl.forEach(val => {
        const index = Math.min(Math.floor((val - min) / step), binCount - 1);
        bins[index]++;
    });

    for (let i = 0; i < binCount; i++) {
        labels[i] = (min + i * step).toFixed(0);
    }

    pnlChartInstance = new Chart(ctxPnl, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Frequency',
                data: bins,
                backgroundColor: 'rgba(59, 130, 246, 0.5)',
                borderColor: 'rgba(59, 130, 246, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                title: { display: true, text: 'P&L Distribution', color: '#e2e8f0' }
            },
            scales: {
                x: { grid: { color: 'rgba(255, 255, 255, 0.1)' }, ticks: { color: '#94a3b8' } },
                y: { grid: { color: 'rgba(255, 255, 255, 0.1)' }, ticks: { color: '#94a3b8' } }
            }
        }
    });

    // --- Simulation Paths Chart ---
    const ctxPaths = document.getElementById('pathsChart').getContext('2d');
    if (pathsChartInstance) pathsChartInstance.destroy();

    const pathsData = data.simulation_paths; // List of lists
    const horizon = data.horizon;
    const pathLabels = Array.from({ length: horizon + 1 }, (_, i) => i);

    const pathDatasets = pathsData.map((path, index) => ({
        label: `Sim ${index}`,
        data: path,
        borderColor: 'rgba(16, 185, 129, 0.3)', // Greenish transparent
        borderWidth: 1,
        pointRadius: 0,
        fill: false
    }));

    pathsChartInstance = new Chart(ctxPaths, {
        type: 'line',
        data: {
            labels: pathLabels,
            datasets: pathDatasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                title: { display: true, text: 'Simulation Paths (First 100)', color: '#e2e8f0' }
            },
            scales: {
                x: { grid: { color: 'rgba(255, 255, 255, 0.1)' }, ticks: { color: '#94a3b8' }, title: { display: true, text: 'Days' } },
                y: { grid: { color: 'rgba(255, 255, 255, 0.1)' }, ticks: { color: '#94a3b8' } }
            }
        }
    });

    // --- Asset Allocation Pie Chart ---
    const ctxAlloc = document.getElementById('allocationChart').getContext('2d');
    if (allocationChartInstance) allocationChartInstance.destroy();

    const tickers = data.tickers;
    const weights = data.weights;

    allocationChartInstance = new Chart(ctxAlloc, {
        type: 'doughnut',
        data: {
            labels: tickers,
            datasets: [{
                data: weights,
                backgroundColor: [
                    '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899'
                ],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'right', labels: { color: '#e2e8f0' } },
                title: { display: true, text: 'Asset Allocation', color: '#e2e8f0' }
            }
        }
    });

    // --- Portfolio Statistics Table ---
    const statsTable = document.getElementById('statsTable');
    const stats = data.stats;
    statsTable.innerHTML = `
            <tr><th>Metric</th><th>Value</th></tr>
            <tr><td>Expected Annual Return</td><td>${(stats.expected_return * 100).toFixed(2)}%</td></tr>
            <tr><td>Annual Volatility</td><td>${(stats.volatility * 100).toFixed(2)}%</td></tr>
            <tr><td>Sharpe Ratio</td><td>${stats.sharpe_ratio.toFixed(2)}</td></tr>
        `;

    // --- Correlation Matrix Table ---
    const corrTable = document.getElementById('correlationTable');
    const corrMatrix = data.correlation_matrix;

    let corrHtml = '<tr><th></th>';
    tickers.forEach(t => corrHtml += `<th>${t}</th>`);
    corrHtml += '</tr>';

    corrMatrix.forEach((row, i) => {
        corrHtml += `<tr><th>${tickers[i]}</th>`;
        row.forEach(val => {
            const color = val > 0 ? `rgba(16, 185, 129, ${val})` : `rgba(239, 68, 68, ${Math.abs(val)})`;
            corrHtml += `<td style="background: ${color}; color: white;">${val.toFixed(2)}</td>`;
        });
        corrHtml += '</tr>';
    });

    corrTable.innerHTML = corrHtml;
}

// --- Market Data Fetching ---
async function fetchMarketData() {
    const tickerContainer = document.getElementById('marketTicker');
    try {
        const response = await fetch('/api/market-data');
        const data = await response.json();

        if (data.error) {
            tickerContainer.innerHTML = '<p>Error loading market data.</p>';
            return;
        }

        if (data.length === 0) {
            tickerContainer.innerHTML = '<p>No market data available.</p>';
            return;
        }

        let html = '<div class="ticker-content">';
        // Duplicate data for seamless scrolling
        const displayData = [...data, ...data];

        displayData.forEach(item => {
            const changeClass = item.change >= 0 ? 'positive' : 'negative';
            const sign = item.change >= 0 ? '+' : '';
            html += `
                <div class="ticker-item">
                    <span class="ticker-symbol">${item.ticker}</span>
                    <span class="ticker-price">₹${item.price.toFixed(2)}</span>
                    <span class="ticker-change ${changeClass}">${sign}${item.change.toFixed(2)} (${sign}${item.change_pct.toFixed(2)}%)</span>
                </div>
            `;
        });
        html += '</div>';
        tickerContainer.innerHTML = html;

    } catch (error) {
        console.error('Error fetching market data:', error);
        tickerContainer.innerHTML = '<p>Failed to load market data.</p>';
    }
}

// Fetch market data on load
document.addEventListener('DOMContentLoaded', fetchMarketData);
