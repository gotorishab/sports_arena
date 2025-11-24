import frappe

def create_arena_booking_custom_field():
    if not frappe.db.exists("Custom Field", "Sales Invoice-arena_booking"):
        doc = frappe.get_doc({
            "doctype": "Custom Field",
            "dt": "Sales Invoice",
            "fieldname": "arena_booking",
            "fieldtype": "Link",
            "options": "Arena Booking",
            "label": "Arena Booking",
            "insert_after": "amended_from",
            "read_only": 1
        })
        doc.insert(ignore_permissions=True)
        frappe.db.commit()
        print("Custom field created successfully")
    else:
        print("Custom field already exists")

if __name__ == "__main__":
    create_arena_booking_custom_field()
