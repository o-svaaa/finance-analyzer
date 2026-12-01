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
