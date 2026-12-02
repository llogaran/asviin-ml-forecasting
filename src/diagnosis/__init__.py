"""Inventory health diagnosis domain (M9.1).

The diagnosis turns the daily demand panel into three executive KPIs (dormant
capital, stockout risk, recoverable sales) plus a short list of findings and
replenishment recommendations. It is deliberately **model-free**: every number
is derived from the panel with statistical formulas (moving averages, cover
ratios) so the diagnosis works immediately on freshly ingested tenant data,
without waiting for a retrain. The trained model keeps serving the
``/forecast`` and ``/recommendation`` endpoints.
"""
