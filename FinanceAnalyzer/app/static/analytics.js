const data = JSON.parse(document.getElementById("expense-data").textContent);
new Chart(document.getElementById("expenses"), {
  type: "pie",
  data: {
    labels: data.map(item => item.category),
    datasets: [{
      data: data.map(item => item.amount),
      backgroundColor: ["#265f50", "#c88449", "#5289a1", "#87709f", "#9d704b", "#6c945e",
        "#cb6570", "#518b82", "#9b882f", "#6379bd", "#566173"]
    }]
  },
  options: {
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: context => new Intl.NumberFormat("ru-RU", { style: "currency", currency: "RUB" })
            .format(context.raw)
        }
      }
    }
  }
});

const timelineCanvas = document.getElementById("timeline");
if (timelineCanvas) {
  const timeline = JSON.parse(document.getElementById("timeline-data").textContent);
  const container = document.getElementById("timeline-chart");
  container.hidden = false;
  const chart = new Chart(timelineCanvas, {
    type: "bar",
    data: {
      labels: timeline.map(item => item.label),
      datasets: [{ label: "Расходы, ₽", data: timeline.map(item => item.amount), backgroundColor: "#265f50" }]
    },
    options: {
      maintainAspectRatio: false,
      scales: { y: { beginAtZero: true } },
      plugins: { legend: { display: false } }
    }
  });
  if (chart.ctx) {
    document.getElementById("timeline-table").open = false;
  } else {
    container.hidden = true;
  }
}
