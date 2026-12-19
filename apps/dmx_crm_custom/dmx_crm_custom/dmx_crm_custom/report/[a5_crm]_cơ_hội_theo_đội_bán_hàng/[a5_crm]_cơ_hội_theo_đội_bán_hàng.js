frappe.query_reports["[A5-CRM] Cơ hội theo Đội bán hàng"] = {
  get_chart_data(columns, rows) {
    const val = (row, i) =>
      Array.isArray(row) ? row[i] : row[columns[i].fieldname];

    return {
      type: "bar",
      data: {
        labels: rows.map(row => String(val(row, 0))),
        datasets: [{
          name: "Số cơ hội",
          values: rows.map(row => Number(val(row, 1)) || 0)
        }]
      }
    };
  }
};
