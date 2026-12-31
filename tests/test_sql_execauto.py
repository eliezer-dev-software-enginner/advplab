import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from fixture_runtime import Fixture, run_source
from interpreter import AdvPLRuntimeError
from main import main

FILIAL = "010001"


def quiet(callable_, *args, **kwargs):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = callable_(*args, **kwargs)
    return result, output.getvalue()


def fixture(**extra):
    data = {
        "ambiente": [{"CEMPANT": "01"}, {"CFILANT": FILIAL}],
        "tabelas": [
            {"SM0": {"registros": [{"M0_CODIGO": "01", "M0_CODFIL": FILIAL, "M0_ESTENT": "SP"}]}},
            {"SA1": {"compartilhamento": "E", "registros": [
                {"A1_FILIAL": FILIAL, "A1_COD": "000001", "A1_LOJA": "01", "A1_EST": "RJ", "A1_LIM": 10.5},
                {"A1_FILIAL": FILIAL, "A1_COD": "000002", "A1_LOJA": "01", "A1_EST": "SP", "A1_LIM": 1,
                 "D_E_L_E_T_": "*"},
                {"A1_FILIAL": "020001", "A1_COD": "000003", "A1_LOJA": "01", "A1_EST": "SP", "A1_LIM": 2}]}},
            {"SB1": {"registros": [{"B1_FILIAL": FILIAL, "B1_COD": "P001"}]}},
            {"SF4": {"registros": [{"F4_FILIAL": FILIAL, "F4_CODIGO": "501", "F4_CF": "5102"}]}},
            {"SC5": {"compartilhamento": "E", "campos": [
                {"nome": "C5_FILIAL", "tipo": "C", "tamanho": 6}, {"nome": "C5_NUM", "tipo": "C", "tamanho": 6},
                {"nome": "C5_CLIENTE", "tipo": "C", "tamanho": 6}, {"nome": "C5_LOJACLI", "tipo": "C", "tamanho": 2},
                {"nome": "C5_XMOTIVO", "tipo": "C", "tamanho": 20},
                {"nome": "C5_XREV", "tipo": "N", "tamanho": 6, "decimais": 0}],
                "registros": [{"C5_FILIAL": FILIAL, "C5_NUM": "000100", "C5_CLIENTE": "000001",
                               "C5_LOJACLI": "01", "C5_XREV": 1}]}},
            {"SC6": {"compartilhamento": "E", "campos": [
                {"nome": "C6_FILIAL", "tipo": "C", "tamanho": 6}, {"nome": "C6_NUM", "tipo": "C", "tamanho": 6},
                {"nome": "C6_ITEM", "tipo": "C", "tamanho": 2}, {"nome": "C6_PRODUTO", "tipo": "C", "tamanho": 15},
                {"nome": "C6_TES", "tipo": "C", "tamanho": 3}, {"nome": "C6_CF", "tipo": "C", "tamanho": 5},
                {"nome": "C6_QTDVEN", "tipo": "N", "tamanho": 12, "decimais": 2}],
                "registros": [{"C6_FILIAL": FILIAL, "C6_NUM": "000100", "C6_ITEM": "01", "C6_PRODUTO": "P001",
                               "C6_TES": "501", "C6_CF": "6102", "C6_QTDVEN": 1}]}},
        ],
    }
    data.update(extra)
    return Fixture.from_dict(data)


def run(body, *extra, fix=None):
    source = "User Function A()\n" + body + "\n" + "\n".join(extra) + "\n"
    return quiet(run_source, source, fixture=fix or fixture(), entry="A")


class EmbeddedSqlTests(unittest.TestCase):
    def test_begin_sql_filters_branch_deleted_and_binds_expressions(self):
        result, _ = run(
            '    Local cAlias := GetNextAlias()\n    Local cEst := "RJ"\n    Local aRet := {}\n'
            '    BeginSQL Alias cAlias\n'
            '        column A1_LIM as Numeric(12,2)\n'
            '        SELECT A1_COD, A1_LIM, D_E_L_E_T_ AS EXC\n'
            '          FROM %table:SA1% SA1\n'
            '         WHERE SA1.A1_FILIAL = %xfilial:SA1%\n'
            '           AND SA1.%notDel%\n'
            '           AND (SA1.A1_EST = %exp:cEst% OR SA1.A1_COD = \'000002\')\n'
            '    EndSQL\n'
            '    While !(cAlias)->(Eof())\n'
            '        AAdd(aRet, {(cAlias)->A1_COD, (cAlias)->A1_LIM, (cAlias)->EXC})\n'
            '        (cAlias)->(DbSkip())\n'
            '    EndDo\n'
            '    (cAlias)->(DbCloseArea())\n'
            'Return aRet'
        )
        self.assertEqual([["000001", 10.5, " "]], result)

    def test_tcgenqry_with_dbusearea_sees_rows_written_in_the_run(self):
        result, _ = run(
            '    Local nQtd := 0\n'
            '    RecLock("SC5", .T.)\n'
            '    SC5->C5_FILIAL := "010001"\n    SC5->C5_NUM := "000101"\n'
            '    SC5->(MsUnlock())\n'
            '    DbUseArea(.T., "TOPCONN", TCGenQry(,, "SELECT COUNT(*) AS N FROM " + RetSqlName("SC5") + ;\n'
            '        " WHERE D_E_L_E_T_ = \' \' AND C5_FILIAL = \'" + xFilial("SC5") + "\'"), "QTD", .F., .T.)\n'
            '    nQtd := QTD->N\n'
            '    QTD->(DbCloseArea())\n'
            'Return nQtd'
        )
        self.assertEqual(2, result)

    def test_text_comparison_ignores_trailing_spaces(self):
        result, _ = run(
            '    Local cAlias := GetNextAlias()\n    Local cCod := PadR("000001", 20)\n'
            '    BeginSQL Alias cAlias\n'
            '        SELECT A1_COD FROM %table:SA1% SA1 WHERE SA1.A1_COD = %exp:cCod%\n'
            '    EndSQL\n'
            'Return !(cAlias)->(Eof())'
        )
        self.assertTrue(result)

    def test_missing_column_names_the_mock(self):
        with self.assertRaises(AdvPLRuntimeError) as error:
            run('    Local cAlias := GetNextAlias()\n'
                '    BeginSQL Alias cAlias\n        SELECT A1_NAOEXISTE FROM %table:SA1% SA1\n    EndSQL\n'
                'Return Nil')
        self.assertIn("A1_NAOEXISTE", str(error.exception))
        self.assertIn("mock", str(error.exception))


class DictionaryTests(unittest.TestCase):
    def test_tamsx3_avkey_dbstruct_and_padding(self):
        result, _ = run(
            '    Local cTab := "SC5"\n    Local aEst := (cTab)->(DbStruct())\n'
            '    SC5->(DbSetOrder(1))\n'
            '    SC5->(DbSeek(xFilial("SC5") + "000100"))\n'
            'Return {TamSX3("C6_QTDVEN"), AvKey("01", "C6_ITEM") + "|", Len(AvKey("P1", "C6_PRODUTO")), '
            'aEst[6], Len(SC5->C5_XMOTIVO), SC5->(FieldPos("C5_XREV"))}'
        )
        self.assertEqual([[12, 2, "N"], "01|", 15, ["C5_XREV", "N", 6, 0], 20, 6], result)

    def test_tamsx3_requires_size_in_mock(self):
        with self.assertRaises(AdvPLRuntimeError) as error:
            run('Return TamSX3("A1_COD")')
        self.assertIn("tamanho", str(error.exception))

    def test_reclock_inside_alias_expression(self):
        result, _ = run(
            '    SC5->(DbSetOrder(1))\n    SC5->(DbSeek(xFilial("SC5") + "000100"))\n'
            '    If SC5->(RecLock("SC5", .F.))\n'
            '        SC5->C5_XMOTIVO := Left("motivo gravado", Len(SC5->C5_XMOTIVO))\n'
            '        SC5->(MsUnlock())\n'
            '    EndIf\n'
            'Return AllTrim(SC5->C5_XMOTIVO)'
        )
        self.assertEqual("motivo gravado", result)

    def test_xfilial_uses_prefix_without_s_and_sharing(self):
        fix = fixture()
        fix.tabelas["SB1"]["compartilhamento"] = "C"
        result, _ = run('Return {xFilial("SA1"), xFilial("SB1") + "|"}', fix=fix)
        self.assertEqual([FILIAL, "      |"], result)


class ExecAutoTests(unittest.TestCase):
    HEADER = ('    Local aCab := {{"C5_CLIENTE", "000001", Nil}, {"C5_LOJACLI", "01", Nil}}\n'
              '    Local aItens := {{{"C6_ITEM", "01", Nil}, {"C6_PRODUTO", "P001", Nil}, '
              '{"C6_TES", "501", Nil}, {"C6_QTDVEN", 2, Nil}}}\n'
              '    Private lMsErroAuto := .F.\n')

    def test_mata410_inclusion_writes_sc5_and_sc6_with_cfop(self):
        result, output = run(
            self.HEADER +
            '    MSExecAuto({|a, b, c| MATA410(a, b, c)}, aCab, aItens, 3)\n'
            '    SC6->(DbSetOrder(1))\n'
            '    SC6->(DbSeek(xFilial("SC6") + "000101"))\n'
            'Return {lMsErroAuto, SC6->C6_CF, SC6->C6_QTDVEN}'
        )
        self.assertEqual([False, "6102 ", 2], result)
        self.assertIn("[EXECAUTO] MATA410 inclusao: pedido de venda 000101 (1 item(ns))", output)

    def test_mata410_alteration_with_linpos_and_autdeleta(self):
        result, _ = run(
            '    Local aCab := {{"C5_NUM", "000100", Nil}, {"C5_CLIENTE", "000001", Nil}, {"C5_LOJACLI", "01", Nil}}\n'
            '    Local aItens := {{{"LINPOS", "C6_ITEM", "01"}, {"AUTDELETA", "S", Nil}}, '
            '{{"C6_ITEM", "02", Nil}, {"C6_PRODUTO", "P001", Nil}, {"C6_TES", "501", Nil}, {"C6_QTDVEN", 5, Nil}}}\n'
            '    Local cAlias := GetNextAlias()\n'
            '    Local aRet := {}\n'
            '    Private lMsErroAuto := .F.\n'
            '    MSExecAuto({|a, b, c| MATA410(a, b, c)}, aCab, aItens, 4)\n'
            '    BeginSQL Alias cAlias\n'
            '        SELECT C6_ITEM, C6_QTDVEN FROM %table:SC6% SC6 WHERE SC6.C6_NUM = \'000100\' AND SC6.%notDel%\n'
            '    EndSQL\n'
            '    While !(cAlias)->(Eof())\n'
            '        AAdd(aRet, {(cAlias)->C6_ITEM, (cAlias)->C6_QTDVEN})\n'
            '        (cAlias)->(DbSkip())\n'
            '    EndDo\n'
            'Return {lMsErroAuto, aRet}'
        )
        self.assertEqual([False, [["02", 5]]], result)

    def test_mata410_checks_dictionary_and_related_records(self):
        result, output = run(
            '    Local aCab := {{"C5_CLIENTE", "999999", Nil}, {"C5_LOJACLI", "01", Nil}, {"C5_XNAO", "x", Nil}}\n'
            '    Private lMsErroAuto := .F.\n'
            '    MSExecAuto({|a, b, c| MATA410(a, b, c)}, aCab, {}, 3)\n'
            'Return {lMsErroAuto, GetAutoGRLog(), GetAutoGRLog()}'
        )
        self.assertTrue(result[0])
        self.assertEqual(["C5_CLIENTE: cliente 999999/01 nao cadastrado (SA1).",
                          "C5_XNAO: campo nao existe no dicionario (SC5)."], sorted(result[1]))
        self.assertEqual([], result[2])
        self.assertIn("[EXECAUTO] MATA410 recusou", output)

    def test_mata410_forced_error_from_mock(self):
        fix = fixture(funcoes=[{"MATA410": {"erro": ["bloqueado pelo teste"]}}])
        result, _ = run(self.HEADER +
                        '    MSExecAuto({|a, b, c| MATA410(a, b, c)}, aCab, aItens, 3)\n'
                        'Return {lMsErroAuto, GetAutoGRLog()}', fix=fix)
        self.assertEqual([True, ["bloqueado pelo teste"]], result)

    def test_disarm_transaction_undoes_execauto(self):
        result, _ = run(
            self.HEADER +
            '    Begin Transaction\n'
            '        MSExecAuto({|a, b, c| MATA410(a, b, c)}, aCab, aItens, 3)\n'
            '        DisarmTransaction()\n'
            '    End Transaction\n'
            '    SC5->(DbSetOrder(1))\n'
            'Return SC5->(DbSeek(xFilial("SC5") + "000101"))'
        )
        self.assertFalse(result)


class SupportFunctionTests(unittest.TestCase):
    def test_sm0_funname_locks_and_noaccent(self):
        result, _ = run(
            '    Local aSM0 := FWSM0Util():GetSM0Data(cEmpAnt, cFilAnt, {"M0_ESTENT"})\n'
            '    Local lPrim := LockByName("X", .F., .F.)\n'
            '    Local lSeg := LockByName("X", .F., .F.)\n'
            '    UnLockByName("X", .F., .F.)\n'
            '    SetFunName("MATA410")\n'
            'Return {aSM0, lPrim, lSeg, LockByName("X", .F., .F.), FunName(), FWNoAccent("Ação São")}'
        )
        self.assertEqual([[["M0_ESTENT", "SP"]], True, False, True, "MATA410", "Acao Sao"], result)


class ProjectResolutionTests(unittest.TestCase):
    def test_user_functions_from_other_project_files_are_loaded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "mock.jsonc").write_text('{"funcoes": [{"U_SIMULADA": 7}]}')
            (root / "Fontes").mkdir()
            (root / "Fontes" / "PRINCIPAL.prw").write_text(
                '#Include "protheus.ch"\nUser Function PRINC()\n    ConOut("soma=" + cValToChar(U_SOMA(2, 3)) + " sim=" + '
                'cValToChar(U_SIMULADA()))\nReturn Nil\n')
            (root / "Fontes" / "APOIO.tlpp").write_text(
                'User Function SOMA(a, b)\nReturn Dobra(a) + b - a\nStatic Function Dobra(n)\nReturn n * 2\n')
            (root / "Fontes" / "SIMULADA.prw").write_text('User Function SIMULADA()\nReturn 1\n')
            previous = Path.cwd()
            os.chdir(root)
            try:
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(0, main(["-run", "Fontes/PRINCIPAL.prw"]))
            finally:
                os.chdir(previous)
            self.assertIn("soma=5 sim=7", output.getvalue())  # o mock prevalece sobre SIMULADA.prw
            self.assertIn("[PROJETO] User Functions carregadas da pasta: APOIO.tlpp", output.getvalue())


if __name__ == "__main__":
    unittest.main()
