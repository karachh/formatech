"""Links de mês do calendário: mantêm turma e visão, descartam o que só valia na tela aberta."""
from django.test import RequestFactory, SimpleTestCase

from cronograma.templatetags.calendario import mantidos_do_mes, url_do_mes


class UrlDoMesTests(SimpleTestCase):
    def contexto(self, consulta=""):
        return {"request": RequestFactory().get(f"/cronograma/{consulta}")}

    def test_troca_o_mes_e_mantem_o_resto(self):
        self.assertEqual(url_do_mes(self.contexto("?ciclo=3&mes=2027-01"), "2027-02"), "?ciclo=3&mes=2027-02")

    def test_descarta_data_e_tema(self):
        self.assertEqual(url_do_mes(self.contexto("?data=2027-03-06&tema=4"), "2027-02"), "?mes=2027-02")

    def test_seletor_leva_so_o_que_nao_e_descartado(self):
        self.assertEqual(mantidos_do_mes(self.contexto("?ciclo=3&visao=lista&mes=2027-01&data=x")), [("ciclo", "3"), ("visao", "lista")])
