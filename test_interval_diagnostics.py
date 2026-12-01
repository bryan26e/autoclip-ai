import unittest, io, contextlib
from interval_diagnostics import report, effective_minutes, classify
class IntervalTests(unittest.TestCase):
    def test_access(self):
        from interval_diagnostics import access_restricted
        from visual import classify as visual_classify
        self.assertTrue(access_restricted("HTTP Error 429: Too Many Requests"))
        self.assertTrue(access_restricted("Sign in to confirm you are not a bot"))
        self.assertFalse(access_restricted("Captura incompleta"))
        self.assertEqual(visual_classify("Sin clips generados"),"idle")
        self.assertEqual(visual_classify("Error: sin clips generados"),"error")
    def test_duration(self):
        self.assertEqual(effective_minutes(2,180),3)
        self.assertEqual(effective_minutes(3,60),3)
    def test_redaction(self):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf): result=report('Captura',RuntimeError('HTTP 403 https://example.com/?sig=secret'))
        self.assertIn('rechazado',result); self.assertNotIn('secret',buf.getvalue()+result)
    def test_incomplete(self):
        self.assertEqual(classify('Captura incompleta (15.0 s de 120 s).'),'Contenido recibido incompleto')
if __name__=='__main__': unittest.main()
