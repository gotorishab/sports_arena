# Copyright (c) 2024, Rishab and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from datetime import datetime, timedelta


class TimeSlot(Document):
	def before_save(self):
		self.calculate_duration()

	def calculate_duration(self):
		if self.start_time and self.end_time:
			# Parse time strings
			start = datetime.strptime(str(self.start_time), "%H:%M:%S")
			end = datetime.strptime(str(self.end_time), "%H:%M:%S")

			# Handle overnight slots
			if end < start:
				end = end + timedelta(days=1)

			duration = (end - start).total_seconds() / 3600
			self.slot_duration_hours = duration
