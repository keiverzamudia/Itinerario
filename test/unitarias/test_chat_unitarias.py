from app.helpers.chat_knowledge import ChatKnowledge


def test_detecta_saludo():
    assert ChatKnowledge._detectar_intencion('hola')['tipo'] == 'saludo'


def test_detecta_guia_de_guion():
    intencion = ChatKnowledge._detectar_intencion('como crear un guion')
    assert intencion['tipo'] == 'guia'
    assert 'guiones' in intencion['modulos']


def test_mensaje_desconocido_usa_intencion_default():
    assert ChatKnowledge._detectar_intencion('xyz sin sentido')['tipo'] == 'default'


def test_detecta_contexto_cruzado_entre_modulos():
    intencion = ChatKnowledge._detectar_intencion('relacionar guion con premio')
    assert intencion['tipo'] == 'contexto_cruzado'
    assert {'guiones', 'premios'} <= set(intencion['modulos'])
