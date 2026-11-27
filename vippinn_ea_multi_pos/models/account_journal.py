from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

# Sistemas de punto de venta ARCA que no emiten por web service: el número lo
# trae el comprobante externo (talonario preimpreso o factura en línea de ARCA).
MULTI_POS_SYSTEMS = ("II_IM", "RLI_RLM")


class AccountJournal(models.Model):
    _inherit = "account.journal"

    l10n_ar_multi_pos = fields.Boolean(
        string="Varios puntos de venta (externo)",
        help="Argentina (DEV-19): el diario registra comprobantes emitidos fuera de Odoo "
        "con distintos puntos de venta. El número del comprobante se carga siempre a mano "
        "con su punto de venta (por ejemplo 00012-00000345), no se valida contra el punto "
        "de venta del diario y el punto de venta del diario no se modifica.",
    )

    @api.constrains("l10n_ar_multi_pos", "type", "l10n_ar_is_pos", "l10n_ar_afip_pos_system")
    def _check_l10n_ar_multi_pos(self):
        for journal in self.filtered("l10n_ar_multi_pos"):
            if (
                journal.type != "sale"
                or not journal.l10n_ar_is_pos
                or journal.l10n_ar_afip_pos_system not in MULTI_POS_SYSTEMS
            ):
                raise ValidationError(_(
                    "El diario %(journal)s no puede usar \"Varios puntos de venta (externo)\": "
                    "solo se permite en diarios de venta de Argentina que usan documentos y "
                    "cuyo sistema de punto de venta no es electrónico (factura preimpresa o "
                    "factura en línea).",
                    journal=journal.display_name,
                ))
