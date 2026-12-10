# common_tables.py
# Tabelas comuns do Protheus com registros de exemplo, coerentes entre si, para o mock
# gerado por --init, --mvc1 e --api: empresa/filiais (SM0), clientes (SA1), fornecedores
# (SA2), produtos (SB1), condicoes de pagamento (SE4), TES (SF4), pedidos de venda (SC5/SC6)
# e notas de saida (SF2/SD2).
#
# Cadastros sao compartilhados (filial em branco) e movimentos sao exclusivos, como na
# configuracao mais comum; o "compartilhamento" declarado faz xFilial responder igual.
# Os pedidos cobrem os casos usuais de teste: 000001 em aberto com tres itens, 000002
# faturado (nota 000000001 serie 1) e 000003 so na filial 02.

FIL = "01"
SHARED = "  "


def _c(nome, tamanho, titulo):
    return {"nome": nome, "tipo": "C", "tamanho": tamanho, "titulo": titulo}


def _n(nome, tamanho, decimais, titulo):
    return {"nome": nome, "tipo": "N", "tamanho": tamanho, "decimais": decimais, "titulo": titulo}


def _d(nome, titulo):
    return {"nome": nome, "tipo": "D", "tamanho": 8, "titulo": titulo}


def _rows(names, *values):
    return [dict(zip(names, row)) for row in values]


def _item(num, item, produto, descricao, qtd, preco, tes, cliente, loja, entrega, nota="", serie="", filial=FIL):
    return {"C6_FILIAL": filial, "C6_NUM": num, "C6_ITEM": item, "C6_PRODUTO": produto,
            "C6_DESCRI": descricao, "C6_UM": "UN", "C6_QTDVEN": qtd, "C6_PRCVEN": preco,
            "C6_VALOR": round(qtd * preco, 2), "C6_TES": tes, "C6_CLI": cliente, "C6_LOJA": loja,
            "C6_ENTREG": entrega, "C6_NOTA": nota, "C6_SERIE": serie}


SC6_RECORDS = [
    _item("000001", "01", "PA0001", "NOTEBOOK 14 POLEGADAS", 2, 3500.00, "501", "000001", "01", "2026-01-10"),
    _item("000001", "02", "PA0002", "MOUSE SEM FIO", 5, 89.90, "501", "000001", "01", "2026-01-10"),
    _item("000001", "03", "PA0003", "TECLADO ABNT2", 3, 149.50, "501", "000001", "01", "2026-01-10"),
    _item("000002", "01", "PA0002", "MOUSE SEM FIO", 10, 89.90, "501", "000002", "01", "2025-12-20",
          "000000001", "1"),
    _item("000003", "01", "PA0001", "NOTEBOOK 14 POLEGADAS", 1, 3500.00, "501", "000003", "01", "2026-01-15",
          filial="02"),
]

COMMON_TABLES = {
    "SM0": {
        "descricao": "empresa 01 com as filiais 01 (matriz) e 02",
        "campos": [_c("M0_CODIGO", 2, "Empresa"), _c("M0_CODFIL", 2, "Filial"), _c("M0_NOME", 40, "Nome empresa"),
                   _c("M0_FILIAL", 41, "Nome filial"), _c("M0_CGC", 14, "CNPJ"), _c("M0_ESTENT", 2, "Estado")],
        "registros": _rows(["M0_CODIGO", "M0_CODFIL", "M0_NOME", "M0_FILIAL", "M0_CGC", "M0_ESTENT"],
                           ["01", "01", "EMPRESA TESTE LTDA", "MATRIZ", "11222333000181", "SP"],
                           ["01", "02", "EMPRESA TESTE LTDA", "FILIAL RIO", "11222333000262", "RJ"]),
    },
    "SA1": {
        "descricao": "clientes 000001 a 000003, loja 01 (000003 bloqueado)",
        "compartilhamento": "C",
        "campos": [_c("A1_FILIAL", 2, "Filial"), _c("A1_COD", 6, "Codigo"), _c("A1_LOJA", 2, "Loja"),
                   _c("A1_NOME", 40, "Nome"), _c("A1_NREDUZ", 20, "N Fantasia"), _c("A1_PESSOA", 1, "Fisica/Jurid"),
                   _c("A1_TIPO", 1, "Tipo"), _c("A1_CGC", 14, "CNPJ/CPF"), _c("A1_END", 80, "Endereco"),
                   _c("A1_BAIRRO", 40, "Bairro"), _c("A1_MUN", 60, "Municipio"), _c("A1_EST", 2, "Estado"),
                   _c("A1_CEP", 8, "CEP"), _c("A1_EMAIL", 100, "E-mail"), _c("A1_MSBLQL", 1, "Bloqueado")],
        "registros": _rows(
            ["A1_FILIAL", "A1_COD", "A1_LOJA", "A1_NOME", "A1_NREDUZ", "A1_PESSOA", "A1_TIPO", "A1_CGC",
             "A1_END", "A1_BAIRRO", "A1_MUN", "A1_EST", "A1_CEP", "A1_EMAIL", "A1_MSBLQL"],
            [SHARED, "000001", "01", "MERCADO BOM PRECO LTDA", "BOM PRECO", "J", "F", "12345678000195",
             "RUA DAS FLORES, 100", "CENTRO", "SAO PAULO", "SP", "01001000", "compras@bompreco.com.br", "2"],
            [SHARED, "000002", "01", "DISTRIBUIDORA NORTE SA", "NORTE", "J", "R", "98765432000110",
             "AV BRASIL, 2000", "JARDIM AMERICA", "RIO DE JANEIRO", "RJ", "20040002", "fiscal@norte.com.br", "2"],
            [SHARED, "000003", "01", "JOAO DA SILVA", "JOAO", "F", "F", "12345678909",
             "RUA A, 10", "VILA NOVA", "CAMPINAS", "SP", "13010000", "joao@email.com", "1"]),
    },
    "SA2": {
        "descricao": "fornecedores 000001 e 000002, loja 01",
        "compartilhamento": "C",
        "campos": [_c("A2_FILIAL", 2, "Filial"), _c("A2_COD", 6, "Codigo"), _c("A2_LOJA", 2, "Loja"),
                   _c("A2_NOME", 40, "Razao Social"), _c("A2_NREDUZ", 20, "N Fantasia"), _c("A2_CGC", 14, "CNPJ/CPF"),
                   _c("A2_MUN", 60, "Municipio"), _c("A2_EST", 2, "Estado"), _c("A2_MSBLQL", 1, "Bloqueado")],
        "registros": _rows(
            ["A2_FILIAL", "A2_COD", "A2_LOJA", "A2_NOME", "A2_NREDUZ", "A2_CGC", "A2_MUN", "A2_EST", "A2_MSBLQL"],
            [SHARED, "000001", "01", "INFORMATICA ATACADO LTDA", "INFO ATACADO", "11444777000161", "SAO PAULO", "SP", "2"],
            [SHARED, "000002", "01", "TRANSPORTES RAPIDO LTDA", "RAPIDO", "22333444000105", "CURITIBA", "PR", "2"]),
    },
    "SB1": {
        "descricao": "produtos PA0001 a PA0003 e o servico SV0001",
        "compartilhamento": "C",
        "campos": [_c("B1_FILIAL", 2, "Filial"), _c("B1_COD", 15, "Codigo"), _c("B1_DESC", 30, "Descricao"),
                   _c("B1_TIPO", 2, "Tipo"), _c("B1_UM", 2, "Unidade"), _c("B1_LOCPAD", 2, "Armazem Pad."),
                   _c("B1_POSIPI", 10, "Pos.IPI/NCM"), _n("B1_PRV1", 12, 2, "Preco Venda"),
                   _c("B1_MSBLQL", 1, "Bloqueado")],
        "registros": _rows(
            ["B1_FILIAL", "B1_COD", "B1_DESC", "B1_TIPO", "B1_UM", "B1_LOCPAD", "B1_POSIPI", "B1_PRV1", "B1_MSBLQL"],
            [SHARED, "PA0001", "NOTEBOOK 14 POLEGADAS", "PA", "UN", "01", "84713012", 3500.00, "2"],
            [SHARED, "PA0002", "MOUSE SEM FIO", "PA", "UN", "01", "84716053", 89.90, "2"],
            [SHARED, "PA0003", "TECLADO ABNT2", "PA", "UN", "01", "84716052", 149.50, "2"],
            [SHARED, "SV0001", "SERVICO DE INSTALACAO", "SV", "UN", "01", "", 200.00, "2"]),
    },
    "SE4": {
        "descricao": "condicoes de pagamento 001 (a vista) e 002 (30/60)",
        "compartilhamento": "C",
        "campos": [_c("E4_FILIAL", 2, "Filial"), _c("E4_CODIGO", 3, "Codigo"), _c("E4_TIPO", 1, "Tipo"),
                   _c("E4_COND", 40, "Cond. Pagto"), _c("E4_DESCRI", 15, "Descricao")],
        "registros": _rows(["E4_FILIAL", "E4_CODIGO", "E4_TIPO", "E4_COND", "E4_DESCRI"],
                           [SHARED, "001", "1", "00", "A VISTA"],
                           [SHARED, "002", "1", "30,60", "30/60 DIAS"]),
    },
    "SF4": {
        "descricao": "TES 001 (entrada) e 501 (saida com estoque e duplicata)",
        "compartilhamento": "C",
        "campos": [_c("F4_FILIAL", 2, "Filial"), _c("F4_CODIGO", 3, "Codigo"), _c("F4_TIPO", 1, "Tipo"),
                   _c("F4_TEXTO", 20, "Texto Padrao"), _c("F4_ESTOQUE", 1, "Atu.Estoque"),
                   _c("F4_DUPLIC", 1, "Gera Dupl."), _c("F4_CF", 5, "Cod. Fiscal")],
        "registros": _rows(["F4_FILIAL", "F4_CODIGO", "F4_TIPO", "F4_TEXTO", "F4_ESTOQUE", "F4_DUPLIC", "F4_CF"],
                           [SHARED, "001", "E", "COMPRA MERCADORIA", "S", "S", "1102"],
                           [SHARED, "501", "S", "VENDA MERCADORIA", "S", "S", "5102"]),
    },
    "SC5": {
        "descricao": "pedidos 000001 (aberto, 3 itens), 000002 (faturado) e 000003 (so na filial 02)",
        "compartilhamento": "E",
        "campos": [_c("C5_FILIAL", 2, "Filial"), _c("C5_NUM", 6, "Numero"), _c("C5_TIPO", 1, "Tipo Pedido"),
                   _c("C5_CLIENTE", 6, "Cliente"), _c("C5_LOJACLI", 2, "Loja"), _c("C5_CONDPAG", 3, "Cond. Pagto"),
                   _d("C5_EMISSAO", "DT Emissao"), _c("C5_NOTA", 9, "Nota Fiscal"), _c("C5_SERIE", 3, "Serie")],
        "registros": _rows(
            ["C5_FILIAL", "C5_NUM", "C5_TIPO", "C5_CLIENTE", "C5_LOJACLI", "C5_CONDPAG", "C5_EMISSAO", "C5_NOTA",
             "C5_SERIE"],
            [FIL, "000001", "N", "000001", "01", "002", "2026-01-02", "", ""],
            [FIL, "000002", "N", "000002", "01", "001", "2025-12-15", "000000001", "1"],
            ["02", "000003", "N", "000003", "01", "001", "2026-01-05", "", ""]),
    },
    "SC6": {
        "descricao": "itens dos pedidos da SC5 (C6_VALOR = C6_QTDVEN * C6_PRCVEN)",
        "compartilhamento": "E",
        "campos": [_c("C6_FILIAL", 2, "Filial"), _c("C6_NUM", 6, "Num. Pedido"), _c("C6_ITEM", 2, "Item"),
                   _c("C6_PRODUTO", 15, "Produto"), _c("C6_DESCRI", 30, "Descricao"), _c("C6_UM", 2, "Unidade"),
                   _n("C6_QTDVEN", 12, 2, "Quantidade"), _n("C6_PRCVEN", 14, 2, "Prc Unitario"),
                   _n("C6_VALOR", 14, 2, "Vlr.Total"), _c("C6_TES", 3, "Tipo Saida"), _c("C6_CLI", 6, "Cliente"),
                   _c("C6_LOJA", 2, "Loja"), _d("C6_ENTREG", "Entrega"), _c("C6_NOTA", 9, "Nota Fiscal"),
                   _c("C6_SERIE", 3, "Serie")],
        "registros": SC6_RECORDS,
    },
    "SF2": {
        "descricao": "nota de saida 000000001 serie 1 do pedido 000002",
        "compartilhamento": "E",
        "campos": [_c("F2_FILIAL", 2, "Filial"), _c("F2_DOC", 9, "Numero"), _c("F2_SERIE", 3, "Serie"),
                   _c("F2_CLIENTE", 6, "Cliente"), _c("F2_LOJA", 2, "Loja"), _c("F2_FORMUL", 1, "Formulario"),
                   _c("F2_TIPO", 1, "Tipo"), _d("F2_EMISSAO", "DT Emissao"), _n("F2_VALBRUT", 14, 2, "Vlr.Bruto"),
                   _c("F2_CHVNFE", 44, "Chave NFe")],
        "registros": _rows(
            ["F2_FILIAL", "F2_DOC", "F2_SERIE", "F2_CLIENTE", "F2_LOJA", "F2_FORMUL", "F2_TIPO", "F2_EMISSAO",
             "F2_VALBRUT", "F2_CHVNFE"],
            [FIL, "000000001", "1", "000002", "01", " ", "N", "2025-12-20", 899.00,
             "35251211222333000181550010000000011000000010"]),
    },
    "SD2": {
        "descricao": "item da nota 000000001 serie 1",
        "compartilhamento": "E",
        "campos": [_c("D2_FILIAL", 2, "Filial"), _c("D2_DOC", 9, "Num. Docto."), _c("D2_SERIE", 3, "Serie"),
                   _c("D2_CLIENTE", 6, "Cliente"), _c("D2_LOJA", 2, "Loja"), _c("D2_ITEM", 2, "Item"),
                   _c("D2_COD", 15, "Produto"), _c("D2_LOCAL", 2, "Armazem"), _c("D2_NUMSEQ", 6, "Sequencial"),
                   _c("D2_PEDIDO", 6, "Pedido"), _c("D2_ITEMPV", 2, "Item Pedido"), _n("D2_QUANT", 12, 2, "Quantidade"),
                   _n("D2_PRCVEN", 14, 2, "Vlr.Unitario"), _n("D2_TOTAL", 14, 2, "Vlr.Total"), _c("D2_TES", 3, "Tipo Saida"),
                   _d("D2_EMISSAO", "Emissao")],
        "registros": _rows(
            ["D2_FILIAL", "D2_DOC", "D2_SERIE", "D2_CLIENTE", "D2_LOJA", "D2_ITEM", "D2_COD", "D2_LOCAL", "D2_NUMSEQ",
             "D2_PEDIDO", "D2_ITEMPV", "D2_QUANT", "D2_PRCVEN", "D2_TOTAL", "D2_TES", "D2_EMISSAO"],
            [FIL, "000000001", "1", "000002", "01", "01", "PA0002", "01", "000001", "000002", "01", 10, 89.90,
             899.00, "501", "2025-12-20"]),
    },
}
