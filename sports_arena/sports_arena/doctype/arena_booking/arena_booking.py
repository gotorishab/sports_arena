# Copyright (c) 2024, Rishab and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ArenaBooking(Document):
	def validate(self):
		self.validate_court_sport_type()
		self.calculate_total_hours()
		self.calculate_total_amount()

	def validate_court_sport_type(self):
		"""Ensure selected court belongs to the selected sport type"""
		if self.court and self.sport_type:
			court_sport = frappe.db.get_value("Arena Court", self.court, "sport_type")
			if court_sport != self.sport_type:
				frappe.throw(_("Selected court does not belong to the selected sport type"))

	def calculate_total_hours(self):
		"""Calculate total hours from selected time slots"""
		total_hours = 0
		for slot in self.booking_slots:
			if slot.duration_hours:
				total_hours += slot.duration_hours
			elif slot.time_slot:
				# Fetch duration if not already set
				duration = frappe.db.get_value("Time Slot", slot.time_slot, "slot_duration_hours")
				if duration:
					total_hours += duration
		self.total_hours = total_hours

	def calculate_total_amount(self):
		"""Calculate total amount based on rates"""
		if not self.sport_type or not self.total_hours:
			self.total_amount = 0
			return

		# First check for package rate matching total hours
		package_rate = frappe.db.get_value(
			"Arena Rate",
			{
				"sport_type": self.sport_type,
				"rate_type": "Package",
				"package_hours": self.total_hours,
				"is_active": 1
			},
			"package_rate"
		)

		if package_rate:
			self.total_amount = package_rate
		else:
			# Use hourly rate
			hourly_rate = frappe.db.get_value(
				"Arena Rate",
				{
					"sport_type": self.sport_type,
					"rate_type": "Hourly",
					"is_active": 1
				},
				"hourly_rate"
			)

			if hourly_rate:
				self.total_amount = hourly_rate * self.total_hours
			else:
				frappe.msgprint(_("No rate found for {0}. Please set up rates.").format(self.sport_type))
				self.total_amount = 0

	def on_submit(self):
		self.create_sales_invoice()

	def on_cancel(self):
		self.cancel_sales_invoice()

	def create_sales_invoice(self):
		"""Create Sales Invoice on submission"""
		if self.sales_invoice:
			return

		# Get default income account and cost center
		company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")

		if not company:
			frappe.throw(_("Please set a default company"))

		income_account = frappe.db.get_value("Company", company, "default_income_account")
		cost_center = frappe.db.get_value("Company", company, "cost_center")

		# Create Sales Invoice
		si = frappe.new_doc("Sales Invoice")
		si.posting_date = self.booking_date
		si.company = company

		# Set customer if exists, else use default walk-in customer
		if self.customer_name:
			# Check if customer exists
			existing_customer = frappe.db.exists("Customer", {"customer_name": self.customer_name})
			if existing_customer:
				si.customer = existing_customer
			else:
				# Use a default walk-in customer or create one
				si.customer = self.get_or_create_walkin_customer()
		else:
			si.customer = self.get_or_create_walkin_customer()

		# Build item description
		slot_details = []
		for slot in self.booking_slots:
			slot_details.append(f"{slot.start_time} - {slot.end_time}")

		description = f"Court: {self.court}\nDate: {self.booking_date}\nTime Slots: {', '.join(slot_details)}"
		if self.customer_name:
			description += f"\nCustomer: {self.customer_name}"
		if self.mobile_number:
			description += f"\nMobile: {self.mobile_number}"

		# Get or create service item for this sport type
		item_code = self.get_or_create_booking_item()

		# Add item
		si.append("items", {
			"item_code": item_code,
			"item_name": f"{self.sport_type} - Court Booking",
			"description": description,
			"qty": self.total_hours,
			"uom": "Hour",
			"rate": self.total_amount / self.total_hours if self.total_hours else 0,
			"amount": self.total_amount,
			"income_account": income_account,
			"cost_center": cost_center
		})

		# Add custom field reference to arena booking
		si.arena_booking = self.name

		si.flags.ignore_permissions = True
		si.insert()
		si.submit()

		# Update reference
		self.db_set("sales_invoice", si.name)
		frappe.msgprint(_("Sales Invoice {0} created").format(si.name))

	def get_or_create_walkin_customer(self):
		"""Get or create a default walk-in customer"""
		walkin_customer = "Walk-in Customer"

		if not frappe.db.exists("Customer", walkin_customer):
			customer = frappe.new_doc("Customer")
			customer.customer_name = walkin_customer
			customer.customer_type = "Individual"
			customer.customer_group = frappe.db.get_single_value("Selling Settings", "customer_group") or "All Customer Groups"
			customer.territory = frappe.db.get_single_value("Selling Settings", "territory") or "All Territories"
			customer.flags.ignore_permissions = True
			customer.insert()
			return customer.name

		return walkin_customer

	def get_or_create_booking_item(self):
		"""Get or create a service item for court booking"""
		item_code = f"{self.sport_type} - Court Booking"

		if not frappe.db.exists("Item", item_code):
			# Get default item group
			item_group = frappe.db.get_single_value("Stock Settings", "item_group") or "Services"
			if not frappe.db.exists("Item Group", item_group):
				item_group = "All Item Groups"

			# Create UOM if not exists
			if not frappe.db.exists("UOM", "Hour"):
				uom = frappe.new_doc("UOM")
				uom.uom_name = "Hour"
				uom.flags.ignore_permissions = True
				uom.insert()

			item = frappe.new_doc("Item")
			item.item_code = item_code
			item.item_name = item_code
			item.item_group = item_group
			item.stock_uom = "Hour"
			item.is_stock_item = 0  # Service item
			item.include_item_in_manufacturing = 0

			# SAC code for Recreational, cultural and sporting services
			# 999692 - Other recreational and amusement services
			item.gst_hsn_code = "999692"

			item.flags.ignore_permissions = True
			item.insert()
			return item.name

		return item_code

	def cancel_sales_invoice(self):
		"""Cancel linked Sales Invoice when booking is cancelled"""
		if self.sales_invoice:
			si = frappe.get_doc("Sales Invoice", self.sales_invoice)
			if si.docstatus == 1:
				si.flags.ignore_permissions = True
				si.cancel()
				frappe.msgprint(_("Sales Invoice {0} cancelled").format(self.sales_invoice))


@frappe.whitelist()
def calculate_booking_amount(sport_type, slots):
	"""Calculate total hours and amount for booking - called from client side"""
	import json

	if isinstance(slots, str):
		slots = json.loads(slots)

	total_hours = 0
	for slot in slots:
		time_slot = slot.get("time_slot")
		if time_slot:
			duration = frappe.db.get_value("Time Slot", time_slot, "slot_duration_hours")
			if duration:
				total_hours += duration

	if not sport_type or not total_hours:
		return {"total_hours": 0, "total_amount": 0}

	# First check for package rate matching total hours
	package_rate = frappe.db.get_value(
		"Arena Rate",
		{
			"sport_type": sport_type,
			"rate_type": "Package",
			"package_hours": total_hours,
			"is_active": 1
		},
		"package_rate"
	)

	if package_rate:
		return {"total_hours": total_hours, "total_amount": package_rate}

	# Use hourly rate
	hourly_rate = frappe.db.get_value(
		"Arena Rate",
		{
			"sport_type": sport_type,
			"rate_type": "Hourly",
			"is_active": 1
		},
		"hourly_rate"
	)

	if hourly_rate:
		return {"total_hours": total_hours, "total_amount": hourly_rate * total_hours}

	return {"total_hours": total_hours, "total_amount": 0}
