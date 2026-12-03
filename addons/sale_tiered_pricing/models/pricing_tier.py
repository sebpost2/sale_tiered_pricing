from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SalePricingTier(models.Model):
    _name = "sale.pricing.tier"
    _description = "Sale Pricing Tier"
    _order = "min_qty asc"

    name = fields.Char(required=True)
    min_qty = fields.Float(string="Minimum Quantity", required=True, default=0.0)
    discount_percent = fields.Float(string="Discount (%)", required=True, default=0.0)

    @api.constrains("min_qty", "discount_percent")
    def _check_tier_values(self):
        for tier in self:
            if tier.min_qty < 0:
                raise ValidationError(_("The minimum quantity of a pricing tier cannot be negative."))
            if not 0 <= tier.discount_percent <= 100:
                raise ValidationError(_("The discount of a pricing tier must be between 0 and 100."))
            # Two tiers on the same threshold would leave the match to database row order.
            if self.search_count([("min_qty", "=", tier.min_qty), ("id", "!=", tier.id)]):
                raise ValidationError(
                    _("Another pricing tier already starts at quantity %(qty)s.", qty=tier.min_qty)
                )

    def _trigger_line_rematch(self):
        # Draft quotations only: changing the ladder must never re-price a sent or confirmed order.
        lines = self.env["sale.order.line"].search([("state", "=", "draft")])
        # Queues tier_id (depends on the quantity) and discount (depends on tier_id) for recompute.
        lines.modified(["product_uom_qty", "tier_id"])

    @api.model_create_multi
    def create(self, vals_list):
        tiers = super().create(vals_list)
        tiers._trigger_line_rematch()
        return tiers

    def write(self, vals):
        res = super().write(vals)
        # The only path by which a tier edit reaches order lines (see SaleOrderLine._compute_discount).
        if "min_qty" in vals or "discount_percent" in vals:
            self._trigger_line_rematch()
        return res

    def unlink(self):
        # Lines of sent or confirmed orders keep their discount and only lose the link to the tier.
        lines = self.env["sale.order.line"].search(
            [("tier_id", "in", self.ids), ("state", "=", "draft")]
        )
        res = super().unlink()
        lines.modified(["product_uom_qty", "tier_id"])
        return res
