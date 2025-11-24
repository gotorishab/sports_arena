# Copyright (c) 2024, Rishab and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ArenaRate(Document):
	def validate(self):
		if self.rate_type == "Hourly" and not self.hourly_rate:
			frappe.throw("Hourly Rate is required for Hourly rate type")
		if self.rate_type == "Package":
			if not self.package_hours:
				frappe.throw("Package Hours is required for Package rate type")
			if not self.package_rate:
				frappe.throw("Package Rate is required for Package rate type")
