def opcoes(vazio, objetos, rotulo=str):
    """Choices de um select: a opção vazia seguida de (pk, rótulo) de cada objeto."""
    return [("", vazio)] + [(str(objeto.pk), rotulo(objeto)) for objeto in objetos]
