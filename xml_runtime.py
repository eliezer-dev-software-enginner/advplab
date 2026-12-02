# xml_runtime.py
# XmlParser e XmlChildEx do Protheus sobre a biblioteca padrao do Python.
#
# XmlParser(cXml, cReplace, @cErro, @cAviso) devolve o no raiz como objeto: cada filho e
# cada atributo vira a propriedade "_" + NOME em maiusculas (oXml:_NFCOM:_INFNFCOM:_ID);
# filhos repetidos viram array. Cada no tem :TEXT (texto do no), :REALNAME (nome no XML)
# e :TYPE ("NOD" para elemento, "ATT" para atributo). O prefixo de namespace e descartado
# (<ns:tag> e <tag xmlns="..."> viram _TAG). Em XML invalido, devolve NIL e grava a
# mensagem em cErro. cReplace troca espacos e caracteres invalidos do nome; o padrao e "_".

import xml.etree.ElementTree as ElementTree

if __package__:
    from .interpreter import AdvPLObject, AdvPLRuntimeError, VariableReference
else:
    from interpreter import AdvPLObject, AdvPLRuntimeError, VariableReference


def _local_name(tag):
    if "}" in tag:
        tag = tag.split("}", 1)[1]
    if ":" in tag:
        tag = tag.split(":", 1)[1]
    return tag


def _property(name, replace):
    cleaned = "".join(char if char.isalnum() or char == "_" else replace for char in name)
    return (replace + cleaned).upper()


def _node(real_name, text, node_type):
    node = AdvPLObject("XMLNODE")
    node.attrs["REALNAME"] = real_name
    node.attrs["TEXT"] = text
    node.attrs["TYPE"] = node_type
    return node


def _add_child(node, key, child):
    current = node.attrs.get(key)
    if current is None:
        node.attrs[key] = child
    elif isinstance(current, list):
        current.append(child)
    else:
        node.attrs[key] = [current, child]


def _convert(element, replace):
    name = _local_name(element.tag)
    node = _node(name, element.text or "", "NOD")
    for attribute, value in element.attrib.items():
        attribute_name = _local_name(attribute)
        _add_child(node, _property(attribute_name, replace), _node(attribute_name, value, "ATT"))
    for child in element:
        if isinstance(child.tag, str):
            _add_child(node, _property(_local_name(child.tag), replace), _convert(child, replace))
    return node


def parse(xml_text, replace="_"):
    """Devolve (objeto raiz, erro). O objeto raiz tem o elemento do documento como filho."""
    try:
        element = ElementTree.fromstring(xml_text.encode("utf-8"))
    except ElementTree.ParseError as exc:
        return None, f"XML mal formado: {exc}"
    root = _node("", "", "NOD")
    _add_child(root, _property(_local_name(element.tag), replace), _convert(element, replace))
    return root, ""


def build_xml_builtins():
    def b_xmlparser(args):
        if not 1 <= len(args) <= 4:
            raise AdvPLRuntimeError("XmlParser espera de 1 a 4 argumentos")
        xml_text = args[0].get() if isinstance(args[0], VariableReference) else args[0]
        if not isinstance(xml_text, str):
            raise AdvPLRuntimeError("XmlParser: o XML deve ser texto")
        replace = args[1] if len(args) > 1 and isinstance(args[1], str) and args[1] else "_"
        root, error = parse(xml_text, replace)
        if len(args) > 2 and isinstance(args[2], VariableReference):
            args[2].set(error)
        if len(args) > 3 and isinstance(args[3], VariableReference):
            args[3].set("")
        return root

    b_xmlparser.accepts_references = True

    def b_xmlchildex(args):
        if len(args) != 2:
            raise AdvPLRuntimeError("XmlChildEx espera o no e o nome do filho")
        node, name = args
        if not isinstance(name, str):
            raise AdvPLRuntimeError("XmlChildEx: o nome do filho deve ser texto")
        if not isinstance(node, AdvPLObject):
            return None
        return node.attrs.get(name.strip().upper())

    return {"XMLPARSER": b_xmlparser, "XMLCHILDEX": b_xmlchildex}
