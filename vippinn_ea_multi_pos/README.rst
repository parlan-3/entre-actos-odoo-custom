=========================================================
Entre Actos - Diario de ventas con varios puntos de venta
=========================================================

DEV-19. Agrega al diario de ventas la marca **Varios puntos de venta (externo)**
(``l10n_ar_vippinn_multi_pos``), disponible solo en diarios de venta de Argentina con
sistema de punto de venta no electrónico (factura preimpresa o factura en línea).

En los diarios marcados:

* el número del comprobante se carga siempre a mano, con su punto de venta
  (por ejemplo ``00012-00000345``), también en la nota de crédito creada desde la factura;
* no se valida el punto de venta del número contra el del diario y el punto de venta
  del diario no se modifica;
* se mantiene el control de duplicados: tipo de comprobante + punto de venta + número
  por empresa.

Los diarios sin la marca y los diarios electrónicos siguen el comportamiento estándar.

Tests: ``tests/test_multi_pos.py`` (CV-19.1 a CV-19.5 y CV-19.7).
