// Copyright (c) 2024, Rishab and contributors
// For license information, please see license.txt

frappe.ui.form.on("Arena Booking", {
	refresh: function(frm) {
		// Set filter for court based on sport type
		frm.set_query("court", function() {
			return {
				filters: {
					sport_type: frm.doc.sport_type,
					is_active: 1
				}
			};
		});

		// Add prominent Pay button if submitted and unpaid
		if (frm.doc.docstatus === 1 && frm.doc.sales_invoice && frm.doc.payment_status !== "Paid") {
			frm.add_custom_button(__("Make Payment"), function() {
				frappe.call({
					method: "erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry",
					args: {
						dt: "Sales Invoice",
						dn: frm.doc.sales_invoice
					},
					callback: function(r) {
						if (r.message) {
							var doc = frappe.model.sync(r.message);
							frappe.set_route("Form", doc[0].doctype, doc[0].name);
						}
					}
				});
			}).addClass("btn-primary");
		}

		// Link to Sales Invoice
		if (frm.doc.sales_invoice) {
			frm.add_custom_button(__("View Sales Invoice"), function() {
				frappe.set_route("Form", "Sales Invoice", frm.doc.sales_invoice);
			});
		}
	},

	sport_type: function(frm) {
		// Clear court when sport type changes
		frm.set_value("court", "");
		// Recalculate amount
		frm.trigger("calculate_amount");
	},

	calculate_amount: function(frm) {
		// Trigger server-side calculation using whitelisted method
		if (frm.doc.sport_type && frm.doc.booking_slots && frm.doc.booking_slots.length > 0) {
			frappe.call({
				method: "sports_arena.sports_arena.doctype.arena_booking.arena_booking.calculate_booking_amount",
				args: {
					sport_type: frm.doc.sport_type,
					slots: frm.doc.booking_slots
				},
				callback: function(r) {
					if (r.message) {
						frm.set_value("total_hours", r.message.total_hours);
						frm.set_value("total_amount", r.message.total_amount);
					}
				}
			});
		} else {
			frm.set_value("total_hours", 0);
			frm.set_value("total_amount", 0);
		}
	}
});

frappe.ui.form.on("Arena Booking Slot", {
	time_slot: function(frm, cdt, cdn) {
		// Recalculate when slot is added or changed
		frm.trigger("calculate_amount");
	},

	booking_slots_remove: function(frm) {
		// Recalculate when slot is removed
		frm.trigger("calculate_amount");
	}
});
