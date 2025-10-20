from odoo import models, fields, api
from odoo.exceptions import UserError

class BomDevelopment(models.Model):
    _name = 'bom.development'
    _description = 'BOM Development Worksheet'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default='New')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('rejected', 'Rejected'),
        ('generated', 'Generated')],
        string='Status', default='draft', readonly=True, copy=False, tracking=True)

    is_validated = fields.Boolean(string="Is Validated", default=False, copy=False, readonly=True)

    # --- Field di bawah ini sekarang memiliki states readonly ---
    project_id = fields.Many2one('project.project', string='Project', ondelete='restrict', states={'draft': [('readonly', False)]}, readonly=True)
    task_id = fields.Many2one('project.task', string='Task', ondelete='restrict', states={'draft': [('readonly', False)]}, readonly=True)

    internal_reference = fields.Char(string='Internal Reference', states={'draft': [('readonly', False)]}, readonly=True)
    product_name = fields.Char(string='Product Name', states={'draft': [('readonly', False)]}, readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True, tracking=True)
    creation_status = fields.Selection([
        ('new', 'New'),
        ('existing', 'Existing')],
        string='Status', readonly=True, copy=False)
    is_main_product_available = fields.Boolean(compute='_compute_is_main_product_available')

    bom_reference = fields.Char('BoM Reference', states={'draft': [('readonly', False)]}, readonly=True)
    product_qty = fields.Float('Quantity', default=1.0, states={'draft': [('readonly', False)]}, readonly=True)
    bom_type = fields.Selection([
        ('normal', 'Manufacture this product'),
        ('phantom', 'Kit')],
        'BoM Type', default='normal', required=True, states={'draft': [('readonly', False)]}, readonly=True)
    picking_type_id = fields.Many2one(
        'stock.picking.type',
        string='Operation',
        domain=[('code', '=', 'mrp_operation')],
        states={'draft': [('readonly', False)]}, readonly=True
    )
    rejection_reason = fields.Text(string='Last Rejection Reason', readonly=True, copy=False)

    line_ids = fields.One2many('bom.development.line', 'development_id', string='Components', states={'draft': [('readonly', False)]}, readonly=True)

    @api.onchange('line_ids', 'internal_reference')
    def _onchange_reset_validation(self):
        self.is_validated = False

    @api.depends('internal_reference')
    def _compute_is_main_product_available(self):
        for record in self:
            if record.internal_reference:
                record.is_main_product_available = self.env['product.product'].search_count(
                    [('default_code', '=', record.internal_reference)]
                ) > 0
            else:
                record.is_main_product_available = False

    @api.onchange('internal_reference')
    def _onchange_main_internal_reference(self):
        self.product_id = False
        self.creation_status = False
        if self.internal_reference:
            product = self.env['product.product'].search(
                [('default_code', '=', self.internal_reference)], limit=1
            )
            if product:
                self.product_name = product.name

    def action_validate_products(self):
        if self.internal_reference and not self.product_id:
            product = self.env['product.product'].search([('default_code', '=', self.internal_reference)], limit=1)
            if product:
                self.product_id = product.id
                self.creation_status = 'existing'
        self.line_ids._link_existing_product()
        all_lines_linked = all(line.product_id or not line.is_product_available for line in self.line_ids)
        if all_lines_linked:
            self.is_validated = True
        else:
            raise UserError("Masih ada komponen baru yang belum dibuat. Klik ikon Gear (⚙️) untuk setiap komponen baru sebelum validasi.")

    def action_submit(self):
        if not self.is_validated:
            raise UserError("Anda harus menekan tombol 'Validate & Link Products' terlebih dahulu sebelum submit.")
        self.write({'state': 'submitted'})

    def action_approve_generate(self):
        self.write({'state': 'generated'})

    def action_reject(self):
        return {
            'name': 'Rejection Reason',
            'type': 'ir.actions.act_window',
            'res_model': 'bom.rejection.wizard',
            'view_mode': 'form',
            'target': 'new',
        }

    def action_set_to_draft(self):
        self.write({'state': 'draft', 'rejection_reason': False})

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('bom.development') or 'New'
        return super(BomDevelopment, self).create(vals)

    def action_open_main_product_view(self):
        self.ensure_one()
        return {
            'name': 'Finished Product Details',
            'type': 'ir.actions.act_window',
            'res_model': 'product.product',
            'view_mode': 'form',
            'res_id': self.product_id.id,
            'target': 'new',
            'flags': {'mode': 'readonly'},
        }

    def action_open_main_product_edit(self):
        self.ensure_one()
        if not self.product_id:
            if not self.product_name:
                raise UserError(f"Untuk produk jadi baru '{self.internal_reference}', Anda harus mengisi Product Name terlebih dahulu.")
            new_product = self.env['product.product'].create({
                'name': self.product_name,
                'default_code': self.internal_reference,
                'type': 'product',
            })
            self.product_id = new_product.id
            self.creation_status = 'new'
        return {
            'name': 'Set Finished Product Details',
            'type': 'ir.actions.act_window',
            'res_model': 'product.product',
            'view_mode': 'form',
            'res_id': self.product_id.id,
            'target': 'new',
        }

class BomDevelopmentLine(models.Model):
    _name = 'bom.development.line'
    _description = 'BOM Development Line'
    
    development_id = fields.Many2one('bom.development', string='BOM Development', ondelete='cascade')
    internal_reference = fields.Char(string='Internal Reference', required=True)
    product_name = fields.Char(string='Component Name')
    product_id = fields.Many2one('product.product', string='Component Product', readonly=True)
    quantity = fields.Float(string='Quantity', default=1.0)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure')
    creation_status = fields.Selection([
        ('new', 'New'),
        ('existing', 'Existing')],
        string='Status', readonly=True, copy=False)
    is_product_available = fields.Boolean(compute='_compute_is_product_available')

    @api.depends('internal_reference', 'product_id')
    def _compute_is_product_available(self):
        for line in self:
            if line.product_id:
                line.is_product_available = True
            elif line.internal_reference:
                line.is_product_available = self.env['product.product'].search_count(
                    [('default_code', '=', line.internal_reference)]
                ) > 0
            else:
                line.is_product_available = False

    @api.onchange('internal_reference')
    def _onchange_internal_reference(self):
        self.product_id = False
        self.creation_status = False
        if self.internal_reference:
            product = self.env['product.product'].search(
                [('default_code', '=', self.internal_reference)], limit=1
            )
            if product:
                self.product_name = product.name
                self.uom_id = product.uom_id.id

    def _link_existing_product(self):
        for line in self:
            if line.internal_reference and not line.product_id:
                product = self.env['product.product'].search([('default_code', '=', line.internal_reference)], limit=1)
                if product:
                    line.product_id = product.id
                    line.creation_status = 'existing'

    def action_open_product_details(self):
        self.ensure_one()
        return {
            'name': 'Product Details',
            'type': 'ir.actions.act_window',
            'res_model': 'product.product',
            'view_mode': 'form',
            'res_id': self.product_id.id,
            'target': 'new',
            'flags': {'mode': 'readonly'},
        }

    def action_create_and_open_product(self):
        self.ensure_one()
        if not self.product_id:
            if not self.product_name or not self.uom_id:
                raise UserError(f"Untuk referensi baru '{self.internal_reference}', Anda harus mengisi Nama Komponen dan UoM terlebih dahulu.")
            new_product = self.env['product.product'].create({
                'name': self.product_name,
                'default_code': self.internal_reference,
                'type': 'product',
                'uom_id': self.uom_id.id,
                'uom_po_id': self.uom_id.id,
            })
            self.product_id = new_product.id
            self.creation_status = 'new'
        return {
            'name': 'Set New Product Details',
            'type': 'ir.actions.act_window',
            'res_model': 'product.product',
            'view_mode': 'form',
            'res_id': self.product_id.id,
            'target': 'new',
        }

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        for line in lines:
            if line.development_id:
                msg = f"""<b>Component Added:</b>
                         <ul>
                             <li>Product: [{line.internal_reference}] {line.product_name or ''}</li>
                             <li>Quantity: {line.quantity} {line.uom_id.name or ''}</li>
                         </ul>"""
                line.development_id.message_post(body=msg)
        return lines

    def unlink(self):
        for line in self:
            if line.development_id:
                msg = f"""<b>Component Removed:</b>
                         <ul>
                             <li>Product: [{line.internal_reference}] {line.product_name or ''}</li>
                             <li>Quantity: {line.quantity} {line.uom_id.name or ''}</li>
                         </ul>"""
                line.development_id.message_post(body=msg)
        return super().unlink()