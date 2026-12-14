/**
 * Rural Management System - Admin Analytics & Visual Charts (Chart.js)
 */

function initAdminCharts(categoryData, statusData) {
    // 1. Status Overview Chart (Doughnut Chart)
    const statusCtx = document.getElementById('statusChart');
    if (statusCtx && statusData) {
        new Chart(statusCtx, {
            type: 'doughnut',
            data: {
                labels: Object.keys(statusData),
                datasets: [{
                    data: Object.values(statusData),
                    backgroundColor: [
                        '#F59E0B', // Pending (Amber)
                        '#3B82F6', // Under Review (Blue)
                        '#6366F1', // In Progress (Indigo)
                        '#10B981', // Resolved (Emerald)
                        '#EF4444'  // Rejected (Rose)
                    ],
                    borderWidth: 2,
                    borderColor: '#FFFFFF',
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            boxWidth: 12,
                            padding: 16,
                            font: { family: "'Inter', sans-serif", size: 12 }
                        }
                    }
                },
                cutout: '70%'
            }
        });
    }

    // 2. Category Distribution Chart (Horizontal or Vertical Bar Chart)
    const categoryCtx = document.getElementById('categoryChart');
    if (categoryCtx && categoryData) {
        new Chart(categoryCtx, {
            type: 'bar',
            data: {
                labels: Object.keys(categoryData),
                datasets: [{
                    label: 'Complaints',
                    data: Object.values(categoryData),
                    backgroundColor: '#1E3A8A',
                    borderRadius: 6,
                    maxBarThickness: 32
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
                        ticks: {
                            stepSize: 1,
                            font: { family: "'Inter', sans-serif" }
                        },
                        grid: {
                            color: '#F1F5F9'
                        }
                    },
                    x: {
                        ticks: {
                            font: { family: "'Inter', sans-serif", size: 11 },
                            maxRotation: 35,
                            minRotation: 20
                        },
                        grid: {
                            display: false
                        }
                    }
                }
            }
        });
    }
}
