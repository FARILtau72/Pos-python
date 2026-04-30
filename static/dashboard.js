// ==================== Dashboard Analytics ====================

let statsChart = null;
let revenueChart = null;

async function loadDashboardData() {
    await loadStats();
    await loadChartData();
    await loadRecentTransactions();
    await loadTopProducts();
}

async function loadStats() {
    try {
        const stats = await fetchAPI('/api/analytics/summary');
        
        animateCounter('stat-today-sales', stats.today_sales);
        animateCounter('stat-today-revenue', stats.today_revenue, true);
        animateCounter('stat-total-products', stats.total_products);
        animateCounter('stat-total-revenue', stats.total_revenue, true);
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

function animateCounter(elementId, value, isCurrency = false) {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    const duration = 1000;
    const start = 0;
    const end = value;
    const startTime = performance.now();
    
    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        // Easing function
        const easeOutQuart = 1 - Math.pow(1 - progress, 4);
        
        const current = start + (end - start) * easeOutQuart;
        
        if (isCurrency) {
            element.textContent = formatCurrency(current);
        } else {
            element.textContent = Math.floor(current).toLocaleString();
        }
        
        if (progress < 1) {
            requestAnimationFrame(update);
        }
    }
    
    requestAnimationFrame(update);
}

async function loadChartData() {
    try {
        const chartData = await fetchAPI('/api/analytics/chart?days=7');
        renderCharts(chartData);
    } catch (error) {
        console.error('Error loading chart data:', error);
    }
}

function renderCharts(chartData) {
    // Prepare data
    const labels = chartData.map(d => {
        const date = new Date(d.date);
        return date.toLocaleDateString('id-ID', { month: 'short', day: 'numeric' });
    });
    const salesData = chartData.map(d => d.count);
    const revenueData = chartData.map(d => parseFloat(d.revenue));
    
    // Sales Chart
    const salesCtx = document.getElementById('sales-chart');
    if (salesCtx) {
        if (statsChart) statsChart.destroy();
        
        statsChart = new Chart(salesCtx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Transactions',
                    data: salesData,
                    borderColor: '#00d4ff',
                    backgroundColor: 'rgba(0, 212, 255, 0.1)',
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: '#00d4ff',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 2,
                    pointRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)'
                        },
                        ticks: {
                            color: '#a0a0b0'
                        }
                    },
                    x: {
                        grid: {
                            display: false
                        },
                        ticks: {
                            color: '#a0a0b0'
                        }
                    }
                }
            }
        });
    }
    
    // Revenue Chart
    const revenueCtx = document.getElementById('revenue-chart');
    if (revenueCtx) {
        if (revenueChart) revenueChart.destroy();
        
        revenueChart = new Chart(revenueCtx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Revenue',
                    data: revenueData,
                    backgroundColor: 'rgba(124, 58, 237, 0.8)',
                    borderColor: '#7c3aed',
                    borderWidth: 1,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: {
                            color: 'rgba(255, 255, 255, 0.05)'
                        },
                        ticks: {
                            color: '#a0a0b0',
                            callback: function(value) {
                                return formatCurrency(value).replace('Rp', '');
                            }
                        }
                    },
                    x: {
                        grid: {
                            display: false
                        },
                        ticks: {
                            color: '#a0a0b0'
                        }
                    }
                }
            }
        });
    }
}

async function loadRecentTransactions() {
    try {
        const transactions = await fetchAPI('/api/transactions?limit=5');
        renderRecentTransactions(transactions);
    } catch (error) {
        console.error('Error loading recent transactions:', error);
    }
}

function renderRecentTransactions(transactions) {
    const container = document.getElementById('recent-transactions');
    if (!container) return;
    
    if (transactions.length === 0) {
        container.innerHTML = '<p class="text-muted text-center">No transactions yet</p>';
        return;
    }
    
    container.innerHTML = transactions.slice(0, 5).map(t => `
        <div class="flex justify-between items-center py-2 border-bottom" style="border-bottom: 1px solid var(--border-color);">
            <div>
                <div class="font-weight-600">${t.invoice_number}</div>
                <small class="text-muted">${formatDate(t.created_at)} • ${t.cashier_name}</small>
            </div>
            <div class="text-gradient font-weight-700">${formatCurrency(t.total_amount)}</div>
        </div>
    `).join('');
}

async function loadTopProducts() {
    try {
        const products = await fetchAPI('/api/products?limit=5');
        renderTopProducts(products);
    } catch (error) {
        console.error('Error loading top products:', error);
    }
}

function renderTopProducts(products) {
    const container = document.getElementById('top-products');
    if (!container) return;
    
    if (products.length === 0) {
        container.innerHTML = '<p class="text-muted text-center">No products yet</p>';
        return;
    }
    
    // Sort by stock (as proxy for popularity in this demo)
    const sorted = products.sort((a, b) => b.stock - a.stock).slice(0, 5);
    
    container.innerHTML = sorted.map((p, index) => `
        <div class="flex items-center gap-2 py-2">
            <div class="stat-icon" style="width: 32px; height: 32px; font-size: 0.75rem;">${index + 1}</div>
            <div class="flex-1">
                <div class="font-weight-500">${p.name}</div>
                <small class="text-muted">Stock: ${p.stock}</small>
            </div>
            <div class="text-gradient">${formatCurrency(p.sell_price)}</div>
        </div>
    `).join('');
}

// Initialize dashboard on load
onDOMReady(() => {
    loadDashboardData();
});
