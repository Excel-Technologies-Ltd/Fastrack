# Copyright (c) 2025, Shaid Azmin and contributors
# For license information, please see license.txt

import random
import frappe
from frappe.model.document import Document

class ExportSeaHouseBill(Document):

	def onload(self):
		"""Load invoice, payment, and draft data"""
		self.hbl_data = self.name

		# payment_entry_list / total_payment_received_usd / total_payment_received_bdt /
		# total_payment_profit_share_usd / total_payment_profit_share_bdt /
		# total_collection_discount_usd / total_collection_discount_bdt and
		# purchase_invoice_list / total_pay_bdt ("Total Pay (BDT)") are
		# maintained persistently by doc_events.payment_entry and
		# doc_events.purchase_invoice -- do not rebuild here.

		# Get draft invoices
		draft_list = get_draft_sales_and_purchase_invoice_list(self.name)
		draft_invoice_list = []

		for item in draft_list:
			draft_invoice = frappe.new_doc("Fastrack Draft Bill")
			draft_invoice.type = item["type"]
			draft_invoice.invoice_id = item["id"]
			draft_invoice.amount = item["amount"]
			draft_invoice.parent = self.name
			draft_invoice.parenttype = "Export Sea House Bill"
			draft_invoice.parentfield = "draft_invoice_list"
			draft_invoice_list.append(draft_invoice)

		self.draft_invoice_list = draft_invoice_list

	def before_save(self):
		# Generate unique invoice UID
		if not self.get("invoice_uid"):
			generate_uuid = str(random.randint(10**9, 10**10 - 1))
			self.invoice_uid = f"INV-{generate_uuid}"

		# Set user tracking
		if not self.hbl_open_by:
			self.hbl_open_by = frappe.session.user

	def validate(self):
		# Validate weight distribution
		self.validate_weight()

	def validate_weight(self):
		"""Ensure HBL weight doesn't exceed MBL gross weight"""
		if not self.mbl_link:
			return

		mbl_doc = frappe.get_doc('Export Sea Master Bill', self.mbl_link)

		# Get existing house bills for this MBL (excluding current)
		existing_hbls = frappe.db.get_list(
			'Export Sea House Bill',
			filters={'mbl_link': self.mbl_link, 'docstatus': 1},
			pluck='name'
		)

		# Remove current doc if editing
		if self.name and self.name in existing_hbls:
			existing_hbls.remove(self.name)

		# Calculate total weight of other HBLs
		total_other_weight = 0
		if existing_hbls:
			total_other_weight = frappe.db.get_value(
				'Export Sea House Bill',
				{'name': ['in', existing_hbls]},
				'sum(gross_weight)'
			) or 0

		# Check if total weight exceeds MBL gross weight (if MBL has gr_weight)
		if mbl_doc.get('gr_weight'):
			try:
				mbl_weight = float(mbl_doc.gr_weight)
				total_weight = total_other_weight + (self.gross_weight or 0)

				if float(f"{total_weight:.3f}") > float(f"{mbl_weight:.3f}"):
					frappe.throw(
						f"Total HBL weight ({total_weight}) exceeds MBL gross weight ({mbl_weight})"
					)
			except (ValueError, TypeError):
				pass  # If gr_weight is not numeric, skip validation

@frappe.whitelist()
def get_draft_sales_and_purchase_invoice_list(house_bill_no):
	"""Get draft invoices for Export Sea House Bill"""
	invoice_list = []

	try:
		# Get sales invoices
		sales_invoice_list = frappe.db.get_list(
			"Sales Invoice",
			filters=[
				["custom_export_hbl_sea_link", "=", house_bill_no],
				["docstatus", "=", 0]
			],
			fields=["name", "base_grand_total"]
		)

		# Get purchase invoices
		purchase_invoice_list = frappe.db.get_list(
			"Purchase Invoice",
			filters=[
				["custom_export_hbl_sea_link", "=", house_bill_no],
				["docstatus", "=", 0]
			],
			fields=["name", "base_grand_total"]
		)

		# Process sales invoices
		if sales_invoice_list:
			for invoice in sales_invoice_list:
				invoice_list.append({
					"type": "Sales Invoice",
					"id": invoice.name,
					"amount": invoice.base_grand_total
				})

		# Process purchase invoices
		if purchase_invoice_list:
			for invoice in purchase_invoice_list:
				invoice_list.append({
					"type": "Purchase Invoice",
					"id": invoice.name,
					"amount": invoice.base_grand_total
				})

	except Exception as e:
		frappe.log_error(f"Error in get_draft_sales_and_purchase_invoice_list: {str(e)}")

	return invoice_list
