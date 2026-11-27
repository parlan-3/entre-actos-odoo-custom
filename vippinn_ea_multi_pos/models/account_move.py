from odoo import _, api, models
from odoo.exceptions import ValidationError
from odoo.addons.l10n_latam_invoice_document.models.account_move import (
    AccountMove as LatamAccountMove,
)


class AccountMove(models.Model):
    _inherit = "account.move"

    def _l10n_ar_is_multi_pos(self):
        self.ensure_one()
        return bool(
            self.journal_id.l10n_ar_multi_pos
            and self.l10n_latam_use_documents
            and self.country_code == "AR"
        )

    @api.depends("journal_id.l10n_ar_multi_pos")
    def _compute_l10n_latam_manual_document_number(self):
        return super()._compute_l10n_latam_manual_document_number()

    def _is_manual_document_number(self):
        # RF-3: en los diarios marcados el número se carga siempre a mano,
        # también en la nota de crédito que se genera desde la factura.
        if self._l10n_ar_is_multi_pos():
            return True
        return super()._is_manual_document_number()

    @api.onchange("l10n_latam_document_type_id", "l10n_latam_document_number", "partner_id")
    def _inverse_l10n_latam_document_number(self):
        # RF-2: l10n_ar compara el punto de venta del número con el del diario y,
        # según haya o no comprobantes publicados, cambia el punto de venta del
        # diario o rechaza el número. En los diarios marcados se aplica solo el
        # comportamiento base de l10n_latam (formatear el número y armar el nombre).
        multi_pos = self.filtered(lambda m: m._l10n_ar_is_multi_pos())
        super(AccountMove, self - multi_pos)._inverse_l10n_latam_document_number()
        if multi_pos:
            LatamAccountMove._inverse_l10n_latam_document_number(multi_pos)

    @api.constrains("name", "state", "journal_id")
    def _check_l10n_ar_multi_pos_unique(self):
        # RF-2: el mismo tipo + punto de venta + número no puede repetirse en la
        # empresa, aunque esté en otro diario de ventas marcado.
        to_check = self.filtered(
            lambda m: m.state == "posted"
            and m.name
            and m.name != "/"
            and m.l10n_latam_document_type_id
            and m._l10n_ar_is_multi_pos()
        )
        for move in to_check:
            duplicate = self.search([
                ("id", "!=", move.id),
                ("state", "=", "posted"),
                ("company_id", "=", move.company_id.id),
                ("journal_id.type", "=", "sale"),
                ("l10n_latam_document_type_id", "=", move.l10n_latam_document_type_id.id),
                ("name", "=", move.name),
            ], limit=1)
            if duplicate:
                raise ValidationError(_(
                    "El comprobante %(name)s ya está registrado en la empresa %(company)s "
                    "(diario %(journal)s).",
                    name=move.name,
                    company=move.company_id.name,
                    journal=duplicate.journal_id.display_name,
                ))
