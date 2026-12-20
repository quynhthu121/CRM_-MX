(() => {
  const [name, type, yIndex, series] = ["[A5-CRM] Dự báo Cơ hội đang mở theo Tháng", "line", 2, "Doanh thu dự kiến (VNĐ)"];
  frappe.query_reports[name] = {
    ...(frappe.query_reports[name] || {}),
    get_chart_data(columns, rows) {
      const cell = (row, i) =>
        Array.isArray(row) ? row[i] : row[columns[i].fieldname];

      const points = rows.filter(Boolean).flatMap(row => {
        const label = String(cell(row, 0) ?? "").trim();
        const raw = cell(row, yIndex);
        if (!label || /^(tổng cộng|total|grand total)$/iu.test(label) ||
            raw == null || raw === "" || !Number.isFinite(Number(raw))) {
          return [];
        }
        return [{ label, value: Number(raw) }];
      });

      if (!points.length) return;
      return {
        type,
        data: {
          labels: points.map(p => p.label),
          datasets: [{ name: series, values: points.map(p => p.value) }]
        }
      };
    }
  };
})();