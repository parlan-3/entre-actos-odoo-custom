"""Rename the journal flag l10n_ar_multi_pos to l10n_ar_vippinn_multi_pos, keeping its values."""

from odoo.tools.sql import column_exists, rename_column

OLD, NEW = "l10n_ar_multi_pos", "l10n_ar_vippinn_multi_pos"


def migrate(cr, version):
    if not column_exists(cr, "account_journal", OLD) or column_exists(cr, "account_journal", NEW):
        return
    rename_column(cr, "account_journal", OLD, NEW)
    cr.execute(
        "UPDATE ir_model_fields SET name = %s WHERE model = 'account.journal' AND name = %s",
        (NEW, OLD),
    )
    cr.execute(
        "UPDATE ir_model_data SET name = %s WHERE module = 'vippinn_ea_multi_pos' AND model = 'ir.model.fields' "
        "AND name = %s",
        (f"field_account_journal__{NEW}", f"field_account_journal__{OLD}"),
    )
