from odoo import api, fields, models
from odoo.exceptions import ValidationError

# ARCA point of sale systems that do not issue through the web service: the number comes with the
# external document (pre-printed book or ARCA online invoice).
MULTI_POS_SYSTEMS = ("II_IM", "RLI_RLM")


class AccountJournal(models.Model):
    _inherit = "account.journal"

    l10n_ar_vippinn_multi_pos = fields.Boolean(
        string="Several Points of Sale (external)",
        help="Argentina (DEV-19): the journal registers documents issued outside Odoo with different "
        "points of sale. The document number is always typed with its point of sale (for example "
        "00012-00000345), it is not checked against the point of sale of the journal and the journal's "
        "point of sale does not change.",
    )

    @api.constrains("l10n_ar_vippinn_multi_pos", "type", "l10n_ar_is_pos", "l10n_ar_afip_pos_system")
    def _check_l10n_ar_vippinn_multi_pos(self):
        for journal in self.filtered("l10n_ar_vippinn_multi_pos"):
            if (
                journal.type != "sale"
                or not journal.l10n_ar_is_pos
                or journal.l10n_ar_afip_pos_system not in MULTI_POS_SYSTEMS
            ):
                raise ValidationError(
                    self.env._(
                        'The journal %(journal)s cannot use "Several Points of Sale (external)": only sale '
                        "journals of Argentina that use documents and whose point of sale system is not "
                        "electronic (pre-printed invoice or online invoice).",
                        journal=journal.display_name,
                    )
                )
