from odoo.addons.l10n_ar.tests.common import TestArCommon
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged


@tagged("post_install_l10n", "post_install", "-at_install")
class TestMultiPos(TestArCommon):
    """Casos de validación de DEV-19 (CV-19.x)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.res_partner_adhoc
        cls.journal_multi = cls._create_journal(
            "preprinted", data={"l10n_ar_afip_pos_number": 1, "code": "VMP", "l10n_ar_vippinn_multi_pos": True}
        )
        cls.journal_std = cls._create_journal("preprinted", data={"l10n_ar_afip_pos_number": 2, "code": "VST"})

    def _create_doc(self, journal, number, move_type="out_invoice", doc_type="invoice_a", post=True):
        move = self._create_invoice_ar(
            move_type=move_type,
            partner_id=self.partner,
            journal_id=journal,
            l10n_latam_document_type_id=self.document_type[doc_type],
            l10n_latam_document_number=number,
        )
        if post:
            move.action_post()
        return move

    def test_cv_19_1_first_credit_note_other_pos(self):
        """CV-19.1: con publicados en el diario, la primera NC-A con otro PdV se acepta."""
        self._create_doc(self.journal_multi, "00001-00000001")
        credit_note = self._create_doc(
            self.journal_multi, "00090-00000001", move_type="out_refund", doc_type="credit_note_a"
        )
        self.assertEqual(credit_note.state, "posted")
        self.assertEqual(credit_note.name, "NC-A 00090-00000001")
        self.assertEqual(self.journal_multi.l10n_ar_afip_pos_number, 1)

    def test_cv_19_2_new_journal_keeps_pos(self):
        """CV-19.2: diario sin publicados, dos PdV distintos; el PdV del diario no cambia."""
        inv_12 = self._create_doc(self.journal_multi, "00012-00000345")
        inv_90 = self._create_doc(self.journal_multi, "00090-00000007")
        self.assertEqual(inv_12.name, "FA-A 00012-00000345")
        self.assertEqual(inv_90.name, "FA-A 00090-00000007")
        self.assertEqual(self.journal_multi.l10n_ar_afip_pos_number, 1)

    def test_cv_19_3_duplicate_rejected(self):
        """CV-19.3: el mismo tipo + PdV + número no se puede publicar dos veces."""
        self._create_doc(self.journal_multi, "00012-00000345")
        duplicate = self._create_doc(self.journal_multi, "00012-00000345", post=False)
        with self.assertRaises(ValidationError):
            duplicate.action_post()

    def test_cv_19_3b_duplicate_rejected_other_journal(self):
        """CV-19.3: también se rechaza si el duplicado está en otro diario marcado de la empresa."""
        other = self._create_journal(
            "preprinted", data={"l10n_ar_afip_pos_number": 3, "code": "VMP2", "l10n_ar_vippinn_multi_pos": True}
        )
        self._create_doc(self.journal_multi, "00012-00000345")
        duplicate = self._create_doc(other, "00012-00000345", post=False)
        with self.assertRaisesRegex(ValidationError, "already registered"):
            duplicate.action_post()

    def test_cv_19_3c_duplicate_hidden_by_record_rules(self):
        """CV-19.3: el duplicado se detecta aunque el usuario no pueda ver el comprobante existente."""
        self._create_doc(self.journal_multi, "00012-00000777")
        other = self._create_journal(
            "preprinted", data={"l10n_ar_afip_pos_number": 5, "code": "VMP5", "l10n_ar_vippinn_multi_pos": True}
        )
        rule = self.env["ir.rule"].create(
            {
                "name": "DEV-19 test: hide journal VMP",
                "model_id": self.env.ref("account.model_account_move").id,
                "domain_force": f"[('journal_id', '!=', {self.journal_multi.id})]",
            }
        )
        user = self.env["res.users"].create(
            {
                "name": "DEV-19 billing",
                "login": "ea_dev19_billing",
                "group_ids": [
                    (6, 0, [self.env.ref("account.group_account_invoice").id, self.env.ref("base.group_user").id])
                ],
                "company_id": self.company_ri.id,
                "company_ids": [(6, 0, self.company_ri.ids)],
            }
        )
        duplicate = self._create_doc(other, "00012-00000777", post=False)
        self.assertTrue(rule)
        self.assertFalse(
            self.env["account.move"].with_user(user).search([("journal_id", "=", self.journal_multi.id)]),
            "the rule hides the existing document",
        )
        # The search itself must not depend on the user's record rules.
        self.assertTrue(duplicate.with_user(user)._l10n_ar_vippinn_multi_pos_duplicates())
        with self.assertRaisesRegex(ValidationError, "already registered"):
            duplicate.with_user(user).action_post()

    def test_batch_post_duplicates(self):
        """Dos comprobantes iguales en el mismo lote (importación masiva): se rechaza."""
        first = self._create_doc(self.journal_multi, "00012-00000888", post=False)
        second = self._create_doc(self.journal_multi, "00012-00000888", post=False)
        with self.assertRaisesRegex(ValidationError, "already registered"):
            (first + second).action_post()

    def test_cv_19_4_same_number_two_pos(self):
        """CV-19.4: el mismo número en dos PdV distintos se acepta."""
        inv_a = self._create_doc(self.journal_multi, "00012-00000001")
        inv_b = self._create_doc(self.journal_multi, "00090-00000001")
        self.assertEqual((inv_a | inv_b).mapped("state"), ["posted", "posted"])

    def test_cv_19_5_credit_note_button_manual_number(self):
        """CV-19.5: la NC creada desde la factura lleva el número externo que se carga en el asistente."""
        invoice = self._create_doc(self.journal_multi, "00012-00000010")
        wizard = (
            self.env["account.move.reversal"]
            .with_context(active_model="account.move", active_ids=invoice.ids)
            .create(
                {
                    "journal_id": self.journal_multi.id,
                    "reason": "CV-19.5",
                    "l10n_latam_document_number": "00090-00000003",
                }
            )
        )
        self.assertTrue(wizard.l10n_latam_manual_document_number)
        credit_note = self.env["account.move"].browse(wizard.refund_moves()["res_id"])
        self.assertTrue(credit_note.l10n_latam_manual_document_number)
        credit_note.action_post()
        self.assertEqual(credit_note.name, "NC-A 00090-00000003")
        self.assertEqual(self.journal_multi.l10n_ar_afip_pos_number, 1)

    def test_cv_19_7_standard_journal_unchanged(self):
        """CV-19.7: en un diario sin la marca sigue el control estándar de l10n_ar."""
        self.assertFalse(self.journal_std.l10n_ar_vippinn_multi_pos)
        first = self._create_invoice_ar(partner_id=self.partner, journal_id=self.journal_std)
        first.action_post()
        self.assertEqual(first.name, "FA-A 00002-00000001")
        with self.assertRaises(UserError):
            self._create_doc(
                self.journal_std, "00090-00000001", move_type="out_refund", doc_type="credit_note_a", post=False
            )

    def test_journal_flag_only_non_electronic_sale(self):
        """RF-1: la marca no se permite en diarios electrónicos."""
        with self.assertRaises(ValidationError):
            self._create_journal(
                "preprinted",
                data={
                    "l10n_ar_afip_pos_number": 4,
                    "code": "VEL",
                    "l10n_ar_afip_pos_system": "RAW_MAW",
                    "l10n_ar_vippinn_multi_pos": True,
                },
            )
