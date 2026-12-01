# Dataset Mở rộng 4 Quy trình Điện Máy Xanh (`EXT-2026-12`)

Bộ dữ liệu kiểm thử **bổ sung (additive)** cho 4 quy trình nghiệp vụ cốt lõi của Điện Máy Xanh trên Frappe v15 + ERPNext + Frappe CRM (`dmx_crm_custom`):
1. **Tư vấn & Bán hàng Trả góp** (`TG-01..19`, demo ⭐ `TG-01`)
2. **Thu cũ Đổi mới / Trade-in** (`TI-01..19`, demo ⭐ `TI-01`, `TI-05`, bám đủ 6 gateway G1–G6 BPMN)
3. **Tiếp nhận Khiếu nại – Bảo hành – Đổi trả** (`BH-01..16`, `DT-01..06`, `KN-01..13`, demo ⭐ `BH-01`, `KN-11`)
4. **Bán chéo & Hành trình E2E** (`BC-01..17`, demo ⭐ `BC-01`, và `J-01..06`)

Mọi bản ghi đều mang marker `dmx_seed_batch = EXT-2026-12` và `dmx_case_id`, chạy lặp an toàn (**idempotent**), không sửa/xoá dữ liệu cũ, không gửi email thật (`mute_emails = 1`, `Email Queue` không tăng).

---

## Cách chạy (Windows PowerShell tại thư mục gốc repo)

### 1. Chạy thử (`--dry-run`, không ghi DB)
```powershell
docker compose exec frappe bash /workspace/scripts/setup_dataset_ext.sh --dry-run
```

### 2. Chạy nạp toàn bộ dataset mở rộng (idempotent)
```powershell
docker compose exec frappe bash /workspace/scripts/setup_dataset_ext.sh
```

### 3. Chạy kiểm chứng độc lập
```powershell
docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/90_verify.py dmx.localhost
docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/verify_crm_system.py dmx.localhost
```

### 4. Gỡ bỏ có kiểm soát (Rollback chỉ bản ghi `EXT-2026-12`)
Mặc định `99_unseed.py` chạy ở chế độ `--dry-run` (in tổng số + 10 dòng mẫu, không xoá):
```powershell
docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/99_unseed.py dmx.localhost
```
Chỉ khi đã kiểm tra và chắc chắn muốn gỡ bỏ lô `EXT-2026-12`:
```powershell
docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/99_unseed.py dmx.localhost --confirm-delete
```

---

## Tài liệu liên quan
- Khảo sát hiện trạng GĐ0: [00_survey.md](00_survey.md)
- Ma trận độ phủ 96 case ID: [coverage_matrix.md](coverage_matrix.md)
- Từ điển DocType, marker & danh sách `[Giả định]`: [data_dictionary.md](data_dictionary.md)
- Dữ liệu CSV cố định: `data/csv_ext/` (`customers_ext.csv`, `installment_plans.csv`, `tradein_price_table.csv`, `crosssell_rules.csv`)
