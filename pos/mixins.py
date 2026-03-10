# ─────────────────────────────────────────────────────────────
#  mixins.py  —  SPA uchun HTMX partial render mixin
#  Har bir view shu mixin dan inherit qiladi.
# ─────────────────────────────────────────────────────────────

class HtmxPartialMixin:
    """
    HTMX so'rovi bo'lsa → faqat `partial_template_name` ni render qiladi.
    Oddiy so'rov bo'lsa  → `template_name` (full page, base.html bilan) qaytaradi.

    Ishlatish:
        class DashboardView(HtmxPartialMixin, TemplateView):
            template_name         = "dashboard.html"          # full page
            partial_template_name = "partials/dashboard.html"  # faqat content
    """
    partial_template_name = None

    def get_template_names(self):
        if self.request.headers.get('HX-Request') and self.partial_template_name:
            return [self.partial_template_name]
        return super().get_template_names()


# ─────────────────────────────────────────────────────────────
#  views.py ichida ishlatish misoli:
# ─────────────────────────────────────────────────────────────
#
#  from .mixins import HtmxPartialMixin
#
#  class DashboardView(HtmxPartialMixin, LoginRequiredMixin, TemplateView):
#      template_name         = "dashboard.html"
#      partial_template_name = "partials/dashboard.html"
#
#      def get_context_data(self, **kwargs):
#          ctx = super().get_context_data(**kwargs)
#          # ... mavjud context ...
#          return ctx
#
#  class PosView(HtmxPartialMixin, LoginRequiredMixin, TemplateView):
#      template_name         = "pos.html"
#      partial_template_name = "partials/pos.html"
#
#  class SalesListView(HtmxPartialMixin, LoginRequiredMixin, ListView):
#      template_name         = "sales_list.html"
#      partial_template_name = "partials/sales_list.html"
#      ...
#
#  class ProductListView(HtmxPartialMixin, LoginRequiredMixin, ListView):
#      template_name         = "product_list.html"
#      partial_template_name = "partials/product_list.html"
#      ...
#
#  class DebtListView(HtmxPartialMixin, LoginRequiredMixin, ListView):
#      template_name         = "debt_list.html"
#      partial_template_name = "partials/debt_list.html"
#      ...