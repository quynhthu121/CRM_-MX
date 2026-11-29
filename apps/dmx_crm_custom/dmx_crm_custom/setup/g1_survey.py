"""G1 - Giai đoạn 0: khảo sát CHỈ ĐỌC (không sửa, không xoá, không in mật khẩu).
Chạy:  bench --site dmx.localhost execute dmx_crm_custom.setup.g1_survey.run
Kết quả in ra màn hình và ghi vào /workspace/g1_survey_report.txt
"""
import frappe

OUT = []


def p(*a):
    line = " ".join(str(x) for x in a)
    print(line)
    OUT.append(line)


def q(title, sql, vals=None, limit=None):
    p("\n### " + title)
    try:
        if not vals:
            sql = sql.replace('%', '%%')  # frappe luôn áp dụng % formatting, nên escape dấu % của LIKE
        rows = frappe.db.sql(sql, vals or (), as_dict=True)
    except Exception as e:  # bảng/cột có thể không tồn tại ở bản này
        p("  (lỗi/không có: %s)" % str(e)[:160])
        return []
    p("  số dòng:", len(rows))
    for r in rows[: (limit or 15)]:
        p("  ", {k: (str(v)[:70] if v is not None else None) for k, v in r.items()})
    return rows


def run():
    p("=== G1 SURVEY (read-only) site:", frappe.local.site)

    q("0a. Email Account (không lấy mật khẩu)",
      "SELECT name,email_id,enable_incoming,enable_outgoing,default_incoming,default_outgoing,domain,service,"
      "append_to,awaiting_password,email_server FROM `tabEmail Account`")
    q("0a. Email Domain", "SELECT name,email_server,smtp_server FROM `tabEmail Domain`")

    q("0b. Communication Received theo email_account / reference_doctype",
      "SELECT IFNULL(email_account,'(null)') email_account, IFNULL(reference_doctype,'(null)') ref_dt, "
      "communication_type, COUNT(*) n FROM `tabCommunication` WHERE sent_or_received='Received' "
      "GROUP BY email_account, reference_doctype, communication_type")
    q("0b. Communication theo sent_or_received + communication_type",
      "SELECT sent_or_received, communication_type, COUNT(*) n FROM `tabCommunication` GROUP BY 1,2")
    q("0b. 10 Communication Received mẫu",
      "SELECT name,sender,recipients,subject,email_account,reference_doctype,reference_name,creation "
      "FROM `tabCommunication` WHERE sent_or_received='Received' ORDER BY creation DESC LIMIT 10", limit=10)
    q("0b. Sender của Communication Received (top 15)",
      "SELECT sender, COUNT(*) n FROM `tabCommunication` WHERE sent_or_received='Received' "
      "GROUP BY sender ORDER BY n DESC LIMIT 15")

    q("0b. CRM Lead tạo từ Communication Received (reference_doctype=CRM Lead)",
      "SELECT COUNT(DISTINCT reference_name) n FROM `tabCommunication` "
      "WHERE sent_or_received='Received' AND reference_doctype='CRM Lead'")
    q("0b. CRM Lead theo source",
      "SELECT IFNULL(source,'(null)') source, COUNT(*) n FROM `tabCRM Lead` GROUP BY source")
    q("0b. CRM Lead liên kết Communication Received - 10 mẫu",
      "SELECT l.name,l.lead_name,l.email,l.mobile_no,l.source,l.creation,l.lead_owner FROM `tabCRM Lead` l "
      "WHERE l.name IN (SELECT reference_name FROM `tabCommunication` WHERE sent_or_received='Received' "
      "AND reference_doctype='CRM Lead') ORDER BY l.creation DESC LIMIT 10", limit=10)
    q("0b. CRM Lead có email @gmail.com (đối chiếu, 15 mẫu)",
      "SELECT name,lead_name,email,source,creation FROM `tabCRM Lead` WHERE email LIKE '%@gmail.com' "
      "ORDER BY creation DESC LIMIT 15")
    q("0b. Lead (ERPNext) legacy", "SELECT COUNT(*) n FROM `tabLead`")

    q("0b. Email Queue", "SELECT status, COUNT(*) n FROM `tabEmail Queue` GROUP BY status")
    q("0b. Unhandled Email", "SELECT COUNT(*) n FROM `tabUnhandled Email`")
    q("0b. Email Flag Queue", "SELECT COUNT(*) n FROM `tabEmail Flag Queue`")
    q("0b. Email Queue Recipient", "SELECT status, COUNT(*) n FROM `tabEmail Queue Recipient` GROUP BY status")
    q("0b. Email Queue mẫu (10 dòng, không lấy nội dung)",
      "SELECT name, sender, reference_doctype, reference_name, status, creation FROM `tabEmail Queue` ORDER BY creation DESC LIMIT 10", limit=10)
    q("0b. Email Queue theo reference_doctype",
      "SELECT IFNULL(reference_doctype,'(null)') ref_dt, status, COUNT(*) n FROM `tabEmail Queue` GROUP BY 1,2")
    q("0b. Deleted Document theo loại",
      "SELECT deleted_doctype, COUNT(*) n, MIN(creation) tu, MAX(creation) den FROM `tabDeleted Document` GROUP BY deleted_doctype ORDER BY n DESC")
    q("0b. File đính kèm Communication", "SELECT COUNT(*) n, SUM(file_size) bytes FROM `tabFile` WHERE attached_to_doctype='Communication'")
    q("0b. File đính kèm Communication Received", "SELECT COUNT(*) n FROM `tabFile` WHERE attached_to_doctype='Communication' "
      "AND attached_to_name IN (SELECT name FROM `tabCommunication` WHERE sent_or_received='Received')")
    q("0b. Version/Comment/Deleted Document tham chiếu",
      "SELECT 'Version' t, COUNT(*) n FROM `tabVersion` WHERE ref_doctype='Communication' UNION ALL "
      "SELECT 'Comment', COUNT(*) FROM `tabComment` WHERE reference_doctype='Communication' UNION ALL "
      "SELECT 'DeletedDoc', COUNT(*) FROM `tabDeleted Document`")
    q("0b. Contact tạo từ email (email_id gmail, 10 mẫu)",
      "SELECT c.name, c.first_name, c.creation FROM `tabContact` c WHERE c.name IN "
      "(SELECT parent FROM `tabContact Email` WHERE email_id LIKE '%@gmail.com') ORDER BY c.creation DESC LIMIT 10", limit=10)

    p("\n=== 0c. CRM Deal")
    q("CRM Deal tổng + thiếu trường",
      "SELECT COUNT(*) total, SUM(IFNULL(organization,'')='') no_org, SUM(IFNULL(email,'')='') no_email, "
      "SUM(IFNULL(mobile_no,'')='') no_phone, SUM(IFNULL(deal_owner,'')='') no_owner FROM `tabCRM Deal`")
    q("CRM Deal thiếu >=1 trường (liệt kê)",
      "SELECT name, organization, email, mobile_no, deal_owner, lead, contact, status, source, creation FROM `tabCRM Deal` "
      "WHERE IFNULL(organization,'')='' OR IFNULL(email,'')='' OR IFNULL(mobile_no,'')='' OR IFNULL(deal_owner,'')='' "
      "ORDER BY creation DESC", limit=60)
    q("CRM Deal theo source", "SELECT IFNULL(source,'(null)') source, COUNT(*) n FROM `tabCRM Deal` GROUP BY source")
    q("CRM Deal có comment Shopee/WooCommerce/bảo dưỡng",
      "SELECT reference_name, LEFT(content,90) c FROM `tabComment` WHERE reference_doctype='CRM Deal' "
      "AND (content LIKE '%Shopee%' OR content LIKE '%WooCommerce%' OR content LIKE '%bảo dưỡng%' OR content LIKE '%Bảo dưỡng%') LIMIT 20")
    q("Cột CRM Deal liên quan", "SELECT fieldname, fieldtype, options FROM `tabDocField` WHERE parent='CRM Deal' "
      "AND fieldname IN ('organization','organization_name','email','mobile_no','deal_owner','lead','contact','source')")

    q("Server Script (nơi có thể chứa code tạo deal)",
      "SELECT name, script_type, reference_doctype, doctype_event, api_method, event_frequency, disabled "
      "FROM `tabServer Script`")
    q("Server Script nhắc Shopee/Bảo dưỡng/CRM Deal",
      "SELECT name FROM `tabServer Script` WHERE script LIKE '%Shopee%' OR script LIKE '%CRM Deal%' "
      "OR script LIKE '%bảo dưỡng%' OR script LIKE '%Bảo dưỡng%'")
    q("Auto Repeat", "SELECT name, reference_doctype, disabled FROM `tabAuto Repeat`")
    q("Notification", "SELECT name, document_type, event, enabled FROM `tabNotification`")
    q("Webhook", "SELECT name, webhook_doctype, webhook_docevent, request_url, enabled FROM `tabWebhook`")
    q("Scheduled Job Type (email/crm)",
      "SELECT method, frequency, stopped, last_execution FROM `tabScheduled Job Type` "
      "WHERE method LIKE '%email%' OR method LIKE '%crm%' OR method LIKE '%dmx%'")
    p("\nscheduler đang bật?:", frappe.db.get_single_value("System Settings", "enable_scheduler")
      if frappe.db.has_column("Singles", "doctype") else "?")
    q("Scheduler paused flag (common_site_config/site_config)", "SELECT 1 x LIMIT 0")
    p("site_config pause_scheduler:", frappe.conf.get("pause_scheduler"), "| maintenance_mode:", frappe.conf.get("maintenance_mode"))

    q("API key đã cấp (chỉ tên user, không lấy secret)",
      "SELECT name, api_key IS NOT NULL has_key FROM `tabUser` WHERE api_key IS NOT NULL AND api_key<>''")

    q("Dispatch seed: DMX Service Order", "SELECT COUNT(*) n FROM `tabDMX Service Order`")

    try:
        with open("/workspace/g1_survey_report.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(OUT))
        print("\n[Đã ghi /workspace/g1_survey_report.txt]")
    except Exception as e:
        print("Không ghi được file báo cáo:", e)
