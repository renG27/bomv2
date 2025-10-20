from odoo import models, fields

class BomRejectionWizard(models.TransientModel):
    _name = 'bom.rejection.wizard'
    _description = 'BOM Rejection Reason Wizard'

    rejection_reason = fields.Text(string='Rejection Reason', required=True)

    def action_confirm_rejection(self):
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')
        record = self.env[active_model].browse(active_id)
        
        # Kirim pesan ke chatter
        record.message_post(body=f"Rejected with reason: {self.rejection_reason}")
        
        # Ubah status dan simpan alasan penolakan
        record.write({
            'state': 'rejected',
            'rejection_reason': self.rejection_reason, # <--- TAMBAHKAN INI
            'is_validated': False
        })