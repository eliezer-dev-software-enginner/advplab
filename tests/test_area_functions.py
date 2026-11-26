import contextlib
import io
import unittest

from fixture_runtime import Fixture, _adapt_advpl_line, run_source
from interpreter import AdvPLRuntimeError

FILIAL = "010001"


def fixture(**extra):
    data = {
        "parametros": [{"MV_ZDIAS": 15}],
        "ambiente": [{"CEMPANT": "01"}, {"CFILANT": FILIAL}, {"PILHACHAMADAS": ["MATA460"]}],
        "tabelas": [
            {"SB1": {"compartilhamento": "E", "campos": [
                {"nome": "B1_FILIAL", "tipo": "C", "tamanho": 6},
                {"nome": "B1_COD", "tipo": "C", "tamanho": 15, "titulo": "Produto", "obrigatorio": True},
                {"nome": "B1_TIPO", "tipo": "C", "tamanho": 2, "cbox": "PA=Acabado;MP=Materia prima"},
                {"nome": "B1_PESO", "tipo": "N", "tamanho": 11, "decimais": 4}],
                "registros": [
                    {"B1_FILIAL": FILIAL, "B1_COD": "B", "B1_TIPO": "PA", "B1_PESO": 2},
                    {"B1_FILIAL": FILIAL, "B1_COD": "A", "B1_TIPO": "MP", "B1_PESO": 1}]}},
        ],
    }
    data.update(extra)
    return Fixture.from_dict(data)


def run(body, *extra, fix=None):
    source = "User Function A()\n" + body + "\n" + "\n".join(extra) + "\n"
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = run_source(source, fixture=fix or fixture(), entry="A")
    return result, output.getvalue()


class AliasExpressionTests(unittest.TestCase):
    def test_whole_expression_runs_in_alias(self):
        # FieldPos interno tambem e avaliado na SB1, nao na area corrente.
        result, _ = run(
            '    Local cAlias := "SB1"\n    Local aCampos := {"B1_TIPO"}\n'
            '    DbSelectArea("SB1")\n    SB1->(DbGoTop())\n'
            '    DbUseArea(.T., "TOPCONN", TCGenQry(,, "SELECT 1 AS X FROM SB1"), "QRY", .F., .T.)\n'
            'Return {Alias(), (cAlias)->(FieldGet(FieldPos(aCampos[1]))), SB1->(FieldPos("B1_PESO")), Alias()}'
        )
        self.assertEqual(["QRY", "PA", 4, "QRY"], result)

    def test_adapter_keeps_member_access(self):
        self.assertEqual("x := o:y->(b)", _adapt_advpl_line("x := o:y->(b)"))

    def test_recno_survives_set_order_and_dbgoto(self):
        result, _ = run(
            '    Local nRec := 0\n    Local aOrdem := {}\n'
            '    SB1->(DbSetOrder(1))\n    SB1->(DbGoTop())\n'
            '    nRec := SB1->(RecNo())\n'
            '    SB1->(DbSetOrder(0))\n    SB1->(DbGoTop())\n'
            '    AAdd(aOrdem, SB1->B1_COD)\n'
            '    SB1->(DbGoTo(nRec))\n'
            'Return {nRec, aOrdem, AllTrim(SB1->B1_COD), SB1->(IndexKey(1)), SB1->(IndexOrd())}'
        )
        self.assertEqual([2, ["B" + " " * 14], "A", "B1_FILIAL+B1_COD", 0], result)

    def test_dbseek_pads_key_to_field_size(self):
        result, _ = run('    SB1->(DbSetOrder(1))\n'
                        'Return SB1->(DbSeek(xFilial("SB1") + PadR("A", 15), .F.))')
        self.assertTrue(result)

    def test_fieldput_requires_lock_and_dbfilter(self):
        result, _ = run(
            '    SB1->(DbGoTop())\n'
            '    SB1->(RecLock("SB1", .F., .F., .F., .T.))\n'
            '    SB1->(FieldPut(FieldPos("B1_TIPO"), "MP"))\n'
            '    SB1->(MsUnlock())\n'
            '    SB1->(DbSetFilter({|| B1_PESO > 1}, "B1_PESO > 1"))\n'
            'Return {SB1->B1_TIPO, SB1->(DbFilter()), SB1->(FCount()), SB1->(FieldName(2)), SB1->(LastRec())}'
        )
        self.assertEqual(["MP", "B1_PESO > 1", 4, "B1_COD", 2], result)
        with self.assertRaises(AdvPLRuntimeError):
            run('    SB1->(DbGoTop())\nReturn SB1->(FieldPut(2, "X"))')


class DictionaryAndStackTests(unittest.TestCase):
    def test_getsx3cache_x3obrigat_getnewpar(self):
        result, _ = run(
            'Return {GetSX3Cache("B1_TIPO", "X3_CBOX"), GetSX3Cache("B1_PESO", "X3_DECIMAL"), '
            'GetSX3Cache("B1_COD", "X3_TITULO"), GetSX3Cache("B1_NAO", "X3_TIPO"), '
            'X3Obrigat("B1_COD"), X3Obrigat("B1_TIPO"), GetNewPar("MV_ZDIAS", 0), GetNewPar("MV_ZNAO", "padrao")}'
        )
        self.assertEqual(["PA=Acabado;MP=Materia prima", 4, "Produto", None, True, False, 15, "padrao"], result)

    def test_fwisincallstack(self):
        result, _ = run('Return Interna()', 'Static Function Interna()',
                        'Return {FWIsInCallStack("A"), FWIsInCallStack("U_A"), FWIsInCallStack("INTERNA"), '
                        'FWIsInCallStack("MATA460"), FWIsInCallStack("MATA920")}')
        self.assertEqual([True, True, True, True, False], result)


class TransactionTests(unittest.TestCase):
    def test_break_inside_transaction_jumps_to_end_after_disarm(self):
        result, _ = run(
            '    Local aLog := {}\n'
            '    Begin Transaction\n'
            '        RecLock("SB1", .T.)\n        SB1->B1_COD := "NOVO"\n        SB1->(MsUnlock())\n'
            '        AAdd(aLog, InTransact())\n'
            '        DisarmTransaction()\n'
            '        AAdd(aLog, FwInTTSBreak())\n'
            '        Break\n'
            '        AAdd(aLog, "nao roda")\n'
            '    End Transaction\n'
            '    AAdd(aLog, InTransact())\n'
            'Return {aLog, SB1->(LastRec())}'
        )
        self.assertEqual([[True, True, False], 2], result)

    def test_nested_transactions_keep_outer_snapshot(self):
        result, _ = run(
            '    Begin Transaction\n'
            '        RecLock("SB1", .T.)\n        SB1->B1_COD := "C"\n        SB1->(MsUnlock())\n'
            '        Begin Transaction\n            RecLock("SB1", .T.)\n            SB1->B1_COD := "D"\n'
            '            SB1->(MsUnlock())\n        End Transaction\n'
            '        DisarmTransaction()\n'
            '    End Transaction\n'
            'Return SB1->(LastRec())'
        )
        self.assertEqual(2, result)

    def test_error_inside_transaction_rolls_back(self):
        source = ('User Function A()\n    Begin Transaction\n        RecLock("SB1", .T.)\n'
                  '        SB1->B1_COD := "E"\n        SB1->(MsUnlock())\n        x := 1 / 0\n'
                  '    End Transaction\nReturn Nil\n')
        from fixture_runtime import build_interpreter
        runtime = build_interpreter(source, fixture=fixture(), entry="A")
        with self.assertRaises(Exception):
            runtime.run("A")
        self.assertEqual(2, len(runtime._aliases["SB1"].records))
        self.assertFalse(runtime.builtins["INTRANSACT"]([]))


if __name__ == "__main__":
    unittest.main()
