from collections import defaultdict

from odoo import api, models
from odoo.addons.l10n_latam_invoice_document.models.account_move import (
    AccountMove as LatamAccountMove,
)
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = "account.move"

    def _l10n_ar_is_multi_pos(self):
        self.ensure_one()
        return bool(
            self.journal_id.l10n_ar_vippinn_multi_pos and self.l10n_latam_use_documents and self.country_code == "AR"
        )

    @api.depends("journal_id.l10n_ar_vippinn_multi_pos")
    def _compute_l10n_latam_manual_document_number(self):
        return super()._compute_l10n_latam_manual_document_number()

    def _is_manual_document_number(self):
        # RF-3: in the flagged journals the number is always typed, also on the credit note
        # created from the invoice.
        if self._l10n_ar_is_multi_pos():
            return True
        return super()._is_manual_document_number()

    @api.onchange("l10n_latam_document_type_id", "l10n_latam_document_number", "partner_id")
    def _inverse_l10n_latam_document_number(self):
        # RF-2: l10n_ar compares the point of sale of the number with the journal's and, depending
        # on whether there are posted documents, changes the journal's point of sale or refuses the
        # number (l10n_ar/models/account_move.py). In the flagged journals only the base behavior of
        # l10n_latam applies (format the number and build the name).
        # NOTE: calling the l10n_latam method directly skips any override placed between
        # l10n_latam and this module (today only l10n_ar's, checked in Odoo 19, ADHOC and
        # Enterprise). Review it when a module adds one.
        multi_pos = self.filtered(lambda m: m._l10n_ar_is_multi_pos())
        super(AccountMove, self - multi_pos)._inverse_l10n_latam_document_number()
        if multi_pos:
            LatamAccountMove._inverse_l10n_latam_document_number(multi_pos)

    # ------------------------------------------------------------------
    # RF-2: duplicates (document type + point of sale + number) per company
    # ------------------------------------------------------------------
    def _l10n_ar_vippinn_multi_pos_duplicates(self):
        """{move: duplicate} among the posted sale documents of the company, in one query.

        Runs as superuser: the record rules of other modules (for instance the restricted
        accounting circuits of nexar) must not hide an existing document.
        """
        to_check = self.filtered(
            lambda m: m.name and m.name != "/" and m.l10n_latam_document_type_id and m._l10n_ar_is_multi_pos()
        )
        if not to_check:
            return {}
        keys = defaultdict(lambda: self.browse())
        for move in to_check:
            keys[(move.company_id.id, move.l10n_latam_document_type_id.id, move.name)] |= move
        candidates = (
            self.sudo()
            .with_context(active_test=False)
            .search(
                [
                    ("state", "=", "posted"),
                    ("journal_id.type", "=", "sale"),
                    ("company_id", "in", list({key[0] for key in keys})),
                    ("l10n_latam_document_type_id", "in", list({key[1] for key in keys})),
                    ("name", "in", list({key[2] for key in keys})),
                ]
            )
        )
        result = {}
        for candidate in candidates:
            key = (candidate.company_id.id, candidate.l10n_latam_document_type_id.id, candidate.name)
            for move in keys.get(key, self.browse()):
                if move.id != candidate.id:
                    result[move] = candidate
        # Duplicates inside the batch being posted.
        for moves in keys.values():
            if len(moves) > 1:
                for move in moves[1:]:
                    result.setdefault(move, moves[0])
        return result

    def _raise_l10n_ar_vippinn_multi_pos_duplicates(self, duplicates):
        move, duplicate = next(iter(duplicates.items()))
        raise ValidationError(
            self.env._(
                "The document %(name)s is already registered in the company %(company)s (journal %(journal)s).",
                name=move.name,
                company=move.company_id.name,
                journal=duplicate.sudo().journal_id.display_name,
            )
        )

    def _post(self, soft=True):
        # Checked before posting so that a duplicate in the same journal gets this message
        # instead of the database error of the unique index (account_move_unique_name).
        duplicates = self._l10n_ar_vippinn_multi_pos_duplicates()
        if duplicates:
            self._raise_l10n_ar_vippinn_multi_pos_duplicates(duplicates)
        return super()._post(soft)

    @api.constrains("name", "state", "journal_id")
    def _check_l10n_ar_vippinn_multi_pos_unique(self):
        duplicates = self.filtered(lambda m: m.state == "posted")._l10n_ar_vippinn_multi_pos_duplicates()
        if duplicates:
            self._raise_l10n_ar_vippinn_multi_pos_duplicates(duplicates)
