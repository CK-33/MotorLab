"""Testes básicos de infraestrutura do pacote."""

import motorlab


def test_package_import() -> None:
    """Garante que o pacote motorlab pode ser importado e expõe __version__."""
    assert isinstance(motorlab.__version__, str)
    assert motorlab.__version__
