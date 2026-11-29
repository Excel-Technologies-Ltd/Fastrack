"""
Shipping details HTML helpers — one function per report type.
"""

import os

import frappe

_LBL  = "font-weight:bold; padding:3px 6px; vertical-align:top; white-space:nowrap; text-align:left;"
_VAL  = "padding:3px 6px; vertical-align:top; text-align:left;"
_RLBL = "font-weight:bold; padding:3px 6px 3px 18px; vertical-align:top; white-space:nowrap; text-align:left;"


def _make_helpers(doc, format_date_fn=None):
    def _d(field):
        val = doc.get(field)
        return '' if val is None or val == '' else str(val)

    def _date(field, fmt='dd-MMM-yyyy'):
        val = _d(field)
        if format_date_fn and val:
            try:
                return format_date_fn(val, fmt)
            except Exception:
                return val
        return val

    return _d, _date


def _val_cell(value, colspan=1):
    """Value cell with colon prefix that stays aligned on wrap.

    Uses a CSS hanging indent: padding-left reserves space for the colon
    prefix on wrapped lines, while text-indent pulls the first line back so
    the colon sits flush with the cell's left edge.  wkhtmltopdf renders
    block-level text-indent reliably; no nested tables needed.
    """
    span_attr = f' colspan="{colspan}"' if colspan > 1 else ''
    # 10px ≈ width of ": " in Vendura 12px — keep first line flush, wrap at value start
    return (
        f'<td{span_attr} style="{_VAL}">'
        f'<div style="padding-left:10px;text-indent:-10px;">: {value}</div>'
        f'</td>'
    )


def _row(l1, v1, l2='', v2=''):
    if not l2:
        return f"""
        <tr>
            <td style="{_LBL}">{l1}</td>
            {_val_cell(v1, colspan=3)}
        </tr>"""
    return f"""
        <tr>
            <td style="{_LBL}">{l1}</td>
            {_val_cell(v1)}
            <td style="{_RLBL}">{l2}</td>
            {_val_cell(v2)}
        </tr>"""


# def _wrap_table(rows_html):
#     return f"""
#     <table style="width:100%; border-collapse:collapse; font-size:12px; table-layout:fixed;">
#         <colgroup>
#             <col style="width:22%">
#             <col style="width:28%">
#             <col style="width:22%">
#             <col style="width:28%">
#         </colgroup>
#         {rows_html}
#     </table>"""

def _wrap_table(rows):
    """Wraps the rows in a 100% width table"""
    return f"""
        <table style="width: 100%; border-collapse: collapse; font-size: 12px; margin-bottom: 20px;">
            <tbody>
                {rows}
            </tbody>
        </table>
    """


def _plain_invoice_list_row(row):
    """Turn one invoice_list row into a dict without parent Document.as_dict()."""
    if row is None:
        return None
    if isinstance(row, dict):
        return dict(row)
    as_dict_fn = getattr(row, 'as_dict', None)
    if callable(as_dict_fn):
        try:
            return dict(
                as_dict_fn(
                    convert_dates_to_str=True,
                    no_child_table_fields=True,
                ),
            )
        except TypeError:
            pass
    keys = (
        'name', 'owner', 'creation', 'modified', 'modified_by', 'docstatus',
        'idx', 'parent', 'parentfield', 'parenttype',
        'customer', 'invoice_link', 'item_code', 'qty', 'uom', 'rate',
        'total_price', 'currency', 'exchange_rate', 'base_net_rate',
        'base_net_amount',
    )
    out = {}
    for k in keys:
        if hasattr(row, k):
            try:
                out[k] = getattr(row, k)
            except Exception:
                continue
    return out


def _plain_invoice_list_rows(rows):
    out = []
    for row in rows or []:
        plain = _plain_invoice_list_row(row)
        if plain is not None:
            out.append(plain)
    return out


def normalize_doc_for_invoice_shipping(doc):
    """Map air/d2d HBL fields onto sea-style names for invoice shipping HTML."""
    orig_il = list(doc.get('invoice_list') or [])
    plain_il = _plain_invoice_list_rows(orig_il)
    doc.invoice_list = []
    try:
        d = dict(doc.as_dict())
    finally:
        doc.invoice_list = orig_il
    d['invoice_list'] = plain_il
    dt = d.get('doctype') or getattr(doc, 'doctype', None) or ''
    if dt == 'Import Air House Bill':
        d['hbl_consignee'] = d.get('hbl_consignee') or d.get('consignee')
        d['hbl_shipper'] = d.get('hbl_shipper') or d.get('shipper')
        d['notify_to'] = d.get('notify_to') or d.get('notify_party')
        d['hbl_id'] = d.get('hbl_id') or d.get('hbl_no') or d.get('hawb_no')
        if d.get('no_of_pkg_hbl') is None:
            d['no_of_pkg_hbl'] = d.get('no_of_pkg')
        d['hbl_weight'] = d.get('hbl_weight') or d.get('hbl_gr_weight')
        d['mv'] = d.get('mv') or d.get('flight_name')
        d['shipping_line'] = d.get('shipping_line') or d.get('airlines')
        d['port_of_discharge'] = (
            d.get('port_of_discharge') or d.get('port_of_delivery')
        )
        d['hbl_etd'] = d.get('hbl_etd') or d.get('flight_date')
        d['eta'] = d.get('eta') or d.get('arrival_date')
        d['mv_voyage_no'] = d.get('mv_voyage_no') or ''
        d['fv'] = d.get('fv') or ''
        d['fv__v_no'] = d.get('fv__v_no') or ''
        d['hbl_vol_cbm'] = d.get('hbl_vol_cbm') or ''
        d['lc'] = d.get('lc') or d.get('lc_number')
        d['total_container_hbl'] = d.get('total_container_hbl') or 0
        d['custom_shipment_mode'] = d.get('custom_shipment_mode') or ''
        d['description_of_good'] = (
            d.get('description_of_good') or d.get('cargo_description')
        )
    elif dt in ('Import D2D Bill', 'Export D2D Bill'):
        d['hbl_consignee'] = d.get('hbl_consignee') or d.get('consignee')
        d['hbl_shipper'] = d.get('hbl_shipper') or d.get('shipper')
        d['notify_to'] = d.get('notify_to') or d.get('notify_party')
        d['hbl_id'] = d.get('hbl_id') or d.get('hbl_no')
        if d.get('no_of_pkg_hbl') is None:
            d['no_of_pkg_hbl'] = d.get('no_of_pkg')
        d['hbl_weight'] = d.get('hbl_weight') or d.get('gr_weight')
        d['hbl_etd'] = d.get('hbl_etd') or d.get('etd')
        d['port_of_discharge'] = (
            d.get('port_of_discharge') or d.get('port_of_delivery')
        )
        d['mv'] = d.get('mv') or ''
        d['mv_voyage_no'] = d.get('mv_voyage_no') or ''
        d['fv'] = d.get('fv') or ''
        d['fv__v_no'] = d.get('fv__v_no') or ''
        d['hbl_vol_cbm'] = d.get('hbl_vol_cbm') or ''
        d['lc'] = d.get('lc') or d.get('lc_number')
        d['shipping_line'] = d.get('shipping_line') or ''
        d['total_container_hbl'] = d.get('total_container_hbl') or 0
        d['custom_shipment_mode'] = d.get('custom_shipment_mode') or ''
        d['description_of_good'] = (
            d.get('description_of_good') or d.get('cargo_description')
        )
    elif dt == 'Import Sea Master Bill':
        d['hbl_consignee'] = d.get('hbl_consignee') or d.get('consignee')
        d['hbl_shipper'] = d.get('hbl_shipper') or d.get('shipper')
        d['notify_to'] = d.get('notify_to') or ''
        hbl_nos = []
        for hi in (d.get('hbl_info') or []):
            if isinstance(hi, dict):
                hn = hi.get('hbl_no')
            else:
                hn = getattr(hi, 'hbl_no', None)
            if hn:
                hbl_nos.append(str(hn))
        d['hbl_id'] = (
            d.get('hbl_id')
            or (', '.join(hbl_nos) if hbl_nos else '')
            or d.get('mbl_no')
            or ''
        )
        d['hbl_date'] = d.get('hbl_date') or d.get('mbl_date')
        d['hbl_etd'] = d.get('hbl_etd') or d.get('etd')
        if d.get('no_of_pkg_hbl') is None:
            d['no_of_pkg_hbl'] = d.get('no_of_pkg')
        d['hbl_weight'] = d.get('hbl_weight') or d.get('gr_weight')
        d['hbl_vol_cbm'] = d.get('hbl_vol_cbm') or d.get('vol_cbm')
        d['mv_voyage_no'] = d.get('mv_voyage_no') or ''
        d['fv'] = d.get('fv') or ''
        d['fv__v_no'] = d.get('fv__v_no') or d.get('fv_voyage_no') or ''
        d['lc'] = d.get('lc') or ''
        d['total_container_hbl'] = (
            d.get('total_container_hbl') or d.get('total_container') or 0
        )
        d['custom_shipment_mode'] = d.get('custom_shipment_mode') or ''
        d['description_of_good'] = (
            d.get('description_of_good') or d.get('remarks') or ''
        )
    return frappe._dict(d)


def get_arrival_notice_shipping_html(doc):
    """Complete shipping details section for Arrival Notice.

    Includes: Notify Party, Consignee, Shipper, all HBL/MBL/vessel fields,
    Total Container, and Goods Description.
    """
    _d, _date = _make_helpers(doc)

    lc          = _d('lc')
    lc_date     = _d('lc_date')
    lc_combined = f"{lc} &amp; {lc_date}" if (lc or lc_date) else ''

    rows = (
        _row('Notify Party',        _d('notify_to'))
        + _row('Consignee',         _d('hbl_consignee'))
        + _row('Shipper',           _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'M/Vsl. Name',      _d('mv'))
        + _row('HBL Date',          _date('hbl_date'),        'Voyage',           _d('mv_voyage_no'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('hbl_etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('L/C No. &amp; Date',lc_combined,             'F/Vsl. Name',      _d('fv'))
        + _row('Port of Loading',   _d('port_of_loading'),   'FV Voyage No',     _d('fv__v_no'))
        + _row('Port of Discharge', _d('port_of_discharge'), 'Inco Terms',       _d('inco_term'))
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Shipping Line',     _d('shipping_line'),     'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _row('Shipment Mode', _d('custom_shipment_mode'),'Total Container',   int(doc.get('total_container_hbl') or 0))
        + _row('Goods Description', _d('description_of_good'))
    )
    return _wrap_table(rows)


def fmt_min2(value):
    """Simple currency-style number: thousand commas, at least 2 decimals
    (5500 -> 5,500.00, 123.6 -> 123.60), keeping extra precision
    (121.5432 stays 121.5432). '' for empty."""
    if value is None or value == '':
        return ''
    try:
        num = float(value)
    except (TypeError, ValueError):
        return value
    text = f"{num:.6f}".rstrip('0')
    whole, _, decimals = text.partition('.')
    decimals = decimals.ljust(2, '0')
    sign = ''
    if whole.startswith('-'):
        sign = '-'
        whole = whole[1:]
    whole = f"{int(whole or 0):,}"
    return f"{sign}{whole}.{decimals}"


def _printed_vat_rows(doc):
    """vat_list rows whose invoice is printed on this PDF and carry a VAT amount."""
    printed = {
        (row.get('invoice_link') or '').strip()
        for row in (doc.get('invoice_list') or [])
    }
    return [
        vat for vat in (doc.get('vat_list') or [])
        if (vat.get('invoice_no') or '').strip() in printed
        and (float(vat.get('vat_amount_usd') or 0) or float(vat.get('vat_amount_bdt') or 0))
    ]


def get_invoice_vat_totals(doc):
    """(USD, BDT) sum of the VAT rows printed by get_invoice_vat_rows_html,
    rounded per row like the printed amounts, for adding to the invoice Total."""
    rows = _printed_vat_rows(doc)
    return (
        sum(round(float(vat.get('vat_amount_usd') or 0), 2) for vat in rows),
        sum(round(float(vat.get('vat_amount_bdt') or 0), 2) for vat in rows),
    )


def get_invoice_vat_row_count(doc):
    """Number of VAT rows get_invoice_vat_rows_html prints, so the Container
    Number cell can span them as well as the charge rows."""
    return len(_printed_vat_rows(doc))


def get_charges_row_style(container_count, spanned_row_count):
    """style="" for each charge / VAT row spanned by the Container Number cell.
    wkhtmltopdf gives all of a tall rowspan cell's extra height to its last
    row, so share it out evenly instead: one ~14.4px line (12px text, 1.2
    line height) per container plus the cell padding."""
    if not container_count or not spanned_row_count:
        return ''
    height = round((container_count * 14.4 + 8) / spanned_row_count)
    return f' style="height: {height}px;"'


def get_invoice_vat_rows_html(
    doc, columns_after_particulars, currency='USD', row_style='', bdt_only=False,
):
    """VAT rows under the charges of an HBL invoice, one per vat_list row whose
    invoice is printed on this PDF, amount (USD or BDT) in the last column.
    Included in the Total via get_invoice_vat_totals. No Container Number
    cell: the charge rows' Container Number cell spans these rows too.

    bdt_only=True: D2D-style BDT charges (Rate + Total Price in BDT only,
    no USD / Ex. Rate columns)."""
    amount_field = 'vat_amount_bdt' if currency == 'BDT' else 'vat_amount_usd'
    # BDT invoice: show the VAT invoice's exchange rate in the Ex. Rate column
    ex_rates = {
        (row.get('invoice_link') or '').strip(): row.get('exchange_rate') or ''
        for row in (doc.get('invoice_list') or [])
    }
    cell = 'border: 1px solid black; padding: 5px;'
    rows = ''
    for vat in _printed_vat_rows(doc):
        invoice_no = (vat.get('invoice_no') or '').strip()
        amount = round(float(vat.get(amount_field) or 0), 2)
        if bdt_only:
            # Qty + UOM + Rate empty; Total Price BDT in last column
            middle = f'<td colspan="{columns_after_particulars - 1}" style="{cell}"></td>'
        elif currency == 'BDT':
            # BDT invoice also shows the USD VAT under Total Price $
            middle = (
                f'<td colspan="{columns_after_particulars - 3}" style="{cell}"></td>'
                f'<td style="{cell}">{fmt_min2(round(float(vat.get("vat_amount_usd") or 0), 2))}</td>'
                f'<td style="{cell}">{fmt_min2(ex_rates.get(invoice_no, ""))}</td>'
            )
        else:
            middle = f'<td colspan="{columns_after_particulars - 1}" style="{cell}"></td>'
        rows += f"""
                <tr{row_style}>
                    <td style="{cell}">VAT</td>
                    {middle}
                    <td style="{cell}">{fmt_min2(amount)}</td>
                </tr>"""
    return rows


# Import invoices print the ETA as the invoice date (field name per doctype)
_IMPORT_INVOICE_ETA_FIELD = {
    'Import Sea House Bill': 'eta',
    'Import Air House Bill': 'arrival_date',
    'Import D2D Bill': 'eta',
}


def get_invoice_header_date(doc):
    """Header "Date" on invoice PDFs: ETA for import HBLs, else HBL / MBL date."""
    eta_field = _IMPORT_INVOICE_ETA_FIELD.get(doc.get('doctype'))
    if eta_field:
        return doc.get(eta_field) or ''
    return doc.get('hbl_date') or doc.get('mbl_date') or ''


def _air_import_invoice_rows(doc, _d, _date, lc_combined):
    """Air Import invoice shipping rows: carrier / flight instead of vessel / voyage,
    no feeder vessel, container or shipment mode rows."""
    return (
        _row('Notify Party',        _d('notify_to'))
        + _row('Consignee',         _d('hbl_consignee'))
        + _row('Shipper',           _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'Carrier Name',     _d('airlines'))
        + _row('HBL Date',          _date('hbl_date'),        'Flight Number',    _d('flight_name'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('hbl_etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('L/C No. &amp; Date',lc_combined,             'Inco Terms',       _d('inco_term'))
        + _row('Port of Loading',   _d('port_of_loading'),   'Total Weight', (str(doc.get('hbl_weight') or 0))+' KG')
        + _row('Port of Discharge', _d('port_of_discharge'), 'Chargeable Weight', (str(doc.get('chargeable_weight') or 0))+' KG')
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Shipping Line',     _d('shipping_line'),     'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _row('Goods Description', doc.get('description_of_good') or '')
    )


def _d2d_import_invoice_rows(doc, _d, _date, lc_combined):
    """D2D Import invoice shipping rows: no vessel / voyage, feeder vessel,
    container, shipment mode, shipping line, notify party or consignee rows."""
    return (
        _row('Shipper',             _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'ETD',              _date('hbl_etd'))
        + _row('HBL Date',          _date('hbl_date'),        'ETA',              _date('eta'))
        + _row('MBL No',            _d('mbl_no'),            'Inco Terms',       _d('inco_term'))
        + _row('MBL Date',          _date('mbl_date'),        'Total Weight', (str(doc.get('hbl_weight') or 0))+' KG')
        + _row('L/C No. &amp; Date',lc_combined,             'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Port of Loading',   _d('port_of_loading'),   'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _row('Port of Discharge', _d('port_of_discharge'))
        + _row('Port of Delivery',  _d('port_of_delivery'))
        + _row('Goods Description', doc.get('description_of_good') or '')
    )


def _right_only_row(l2, v2):
    """Row with an empty left column and a label/value in the right column."""
    return f"""
        <tr>
            <td style="{_LBL}"></td>
            <td style="{_VAL}"></td>
            <td style="{_RLBL}">{l2}</td>
            {_val_cell(v2)}
        </tr>"""


def _rich_text_inline(html):
    """Text Editor HTML (<div class="ql-editor"><p>..</p>..) as inline lines joined by
    <br>, so it starts right after the ": " instead of on the next line."""
    import re

    html = (html or '').strip()
    html = re.sub(r'(?i)<p\b[^>]*>\s*<br\s*/?>\s*</p\s*>', '</p>', html)  # empty paragraph
    html = re.sub(r'(?i)<br\s*/?>', '\n', html)
    html = re.sub(r'(?i)</p\s*>', '\n', html)
    html = re.sub(r'(?i)</?(div|p)\b[^>]*>', '', html)
    lines = [line.strip() for line in html.strip('\n').split('\n')]
    return '<br>'.join(lines)


def _sea_export_invoice_rows(doc, _d, _date):
    """Sea Export invoice shipping rows: export bill field names and
    Invoice No. & Date in place of L/C No. & Date."""
    inv_no      = _d('inv_no')
    inv_date    = _date('date_1')
    inv_combined = f"{inv_no} &amp; {inv_date}" if (inv_no or inv_date) else ''
    return (
        _row('Notify Party',        _d('notify_to'))
        + _row('Consignee',         _d('hbl_consignee'))
        + _row('Shipper',           _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'M/Vsl. Name',      _d('mv'))
        + _row('HBL Date',          _date('hbl_date'),        'Voyage',           _d('mv_voyage_no'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('Invoice No. &amp; Date', inv_combined,       'F/Vsl. Name',      _d('fv'))
        + _row('Port of Loading',   _d('port_of_loading'),   'FV Voyage No',     _d('fv__v_no'))
        + _row('Port of Discharge', _d('port_of_discharge'), 'Inco Terms',       _d('inco_term'))
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Total Weight', (str(doc.get('gross_weight') or 0))+' KG')
        + _row('Shipment Mode',     _d('mode'),              'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Shipping Line',     _d('shipping_line'),     'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _right_only_row('Total Container', int(doc.get('total_container') or 0))
        + _row('Goods Description', _rich_text_inline(doc.get('description_of_good')))
    )


def _air_export_invoice_rows(doc, _d, _date):
    """Air Export invoice shipping rows, using Export Air House Bill field names:
    carrier / flight, Invoice & Date, gross + chargeable weight; no vessel,
    container, shipment mode or shipping line rows."""
    inv_no       = _d('inv_no')
    inv_date     = _date('date_1')
    inv_combined = f"{inv_no} &amp; {inv_date}" if (inv_no or inv_date) else ''
    return (
        _row('Notify Party',        _d('notify_party'))
        + _row('Consignee',         _d('consignee'))
        + _row('Shipper',           _d('shipper'))
        + _row('HBL No',            _d('hbl_id'),            'Carrier Name',     _d('airline'))
        + _row('HBL Date',          _date('hbl_date'),        'Flight No.',       _d('flight_no'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('Invoice &amp; Date', inv_combined,           'Inco Terms',       _d('inco_term'))
        + _row('Port of Loading',   _d('port_of_loading'),   'Total Weight', (str(doc.get('hbl_gr_weight') or 0))+' KG')
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Chargeable Weight', (str(doc.get('chargeable_weight') or 0))+' KG')
        + _right_only_row('Volume CBM',      _d('hbl_vol_cbm'))
        + _right_only_row('Total (CTN/PKG)', int(doc.get('no_of_pkg') or 0))
        + _row('Goods Description', _rich_text_inline(doc.get('description_of_goods')))
    )


def _d2d_export_invoice_rows(doc, _d, _date):
    """D2D Export invoice shipping rows: Air Export layout, minus the rows Export
    D2D Bill has no field for (carrier, flight, invoice, inco terms, volume)."""
    return (
        _row('Notify Party',        _d('notify_party'))
        + _row('Consignee',         _d('consignee'))
        + _row('Shipper',           _d('shipper'))
        + _row('HBL No',            _d('hbl_id'),            'ETD',              _date('etd'))
        + _row('HBL Date',          _date('hbl_date'),        'ETA',              _date('eta'))
        + _row('MBL No',            _d('mbl_no'),            'Total Weight', (str(doc.get('gr_weight') or 0))+' KG')
        + _row('MBL Date',          _date('mbl_date'),        'Chargeable Weight', (str(doc.get('chargeable_weight') or 0))+' KG')
        + _row('Port of Loading',   _d('port_of_loading'),   'Total (CTN/PKG)',  int(doc.get('no_of_pkg') or 0))
        + _row('Port of Delivery',  _d('port_of_delivery'))
        + _row('Goods Description', _rich_text_inline(doc.get('cargo_description')))
    )


def get_invoice_usd_shipping_html(doc):
    """Shipping details section for Sea Import Invoice USD.

    Includes: Notify Party, Consignee, Shipper, all HBL/MBL/vessel fields,
    and Total Container. Shipment Mode / Weight / Goods Description are rendered
    separately in the invoice template.
    """
    doc = normalize_doc_for_invoice_shipping(doc)
    _d, _date = _make_helpers(doc)

    lc          = _d('lc')
    lc_date     = _d('lc_date')
    lc_combined = f"{lc} &amp; {lc_date}" if (lc or lc_date) else ''


    if doc.get('doctype') == 'Import Air House Bill':
        return _wrap_table(_air_import_invoice_rows(doc, _d, _date, lc_combined))
    if doc.get('doctype') == 'Import D2D Bill':
        return _wrap_table(_d2d_import_invoice_rows(doc, _d, _date, lc_combined))
    if doc.get('doctype') == 'Export Sea House Bill':
        return _wrap_table(_sea_export_invoice_rows(doc, _d, _date))
    if doc.get('doctype') == 'Export Air House Bill':
        return _wrap_table(_air_export_invoice_rows(doc, _d, _date))
    if doc.get('doctype') == 'Export D2D Bill':
        return _wrap_table(_d2d_export_invoice_rows(doc, _d, _date))

    rows = (
        _row('Notify Party',        _d('notify_to'))
        + _row('Consignee',         _d('hbl_consignee'))
        + _row('Shipper',           _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'M/Vsl. Name',      _d('mv'))
        + _row('HBL Date',          _date('hbl_date'),        'Voyage',           _d('mv_voyage_no'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('hbl_etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('L/C No. &amp; Date',lc_combined,             'F/Vsl. Name',      _d('fv'))
        + _row('Port of Loading',   _d('port_of_loading'),   'FV Voyage No',     _d('fv__v_no'))
        + _row('Port of Discharge', _d('port_of_discharge'), 'Inco Terms',       _d('inco_term'))
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Total Weight', (str(doc.get('hbl_weight') or 0))+' KG')
        + _row( 'Shipment Mode', (doc.get('custom_shipment_mode') or ""), 'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Shipping Line',     _d('shipping_line'),     'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _right_only_row('Total Container', int(doc.get('total_container_hbl') or 0))
        # Goods Description on its own row, value spanning the full width
        + _row('Goods Description', doc.get('description_of_good') or '')
    )
    return _wrap_table(rows)


def get_invoice_bdt_shipping_html(doc, container_volume=''):
    """Shipping details section for Sea Import Invoice BDT.

    Includes BDT-specific layout: Consignee fixed as MODHUMOTI BANK LIMITED,
    Container Volume, Shipment Mode, and Goods Description inline.
    """
    doc = normalize_doc_for_invoice_shipping(doc)
    _d, _date = _make_helpers(doc)

    lc          = _d('lc')
    lc_date     = _d('lc_date')
    lc_combined = f"{lc} &amp; {lc_date}" if (lc or lc_date) else ''

    if doc.get('doctype') == 'Import Air House Bill':
        return _wrap_table(_air_import_invoice_rows(doc, _d, _date, lc_combined))
    if doc.get('doctype') == 'Import D2D Bill':
        return _wrap_table(_d2d_import_invoice_rows(doc, _d, _date, lc_combined))
    if doc.get('doctype') == 'Export Sea House Bill':
        return _wrap_table(_sea_export_invoice_rows(doc, _d, _date))
    if doc.get('doctype') == 'Export Air House Bill':
        return _wrap_table(_air_export_invoice_rows(doc, _d, _date))
    if doc.get('doctype') == 'Export D2D Bill':
        return _wrap_table(_d2d_export_invoice_rows(doc, _d, _date))

    rows = (
        _row('Notify Party',        _d('notify_to'))
        + _row('Consignee',         _d('hbl_consignee'))
        + _row('Shipper',           _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'M/Vsl. Name',      _d('mv'))
        + _row('HBL Date',          _date('hbl_date'),        'Voyage',           _d('mv_voyage_no'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('hbl_etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('L/C No. &amp; Date',lc_combined,             'F/Vsl. Name',      _d('fv'))
        + _row('Port of Loading',   _d('port_of_loading'),   'FV Voyage No',     _d('fv__v_no'))
        + _row('Port of Discharge', _d('port_of_discharge'), 'Inco Terms',       _d('inco_term'))
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Total Weight', (str(doc.get('hbl_weight') or 0))+' KG')
        + _row( 'Shipment Mode', (doc.get('custom_shipment_mode') or ""), 'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Shipping Line',     _d('shipping_line'),     'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _right_only_row('Total Container', int(doc.get('total_container_hbl') or 0))
        # Goods Description on its own row, value spanning the full width
        + _row('Goods Description', doc.get('description_of_good') or '')
    )
    return _wrap_table(rows)


def get_fc_shipping_html(doc, format_date_fn=None):
    """Shipping details section for FC / To Whom It May Concern.

    Same layout as Invoice USD but with optional date formatting applied to
    HBL Date, HBL ETD, MBL Date, and ETA fields.
    """
    _d, _date = _make_helpers(doc, format_date_fn)

    lc          = _d('lc')
    lc_date     = _d('lc_date')
    lc_combined = f"{lc} &amp; {lc_date}" if (lc or lc_date) else ''

    rows = (
        _row('Notify Party',        _d('notify_to'))
        + _row('Consignee',         _d('hbl_consignee'))
        + _row('Shipper',           _d('hbl_shipper'))
        + _row('HBL No',            _d('hbl_id'),            'M/Vsl. Name',      _d('mv'))
        + _row('HBL Date',          _date('hbl_date'),        'Voyage',           _d('mv_voyage_no'))
        + _row('MBL No',            _d('mbl_no'),            'ETD',              _date('hbl_etd'))
        + _row('MBL Date',          _date('mbl_date'),        'ETA',              _date('eta'))
        + _row('L/C No. &amp; Date',lc_combined,             'F/Vsl. Name',      _d('fv'))
        + _row('Port of Loading',   _d('port_of_loading'),   'FV Voyage No',     _d('fv__v_no'))
        + _row('Port of Discharge', _d('port_of_discharge'), 'Inco Terms',       _d('inco_term'))
        + _row('Port of Delivery',  _d('port_of_delivery'),  'Volume CBM',       _d('hbl_vol_cbm'))
        + _row('Shipping Line',     _d('shipping_line'),     'Total (CTN/PKG)',  int(doc.get('no_of_pkg_hbl') or 0))
        + _row('Total Container',   int(doc.get('total_container_hbl') or 0))
    )
    return _wrap_table(rows)


# Legacy alias kept for any callers not yet updated.
def get_shipping_details_html(doc, format_date_fn=None):
    return get_fc_shipping_html(doc, format_date_fn)


# Minimal body CSS (optional). Do not use position:fixed for footers — wkhtmltopdf
# splits/scales them badly; use merge_fastrack_wkhtml_pdf_options() instead.
FASTTRACK_PDF_MAIN_CSS = """
.ft-pdf-main {
    box-sizing: border-box;
}
"""

# Charges table of the HBL sales invoices (USD and BDT). Compact cells and a
# one-line-per-container rowspan cell keep the whole table, Total included, on
# the first page: wkhtmltopdf cannot split a rowspan cell across pages.
INVOICE_CHARGES_TABLE_CSS = """
.charges-table {
    width: 100%;
    border-collapse: collapse;
    text-align: center;
    font-size: 10px;
    line-height: 1.2;
    border: 1px solid black;
}
.charges-table th,
.charges-table td {
    border: 1px solid black;
    padding: 3px 4px !important;
}
.charges-table th {
    background-color: #f2f2f2;
    font-weight: bold;
}
.charges-table td.container-cell {
    white-space: nowrap;
    text-align: center;
    vertical-align: middle;
    font-size: 9.5px;
}
.charges-table tr {
    page-break-inside: avoid;
}
"""

# Standalone document for wkhtmltopdf --footer-html (avoids print.bundle.css).
FASTTRACK_WKHTML_FOOTER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0 !important;
    padding: 0 !important;
    width: 100%;
  }
  body {
    font-family: Vendura, Verdana, Helvetica, sans-serif !important;
    font-size: 8px !important;
    line-height: 1.15 !important;
    color: #000 !important;
    text-align: center;
  }
  p {
    margin: 0 0 0.35mm 0 !important;
    padding: 0 !important;
    font-family: Vendura, Verdana, Helvetica, sans-serif !important;
    font-size: 8px !important;
    line-height: 1.15 !important;
    font-weight: normal !important;
    white-space: nowrap !important;
  }
  p:last-child { margin-bottom: 0 !important; }
  strong {
    font-family: Vendura, Verdana, Helvetica, sans-serif !important;
    font-size: 8px !important;
    font-weight: bold !important;
  }
</style>
</head>
<body>
<p><strong>DHAKA OFFICE:</strong> HOUSE# 11(7th Floor), ROAD# 4, BLOCK # F, BANANI, DHAKA -1213, BANGLADESH. Tel: +880-2-8836368, Fax: +880-2-8836374</p>
<p><strong>CHITTAGONG OFFICE:</strong> 259B/A, HARUN BHABON (1st Floor), BADAMTOLI, SK. MUJIB ROAD, AGRABAD C/A, CHITTAGONG. Tel: +880-31-2527634</p>
</body>
</html>
"""


def _write_fastrack_footer_html_path():
    path = os.path.join(
        '/tmp',
        'ft-pdf-footer-{0}.html'.format(frappe.generate_hash(length=10)),
    )
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(FASTTRACK_WKHTML_FOOTER_HTML)
    return path


# Font size for all text in every Fastrack report PDF
FASTTRACK_PDF_FONT_SIZE = '12px'

# Top page margin for every Fastrack report PDF (space for pre-printed letterhead)
FASTTRACK_PDF_MARGIN_TOP = '38.1mm'  # 1.5 inch (wkhtmltopdf rejects the 'in' unit)


def get_fastrack_image_data_uri(filename):
    """public/images/<filename> as a base64 data URI, so wkhtmltopdf embeds it
    without fetching anything over the network."""
    import base64

    path = frappe.get_app_path('fastrack_erp', 'public', 'images', filename)
    with open(path, 'rb') as f:
        return 'data:image/jpeg;base64,' + base64.b64encode(f.read()).decode()


def merge_fastrack_wkhtml_pdf_options(extra=None):
    """Native wkhtml footer (correct size, no page-split). Pass orientation etc. in extra."""
    opts = {
        'footer-html': _write_fastrack_footer_html_path(),
        'footer-spacing': '2',
        'margin-top': FASTTRACK_PDF_MARGIN_TOP,
        'margin-bottom': '18mm',
    }
    if extra:
        opts.update(extra)
    return opts


def get_fastrack_pdf(html, options=None, font_size=FASTTRACK_PDF_FONT_SIZE, fit_to_one_page=False):
    """frappe get_pdf that keeps our page margins.

    frappe resets margin-top / margin-bottom to 15mm when the HTML has no
    #header-html / #footer-html element, but honours margins declared on a
    `.print-format { ... }` rule — so declare them there.

    font_size: forced size for all text; None keeps the template's own sizes.
    fit_to_one_page: scale the page down (5% steps, min 50%) until it fits one page.
    """
    import re

    from frappe.utils.pdf import get_pdf

    options = dict(options or {})
    margins = "".join(
        f"{key}: {options[key]}; "
        for key in ("margin-top", "margin-bottom")
        if options.get(key)
    )
    if margins:
        # appended, not prepended: content before <!DOCTYPE> drops the doctype and
        # renders in quirks mode (table cells stop inheriting the body font size)
        html += f"<style>.print-format {{ {margins}}}</style>"
    if font_size:
        html += f"<style>body, body * {{ font-size: {font_size} !important; }}</style>"
    if not fit_to_one_page:
        return get_pdf(html, options=options)

    # frappe deletes the footer temp file after each render, so make a fresh one per pass
    base = {k: v for k, v in options.items() if k != "footer-html"}
    for step in range(11):
        zoom = round(1 - step * 0.05, 2)
        pdf = get_pdf(html, options=merge_fastrack_wkhtml_pdf_options({**base, "zoom": str(zoom)}))
        if len(re.findall(rb"/Type\s*/Page[^s]", pdf)) <= 1:
            break
    return pdf
