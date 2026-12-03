from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    tier_id = fields.Many2one(
        "sale.pricing.tier",
        string="Applied Pricing Tier",
        compute="_compute_tier_id",
        store=True,
    )

    @api.depends("product_uom_qty")
    def _compute_tier_id(self):
        tiers = self.env["sale.pricing.tier"].search([], order="min_qty desc")
        for line in self:
            matched = self.env["sale.pricing.tier"]
            # Sections and notes have quantity 0 and sell nothing: a tier starting at 0 must not match them.
            if not line.display_type:
                for tier in tiers:
                    if line.product_uom_qty >= tier.min_qty:
                        matched = tier
                        break
            line.tier_id = matched

    # Known limitation: resets discount to 0 for non-tier-matched lines on every quantity
    # edit, even if a pricelist discount was set independently — this module doesn't
    # attempt full reconciliation between tier and pricelist discounts.
    #
    # Deliberately no dependency on "tier_id.discount_percent": that trigger ignores the
    # order state, so editing or deleting a tier would re-price confirmed orders too.
    # Tier edits reach draft lines through sale.pricing.tier._trigger_line_rematch().
    @api.depends("tier_id")
    def _compute_discount(self):
        super()._compute_discount()
        for line in self:
            line.discount = line.tier_id.discount_percent if line.tier_id else 0.0
